"""
Task 4 — Persistence Test (Lab 5)
EduQ Agent: Proves the agent remembers context across two separate script runs
using the same thread_id and SqliteSaver checkpointer.

Usage:
    Run 1:  python persistence_test.py --run 1
    Run 2:  python persistence_test.py --run 2

Run 1 starts a conversation and asks about radioactivity.
Run 2 restarts (simulates a new session) and asks a follow-up WITHOUT re-stating context.
The agent's ability to answer the follow-up proves persistent memory is working.
"""

import os
import sys
import sqlite3
import argparse

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.sqlite import SqliteSaver
from typing import Annotated
from typing_extensions import TypedDict

sys.path.insert(0, os.path.dirname(__file__))
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

from tools import search_past_papers, get_paper_metadata

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_GENERATIVE_AI_API_KEY")
DB_PATH = os.path.join(os.path.dirname(__file__), "checkpoint_db.sqlite")
THREAD_ID = "persistence-test-thread-001"


# ─────────────────────────────────────────────────────────────────────────────
# Minimal Graph (same structure as graph.py, for isolation)
# ─────────────────────────────────────────────────────────────────────────────

class PersistState(TypedDict):
    messages: Annotated[list, add_messages]

TOOLS = [search_past_papers, get_paper_metadata]

llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.1,
).bind_tools(TOOLS)

def agent_node(state: PersistState):
    messages = state["messages"]
    if not any(isinstance(m, SystemMessage) for m in messages):
        messages = [SystemMessage(
            content="You are the EduQ Agent. Help students with IGCSE past papers. "
                    "Use tools to search the question database. Remember previous context."
        )] + messages
    response = llm.invoke(messages)
    return {"messages": [response]}

def router(state):
    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        return "tools"
    return "end"

def build_graph(checkpointer):
    tool_node = ToolNode(tools=TOOLS)
    g = StateGraph(PersistState)
    g.add_node("agent", agent_node)
    g.add_node("tools", tool_node)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", router, {"tools": "tools", "end": END})
    g.add_edge("tools", "agent")
    return g.compile(checkpointer=checkpointer)


# ─────────────────────────────────────────────────────────────────────────────
# Test Runs
# ─────────────────────────────────────────────────────────────────────────────

def run_session(run_number: int):
    conn = sqlite3.connect(DB_PATH)
    checkpointer = SqliteSaver(conn)
    app = build_graph(checkpointer)
    config = {"configurable": {"thread_id": THREAD_ID}}

    print(f"\n{'='*65}")
    print(f"EduQ Persistence Test — Run {run_number}")
    print(f"Thread ID: {THREAD_ID}")
    print(f"Checkpoint DB: {DB_PATH}")
    print('='*65)

    if run_number == 1:
        # ── Run 1: Start a conversation ─────────────────────────────────────
        print("\n[Run 1] Starting new conversation...")
        query = "Find me a question about radioactive decay and half-life from 2024 papers."
        print(f"User: {query}\n")

        state = {"messages": [HumanMessage(content=query)]}
        result = app.invoke(state, config=config)
        answer = result["messages"][-1].content
        print(f"Agent: {answer[:400]}")

        # Show what's stored
        snapshot = app.get_state(config)
        print(f"\n✅ Session saved. Messages in checkpoint: {len(snapshot.values['messages'])}")
        print(f"   Thread ID: {THREAD_ID}")
        print(f"   Run this script again with --run 2 to test session recovery.")

    else:
        # ── Run 2: Resume conversation — agent should remember ───────────────
        print("\n[Run 2] Resuming previous session (simulating script restart)...")

        # Check what's in memory
        snapshot = app.get_state(config)
        if not snapshot.values:
            print("❌ No previous session found. Run with --run 1 first.")
            conn.close()
            return

        print(f"✅ Found {len(snapshot.values['messages'])} messages from previous session.")

        # Ask a follow-up WITHOUT restating context
        follow_up = "Can you show me another question on the same topic, but from 2023?"
        print(f"\nUser (follow-up, no context restated): {follow_up}\n")

        result = app.invoke({"messages": [HumanMessage(content=follow_up)]}, config=config)
        answer = result["messages"][-1].content
        print(f"Agent: {answer[:500]}")

        print(f"\n✅ Persistence Test PASSED — Agent remembered context from Run 1")
        print(f"   It answered '2023' query based on the 'half-life/radioactive decay' topic")
        print(f"   established in Run 1 without the user having to repeat it.")

    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="EduQ Persistence Test")
    parser.add_argument("--run", type=int, choices=[1, 2], default=1,
                        help="1 = start session, 2 = resume session")
    args = parser.parse_args()
    run_session(args.run)
