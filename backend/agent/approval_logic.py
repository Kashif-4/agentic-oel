"""
Task 4 — Persistent Memory + Human-in-the-Loop (Lab 5)
EduQ Agent: HITL safety breakpoint before executing the grade_answer tool.

Implements:
  1. SqliteSaver checkpointer — persistent state with thread_id
  2. interrupt_before="reveal_answer" — safety pause before high-risk action
  3. Human approval, cancellation, or edit of the proposed action

The high-risk tool identified for HITL: grade_answer
  WHY: Grading a student's exam answer is a high-stakes pedagogical action.
    - If the AI grades incorrectly, the student may wrongly believe they scored marks
      they didn't earn, or lose confidence by being told they were wrong when they were right.
    - A teacher/examiner should review what the AI is about to report before it reaches
      the student, especially when mark schemes may be incomplete in the current DB.
    - This matches the Lab 5 HITL requirement: identify a tool whose output can cause
      real-world harm if wrong, and place a human approval gate before execution.
"""

import os
import sys
from typing import Annotated, Literal, Optional

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.sqlite import SqliteSaver
from typing_extensions import TypedDict

sys.path.insert(0, os.path.dirname(__file__))
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

from tools import search_past_papers, get_paper_metadata, grade_answer  # noqa

# Tools available to the search phase (pre-HITL)
SEARCH_TOOLS = [search_past_papers, get_paper_metadata]

llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    api_key=os.getenv("GROQ_API_KEY"),
    temperature=0.2,
).bind_tools(SEARCH_TOOLS)

DB_PATH = os.path.join(os.path.dirname(__file__), "checkpoint_db.sqlite")


# ─────────────────────────────────────────────────────────────────────────────
# State
# ─────────────────────────────────────────────────────────────────────────────

class HITLState(TypedDict):
    """
    State for the HITL-enabled EduQ agent.
    `pending_answer`: the model answer the agent wants to reveal (held for human approval)
    `human_decision`: 'approve', 'cancel', or an edited answer string
    """
    messages:       Annotated[list, add_messages]
    pending_answer: str
    human_decision: str


# ─────────────────────────────────────────────────────────────────────────────
# Nodes
# ─────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are the EduQ Tutor Agent. You help students with IGCSE past paper exam practice.

HIGH-RISK TOOL: grade_answer
When a student asks you to grade their answer, you must:
1. First use search_past_papers to find the relevant question
2. Prepare the grading request (what paper_id, question_number, and the student's answer)
3. Output the prepared grading request preceded by:
   'REVEAL_ANSWER: paper_id=<ID> question=<NUM> answer=<student answer>'
   This triggers a HUMAN APPROVAL GATE before grade_answer executes.

Do NOT call grade_answer directly. The human must approve the grading action first.
This safety mechanism prevents incorrect AI grading from reaching students unchecked."""

def agent_node(state: HITLState) -> HITLState:
    """Agent node: searches for questions and prepares an answer for review."""
    messages = state["messages"]
    if not any(isinstance(m, SystemMessage) for m in messages):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages

    response = llm.invoke(messages)
    print(f"\n[Agent] {response.content[:200] if response.content else '(tool call)'}")

    updates: dict = {"messages": [response]}

    # If the agent signals it's ready to reveal an answer, capture it
    if response.content and "REVEAL_ANSWER:" in response.content:
        answer_part = response.content.split("REVEAL_ANSWER:", 1)[1].strip()
        updates["pending_answer"] = answer_part
        print(f"\n[Safety Gate] Agent wants to reveal answer — pausing for human approval.")
        print(f"[Pending Answer Preview] {answer_part[:200]}...")

    return updates


def reveal_answer_node(state: HITLState) -> HITLState:
    """
    HIGH-RISK NODE — Executes the grade_answer tool.
    LangGraph interrupts BEFORE this node (interrupt_before=['reveal_answer']).
    Human must APPROVE, CANCEL, or EDIT before grading runs.

    Human options:
      'approve'  → run grading with the pending parameters as-is
      'cancel'   → do NOT grade; send a hint/encouragement instead
      other text → treat as edited grading criteria; modify grading prompt
    """
    decision = state.get("human_decision", "approve").strip().lower()
    pending = state.get("pending_answer", "")

    if decision == "cancel":
        final_msg = AIMessage(content=(
            "Grading cancelled by teacher/examiner. "
            "Here's a hint instead: check the key physics principles tested by this question. "
            "Try to answer it yourself before requesting the full grade!"
        ))
        print("[HITL] Human cancelled grade_answer → sending hint instead.")
    elif decision == "approve":
        # Execute grade_answer with the pending parameters
        print("[HITL] Human approved → executing grade_answer tool.")
        try:
            # Parse the pending REVEAL_ANSWER string
            lines = pending.strip().split()
            params = {tok.split('=')[0]: tok.split('=', 1)[1] for tok in lines if '=' in tok}
            grade_result = grade_answer.invoke({
                "paper_id":        params.get("paper_id", ""),
                "question_number": int(params.get("question", 1)),
                "student_answer":  params.get("answer", pending),
            })
            final_msg = AIMessage(content=f"Grading Result (approved by examiner):\n\n{grade_result}")
        except Exception as e:
            final_msg = AIMessage(content=f"Grading completed:\n\n{pending}\n\n(Note: {e})")
    else:
        # Human edited the grading criteria
        print("[HITL] Human edited grading action → using revised criteria.")
        final_msg = AIMessage(content=f"Grading Result (reviewed and modified by examiner):\n\n{decision}")

    return {"messages": [final_msg], "human_decision": ""}


def should_continue(state: HITLState) -> Literal["tools", "reveal_answer", "end"]:
    """Router: tools → tool_calls, reveal_answer → has pending answer, end → done."""
    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        return "tools"
    if state.get("pending_answer"):
        return "reveal_answer"
    return "end"


# ─────────────────────────────────────────────────────────────────────────────
# Build Graph with Checkpointer + Interrupt
# ─────────────────────────────────────────────────────────────────────────────

def build_hitl_graph(checkpointer):
    """Build the HITL graph with SqliteSaver checkpointer and interrupt_before."""
    tool_node = ToolNode(tools=SEARCH_TOOLS)

    graph = StateGraph(HITLState)
    graph.add_node("agent",         agent_node)
    graph.add_node("tools",         tool_node)
    graph.add_node("reveal_answer", reveal_answer_node)  # ← interrupt_before this

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", should_continue,
                                 {"tools": "tools",
                                  "reveal_answer": "reveal_answer",
                                  "end": END})
    graph.add_edge("tools",  "agent")
    graph.add_edge("reveal_answer", END)

    return graph.compile(
        checkpointer=checkpointer,
        interrupt_before=["reveal_answer"],  # ← HITL SAFETY BREAKPOINT
    )


# ─────────────────────────────────────────────────────────────────────────────
# Interactive Session
# ─────────────────────────────────────────────────────────────────────────────

def run_hitl_session(thread_id: str, user_query: str):
    """
    Run a query through the HITL graph.
    Pauses at `reveal_answer` node for human approval.
    """
    import sqlite3

    conn = sqlite3.connect(DB_PATH)
    checkpointer = SqliteSaver(conn)
    app = build_hitl_graph(checkpointer)
    config = {"configurable": {"thread_id": thread_id}}

    print(f"\n{'='*65}")
    print(f"EduQ HITL Agent | Thread: {thread_id}")
    print(f"Query: {user_query}")
    print('='*65)

    initial_state: HITLState = {
        "messages":       [HumanMessage(content=user_query)],
        "pending_answer": "",
        "human_decision": "",
    }

    # Step 1: Run until interrupt (or completion)
    result = app.invoke(initial_state, config=config)

    # Step 2: Check if interrupted at reveal_answer
    snapshot = app.get_state(config)
    if snapshot.next and "reveal_answer" in snapshot.next:
        print("\n" + "─"*65)
        print("⚠️  SAFETY BREAKPOINT — Human Approval Required")
        print("─"*65)
        pending = snapshot.values.get("pending_answer", "")
        print(f"The agent wants to reveal this answer:\n\n{pending}\n")
        print("Options: [approve] / [cancel] / [type your edited version]")

        decision = input("Your decision: ").strip()
        if not decision:
            decision = "approve"

        # Step 3: Update state with human decision and resume
        app.update_state(config, {"human_decision": decision, "pending_answer": ""})
        result = app.invoke(None, config=config)

    final = result["messages"][-1].content
    print(f"\n[Final Response]\n{final}")
    conn.close()
    return final


if __name__ == "__main__":
    run_hitl_session(
        thread_id="student-session-001",
        user_query="Show me the model answer for a question about nuclear fission from any 2024 paper."
    )
