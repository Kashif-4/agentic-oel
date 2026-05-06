"""
Task 2 — LangGraph ReAct Loop (Lab 3)
EduQ Agent: Single-agent reasoning workflow using LangGraph.

Graph Structure:
    START → agent_node → (conditional router)
                       ├── tool_calls? → tool_node → agent_node  (loop)
                       └── final answer → END

State:
    messages: list of HumanMessage / AIMessage / ToolMessage

The agent uses Groq (llama-3.3-70b-versatile) as the backbone LLM and has access to all four
project-specific tools defined in tools.py.
"""

import os
import sys
from typing import Annotated, Literal

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

# Resolve paths
sys.path.insert(0, os.path.dirname(__file__))
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

from tools import ALL_TOOLS  # search_past_papers, filter_by_marks, get_paper_metadata, get_topic_distribution

# ─────────────────────────────────────────────────────────────────────────────
# Graph State
# ─────────────────────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    """
    The state that flows through every node in the graph.
    `messages` accumulates the full conversation: system prompt, user query,
    LLM reasoning steps, tool calls, tool results, and final answer.
    The `add_messages` reducer appends new messages rather than replacing.
    """
    messages: Annotated[list, add_messages]


# ─────────────────────────────────────────────────────────────────────────────
groq_api_key = os.getenv("GROQ_API_KEY")

llm = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=groq_api_key,
    temperature=0.2,
)

# Bind tools so the LLM knows what it can call
llm_with_tools = llm.bind_tools(ALL_TOOLS)

SYSTEM_PROMPT = """You are the EduQ Agent — an intelligent IGCSE exam preparation assistant.
You help students and teachers by searching a database of past paper questions.

You have access to these tools:
- search_past_papers: semantic search for questions by topic/year
- filter_by_marks: find questions within a specific mark range
- get_paper_metadata: get details about a specific past paper
- get_topic_distribution: see which topics are most represented in the database

Always use tools to ground your answers in the actual question database.
When you have gathered enough information, give a clear, helpful final answer."""


# ─────────────────────────────────────────────────────────────────────────────
# Nodes
# ─────────────────────────────────────────────────────────────────────────────

def agent_node(state: AgentState) -> AgentState:
    """
    The Agent Node: takes current state, calls the LLM (with tools bound),
    and returns the LLM's response (which may contain tool_calls or a final answer).
    """
    messages = state["messages"]

    # Prepend system prompt if this is the first agent call
    if not any(isinstance(m, SystemMessage) for m in messages):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages

    response = llm_with_tools.invoke(messages)
    print(f"\n[Agent Node] LLM response: {response.content[:200] if response.content else '(tool call)'}")
    return {"messages": [response]}


def should_continue(state: AgentState) -> Literal["tools", "end"]:
    """
    Conditional Router: inspects the last message.
    - If the LLM generated tool_calls → route to tool_node (continue loop)
    - If the LLM gave a final answer  → route to END
    """
    last_message = state["messages"][-1]
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        print(f"[Router] Tool calls detected: {[tc['name'] for tc in last_message.tool_calls]}")
        return "tools"
    print("[Router] Final answer reached -> END")
    return "end"


# ─────────────────────────────────────────────────────────────────────────────
# Build Graph
# ─────────────────────────────────────────────────────────────────────────────

def build_graph():
    """Compile and return the EduQ ReAct agent graph."""

    # Tool node — LangGraph's built-in ToolNode executes tool_calls automatically
    tool_node = ToolNode(tools=ALL_TOOLS)

    graph = StateGraph(AgentState)

    # Register nodes
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tool_node)

    # Edges
    graph.add_edge(START, "agent")
    graph.add_conditional_edges(
        "agent",
        should_continue,
        {"tools": "tools", "end": END},
    )
    graph.add_edge("tools", "agent")   # After tools run, go back to agent

    return graph.compile()


# ─────────────────────────────────────────────────────────────────────────────
# Run (main entry point)
# ─────────────────────────────────────────────────────────────────────────────

def run(user_query: str, verbose: bool = True) -> str:
    """Run a single query through the EduQ ReAct agent."""
    app = build_graph()
    initial_state = {"messages": [HumanMessage(content=user_query)]}

    if verbose:
        print(f"\n{'='*60}")
        print(f"EduQ ReAct Agent — Query: {user_query}")
        print('='*60)

    final_state = app.invoke(initial_state)
    final_answer = final_state["messages"][-1].content

    if verbose:
        print(f"\n[Final Answer]\n{final_answer}")

    return final_answer


if __name__ == "__main__":
    # Demo query
    run("Find me 3 questions about nuclear physics and radioactivity, preferably worth 4-6 marks.")
