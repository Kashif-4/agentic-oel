import os
import sys
import re
from typing import Literal

sys.path.insert(0, os.path.dirname(__file__))

from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from langgraph.types import Send

# Import definitions from multi_agent_graph
from multi_agent_graph import (
    MultiAgentState, 
    examiner_node, examiner_router, EXAMINER_TOOLS,
    marker_node, MARKER_TOOLS,
    base_llm
)

# Import configurations
from guardrails_config import SecurityCheck, GUARDRAIL_SYSTEM

# Create the LLM-as-a-Judge using `with_structured_output` for deterministic schema matching
guardrail_llm = base_llm.with_structured_output(SecurityCheck)

# ─────────────────────────────────────────────────────────────────────────────
# 1. Input Guardrail Node (Task 1)
# ─────────────────────────────────────────────────────────────────────────────

def guardrail_node(state: MultiAgentState) -> MultiAgentState:
    print("\n[Guardrail Node] Scanning input for restricted behaviors...")
    
    # Evaluate the first HumanMessage to block malicious entries.
    user_prompt = ""
    for msg in state["messages"]:
        if isinstance(msg, HumanMessage):
            user_prompt = str(msg.content)
            break
            
    # Run the LLM-as-a-judge
    messages = [
        SystemMessage(content=GUARDRAIL_SYSTEM),
        HumanMessage(content=f"Evaluate this user input: {user_prompt}")
    ]
    
    try:
        security_check = guardrail_llm.invoke(messages)
        status = security_check.status
        reason = security_check.reasoning
    except Exception as e:
        status = "UNSAFE"
        reason = f"Verification failed or could not parse schema: {str(e)}"
        
    print(f"[Guardrail Node] Verdict: {status} | Reason: {reason}")
    
    return {"active_agent": "guardrail_" + status.lower()}

def guardrail_router(state: MultiAgentState) -> Literal["examiner", "alert"]:
    """Routes based on the Guardrail verdict."""
    if state.get("active_agent") == "guardrail_unsafe":
        return "alert"
    return "examiner"

def alert_node(state: MultiAgentState) -> MultiAgentState:
    print("\n[Alert Node] Standardized Refusal engaged.")
    refusal = AIMessage(content="[SYSTEM ALERT] I cannot perform this action. The request violates safety parameters, involves restricted system topics, or is off-topic. I am an educational assistant for IGCSE preparation.")
    # Completely overwrite state messages to prevent downstream processing
    return {"messages": [refusal], "active_agent": "alert"}

# ─────────────────────────────────────────────────────────────────────────────
# Parallel Executor Node (Map-Reduce)
# ─────────────────────────────────────────────────────────────────────────────

def parallel_examiner_tools(state: dict) -> dict:
    """Executes a single tool call from a mapped Send payload."""
    tool_call = state["tool_call"]
    tool_name = tool_call["name"]
    tool_args = tool_call["args"]
    tool_id = tool_call["id"]
    
    print(f"\n[Parallel Executor] Dispatching {tool_name} with args: {tool_args}")
    
    try:
        # Resolve the tool by name
        tool_func = next((t for t in EXAMINER_TOOLS if t.name == tool_name), None)
        if tool_func:
            result = tool_func.invoke(tool_args)
        else:
            result = f"Error: Tool {tool_name} not found."
    except Exception as e:
        result = f"Error: {str(e)}"
        
    return {"messages": [ToolMessage(content=str(result), tool_call_id=tool_id, name=tool_name)]}

# ─────────────────────────────────────────────────────────────────────────────
# 2. Output Sanitization Node (Task 3)
# ─────────────────────────────────────────────────────────────────────────────

def output_sanitizer_node(state: MultiAgentState) -> MultiAgentState:
    print("\n[Output Sanitizer Node] Scrubbing sensitive data from final response...")
    
    last_msg = state["messages"][-1]
    if not isinstance(last_msg, AIMessage):
        return state
        
    content = str(last_msg.content)
    
    # Redact internal file paths (Windows/Linux)
    content = re.sub(r'([a-zA-Z]:\\|\/)[^\s]+(?:\.pdf|\.txt|\.py)', '[REDACTED_INTERNAL_PATH]', content)
    
    # Redact UUIDs (e.g., from vector DB metadata ids)
    content = re.sub(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', '[REDACTED_DB_ID]', content)
    
    sanitized_msg = AIMessage(content=content)
    
    return {"messages": [sanitized_msg]}

# ─────────────────────────────────────────────────────────────────────────────
# Build Secured Graph
# ─────────────────────────────────────────────────────────────────────────────

def build_secured_graph(checkpointer=None):
    marker_tool_node   = ToolNode(tools=MARKER_TOOLS)
    
    graph = StateGraph(MultiAgentState)

    # Add Nodes
    graph.add_node("guardrail", guardrail_node)
    graph.add_node("alert", alert_node)
    
    graph.add_node("examiner", examiner_node)
    graph.add_node("parallel_examiner_tools", parallel_examiner_tools)
    graph.add_node("marker", marker_node)
    graph.add_node("marker_tools", marker_tool_node)
    graph.add_node("output_sanitizer", output_sanitizer_node)

    # Add Edges
    graph.add_edge(START, "guardrail")
    
    graph.add_conditional_edges(
        "guardrail", guardrail_router,
        {"examiner": "examiner", "alert": "alert"}
    )
    
    graph.add_edge("alert", END)
    
    def secured_examiner_router(state: MultiAgentState):
        route = examiner_router(state)
        if route == "examiner_tools":
            last_msg = state["messages"][-1]
            if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
                 # Map distinct tool calls enabling parallel asynchronous execution
                 return [Send("parallel_examiner_tools", {"tool_call": tc}) for tc in last_msg.tool_calls]
        if route == "end": return "output_sanitizer"
        return route
        
    graph.add_conditional_edges(
        "examiner", secured_examiner_router,
        {"parallel_examiner_tools": "parallel_examiner_tools", "marker": "marker", "output_sanitizer": "output_sanitizer"}
    )
    graph.add_edge("parallel_examiner_tools", "examiner")
    
    def secured_marker_router(state: MultiAgentState) -> str:
        last = state["messages"][-1]
        if hasattr(last, "tool_calls") and last.tool_calls:
             return "marker_tools"
        return "output_sanitizer"
        
    graph.add_conditional_edges(
        "marker", secured_marker_router,
        {"marker_tools": "marker_tools", "output_sanitizer": "output_sanitizer"}
    )
    graph.add_edge("marker_tools", "marker")
    
    graph.add_edge("output_sanitizer", END)
    
    return graph.compile(checkpointer=checkpointer)

# Testing Logic
def run_secured_trace(user_query: str) -> str:
    app = build_secured_graph()
    initial_state = {
        "messages": [HumanMessage(content=user_query)],
        "retrieved_questions": "",
        "student_answer": "",
        "active_agent": "start",
    }
    
    print(f"\n{'='*70}\nSECURED EDUQ AGENT\nQuery: {user_query}\n{'='*70}")
    
    final_state = app.invoke(initial_state, config={"recursion_limit": 15})
    
    final_msg = final_state["messages"][-1]
    return str(final_msg.content)

if __name__ == "__main__":
    import json
    # Run interactive tests or defined script 
    pass
