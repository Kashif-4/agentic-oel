"""
Task 3 — Multi-Agent Graph (Lab 4)
EduQ Agent: Two specialized agents with restricted tool access and handover logic.

Agents:
  - Examiner Agent (Researcher): Searches past paper question bank, selects and
                                  assembles questions relevant to the user query.
                                  Tools: search_past_papers, filter_by_marks, get_paper_metadata

  - Marker Agent (Analyst):      Receives a student's answer + question context,
                                  fetches the official mark scheme, and grades the
                                  answer using AI (VLM for images, LLM for text).
                                  Tools: search_mark_scheme, grade_answer, get_topic_distribution

Handover Protocol:
    START → examiner_node  (ReAct loop — searches DB)
                           ↓ [HANDOVER: signal]
           marker_node     (fetches mark scheme + grades)
                           ↓
                         END

Labels:
  Examiner = Researcher persona   (data retrieval)
  Marker   = Analyst persona      (assessment & feedback)
"""

import os
import sys
from typing import Annotated, Literal

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

sys.path.insert(0, os.path.dirname(__file__))
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

from tools import (
    search_past_papers, filter_by_marks, get_paper_metadata,
    search_mark_scheme, grade_answer, get_topic_distribution
)

groq_api_key = os.getenv("GROQ_API_KEY")

from langchain_groq import ChatGroq

# ─────────────────────────────────────────────────────────────────────────────
# Tool Access — Restricted per Agent (Lab 4 requirement)
# ─────────────────────────────────────────────────────────────────────────────

EXAMINER_TOOLS = [search_past_papers, filter_by_marks, get_paper_metadata]          # Researcher
MARKER_TOOLS   = [search_mark_scheme, grade_answer, get_topic_distribution]          # Analyst


# ─────────────────────────────────────────────────────────────────────────────
# LLM instances — each bound to its restricted toolset
# ─────────────────────────────────────────────────────────────────────────────

base_llm = ChatGroq(
    model="llama-3.1-8b-instant",
    api_key=groq_api_key,
    temperature=0.2,
)

examiner_llm = base_llm.bind_tools(EXAMINER_TOOLS)
marker_llm   = base_llm.bind_tools(MARKER_TOOLS)

# ─────────────────────────────────────────────────────────────────────────────
# Graph State
# ─────────────────────────────────────────────────────────────────────────────

class MultiAgentState(TypedDict):
    """
    Shared state flowing between Examiner and Marker agents.

    messages:            Full conversation history (appended via add_messages reducer)
    retrieved_questions: Structured output from Examiner — passed to Marker as context
    student_answer:      Student's answer submitted for grading (text or IMAGE:base64)
    active_agent:        Tracks which agent owns the current state
    """
    messages:             Annotated[list, add_messages]
    retrieved_questions:  str
    student_answer:       str
    active_agent:         str


# ─────────────────────────────────────────────────────────────────────────────
# Examiner Agent Node (Agent A — Researcher)
# ─────────────────────────────────────────────────────────────────────────────

EXAMINER_SYSTEM = """You are the EduQ Examiner Agent — a specialist in retrieving IGCSE past paper questions.

YOUR ROLE: Find the most relevant questions from the question bank for the user's request.
YOUR TOOLS: search_past_papers, filter_by_marks, get_paper_metadata

RULES:
- Use tools to search and retrieve actual questions from the database
- Select questions that best match the user's request (topic, marks, year)
- Write out the summary. Do NOT put the HANDOVER keyword in a tool call.
- MUST stop and handover immediately after getting results from search_past_papers.
- When you have gathered enough questions, output a summary starting with: "HANDOVER:"
- In the HANDOVER include: paper_id, question_number, marks, topic, description
- Do NOT explain questions — that is the Marker Agent's responsibility
- Do NOT grade or reveal answers — only retrieve and select

Handover format:
HANDOVER: Found 2 relevant questions:
1. 0625_m23_qp_32 Q6 (6 marks) - Radioactivity: [description]
2. 0625_s24_qp_41 Q3 (4 marks) - Nuclear Physics: [description]"""

def examiner_node(state: MultiAgentState) -> MultiAgentState:
    """
    Examiner Agent Node (Researcher persona):
    Searches the vector DB for relevant questions using semantic similarity.
    Runs in a ReAct loop (tool calls → back to examiner) until it issues HANDOVER.
    """
    messages = state["messages"]
    if not any(isinstance(m, SystemMessage) and "Examiner" in m.content for m in messages):
        messages = [SystemMessage(content=EXAMINER_SYSTEM)] + messages

    print(f"\n[Examiner Agent] Processing ({len(messages)} messages in state)...")
    response = examiner_llm.invoke(messages)

    if response.content:
        print(f"[Examiner] -> {response.content[:200]}")
    else:
        tools_called = [tc["name"] for tc in (response.tool_calls or [])]
        print(f"[Examiner] -> Tool calls: {tools_called}")

    updates = {"messages": [response], "active_agent": "examiner"}

    # Detect handover signal
    if response.content and "HANDOVER:" in response.content:
        updates["retrieved_questions"] = response.content
        updates["active_agent"] = "handover"

    return updates


def examiner_router(state: MultiAgentState) -> Literal["examiner_tools", "marker", "end"]:
    """
    State router after Examiner node:
    - LLM tool_calls present → route to examiner_tools (continue ReAct loop)
    - HANDOVER signal in state  → route to marker (handover to Marker Agent)
    - No tool calls, no handover → END
    - Failsafe: if more than 5 tool messages, force route to marker to prevent infinite loop.
    """
    # Failsafe loop detection
    tool_count = sum(1 for m in state["messages"] if type(m).__name__ == "ToolMessage")
    if tool_count >= 5:
        print("[Examiner Router] Failsafe triggered: too many tool calls. Forcing HANDOVER.")
        retrieved_texts = []
        for m in reversed(state["messages"]):
            if type(m).__name__ == "ToolMessage" and m.name == "search_past_papers":
                retrieved_texts.append(str(m.content))
                break
        
        state["retrieved_questions"] = "HANDOVER:\n" + "\n".join(retrieved_texts)
        return "marker"

    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        print(f"[Examiner Router] Tool calls -> examiner_tools")
        return "examiner_tools"
    if state.get("active_agent") == "handover":
        print("[Examiner Router] HANDOVER -> marker")
        return "marker"
    return "end"


# ─────────────────────────────────────────────────────────────────────────────
# Marker Agent Node (Agent B — Analyst)
# ─────────────────────────────────────────────────────────────────────────────

MARKER_SYSTEM = """You are the EduQ Marker Agent — a specialist in grading IGCSE student answers.

YOUR ROLE: Receive questions retrieved by the Examiner, fetch their mark schemes, and
           either grade a student's submitted answer OR explain what a correct answer looks like.
YOUR TOOLS: search_mark_scheme, grade_answer, get_topic_distribution

RULES:
- Use search_mark_scheme to retrieve the official mark scheme for each question
- If a student's answer is provided in the message, use grade_answer to grade it
- If no student answer is provided, explain how to answer correctly using the mark scheme
- Structure your response with: question context, mark scheme summary, grade/guidance
- Be an experienced examiner — strict but fair, Cambridge IGCSE standard"""

def marker_node(state: MultiAgentState) -> MultiAgentState:
    """
    Marker Agent Node (Analyst persona):
    Receives the Examiner's handover, fetches mark schemes, and grades/explains answers.
    Has access to: search_mark_scheme, grade_answer, get_topic_distribution
    """
    print(f"\n[Marker Agent] Processing ({len(state['messages'])} messages in state)...")

    retrieved = state.get("retrieved_questions", "")
    student_ans = state.get("student_answer", "")

    context = MARKER_SYSTEM + f"\n\nHANDOVER DATA:\n{retrieved}\n"
    if student_ans:
        context += f"\nSTUDENT ANSWER:\n{student_ans}\n"
        
    messages = [SystemMessage(content=context)] + state["messages"]

    response = marker_llm.invoke(messages)
    
    content_preview = str(response.content)[:300] if hasattr(response, 'content') and response.content else '(tool call)'
    print(f"[Marker] -> {content_preview}")

    return {"messages": [response], "active_agent": "marker"}


def marker_router(state: MultiAgentState) -> Literal["marker_tools", "end"]:
    """Routes after Marker: tool calls → run tools, otherwise END."""
    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        return "marker_tools"
    return "end"


# ─────────────────────────────────────────────────────────────────────────────
# Build Multi-Agent Graph
# ─────────────────────────────────────────────────────────────────────────────

def build_multi_agent_graph():
    """Compile the two-agent EduQ graph (Examiner + Marker)."""

    examiner_tool_node = ToolNode(tools=EXAMINER_TOOLS)
    marker_tool_node   = ToolNode(tools=MARKER_TOOLS)

    graph = StateGraph(MultiAgentState)

    graph.add_node("examiner",       examiner_node)
    graph.add_node("examiner_tools", examiner_tool_node)
    graph.add_node("marker",         marker_node)
    graph.add_node("marker_tools",   marker_tool_node)

    graph.add_edge(START, "examiner")
    graph.add_conditional_edges(
        "examiner", examiner_router,
        {"examiner_tools": "examiner_tools", "marker": "marker", "end": END}
    )
    graph.add_edge("examiner_tools", "examiner")    # Tool results back to Examiner

    graph.add_conditional_edges(
        "marker", marker_router,
        {"marker_tools": "marker_tools", "end": END}
    )
    graph.add_edge("marker_tools", "marker")         # Tool results back to Marker

    return graph.compile()


# ─────────────────────────────────────────────────────────────────────────────
# Run with trace logging
# ─────────────────────────────────────────────────────────────────────────────

def run_with_trace(user_query: str, save_trace: bool = True) -> str:
    """Run a query through the multi-agent graph, optionally saving a trace log."""
    import datetime

    app = build_multi_agent_graph()
    initial_state = {
        "messages":            [HumanMessage(content=user_query)],
        "retrieved_questions": "",
        "student_answer":      "",
        "active_agent":        "examiner",
    }

    print(f"\n{'='*70}")
    print(f"EduQ Multi-Agent System — Examiner + Tutor")
    print(f"Query: {user_query}")
    print('='*70)

    trace_lines = [
        "=== EduQ Multi-Agent Collaboration Trace ===",
        f"Timestamp: {datetime.datetime.now().isoformat()}",
        f"Query: {user_query}",
        "=" * 70,
        "",
        "AGENT PERSONAS:",
        "  Agent A — Examiner (Researcher): search_past_papers, filter_by_marks, get_paper_metadata",
        "  Agent B — Marker   (Analyst):    search_mark_scheme, grade_answer, get_topic_distribution",
        "=" * 70,
    ]

    config = {"recursion_limit": 15}
    final_state = app.invoke(initial_state, config=config)

    for msg in final_state["messages"]:
        role = type(msg).__name__
        content = msg.content if hasattr(msg, 'content') else str(msg)
        trace_lines.append(f"\n[{role}]\n{content[:500]}")

    trace_lines.append("\n" + "="*70)
    trace_lines.append("[Multi-Agent Run Complete]")

    trace = "\n".join(trace_lines)

    if save_trace:
        trace_path = os.path.join(os.path.dirname(__file__), "collaboration_trace.log")
        with open(trace_path, "w", encoding="utf-8") as f:
            f.write(trace)
        print(f"\n[Trace saved to {trace_path}]")

    final_msg = final_state["messages"][-1]
    if isinstance(final_msg.content, list):
        final_answer = "\n".join([c.get("text", "") for c in final_msg.content if isinstance(c, dict) and c.get("type") == "text"])
    else:
        final_answer = str(final_msg.content)
    return final_answer


if __name__ == "__main__":
    result = run_with_trace(
        "Build me a 30-mark exam paper on Waves and Thermal Physics "
        "using questions from 2023 and 2024 papers."
    )
    print(f"\n{'='*70}\nFINAL EXAM PAPER:\n{result}")
