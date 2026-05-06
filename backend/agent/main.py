import os
import sqlite3
import json
import asyncio
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_core.messages import HumanMessage
from pydantic import ValidationError

# Import from the local directory
from secured_graph import build_secured_graph
from schema import ChatRequest, ChatResponse

# Global variables for state management
conn = None
checkpointer = None
app_graph = None
DB_PATH = os.path.join(os.path.dirname(__file__), "checkpoint_api_db.sqlite")

@asynccontextmanager
async def lifespan(app: FastAPI):
    global conn, checkpointer, app_graph
    # Initialize checkpointer at global app level so it doesn't reconnect on every request
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    checkpointer = SqliteSaver(conn)
    app_graph = build_secured_graph(checkpointer=checkpointer)
    yield
    if conn:
        conn.close()

app = FastAPI(title="Agentic Past Paper API", version="1.0", lifespan=lifespan)

# Add CORS middleware for frontend connectivity
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """Standard REST endpoint that waits for the full graph execution."""
    try:
        config = {"configurable": {"thread_id": request.thread_id}}
        
        initial_state = {
            "messages": [HumanMessage(content=request.message)],
            "retrieved_questions": "",
            "student_answer": "",
            "active_agent": "start",
        }
        
        # Invoke the graph synchronously (runs in thread pool internally if needed)
        # Using loop.run_in_executor to not block the event loop entirely
        loop = asyncio.get_event_loop()
        final_state = await loop.run_in_executor(None, lambda: app_graph.invoke(initial_state, config=config))
        
        final_msg = final_state["messages"][-1]
        
        return ChatResponse(
            status="success",
            final_answer=str(final_msg.content)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/stream")
async def stream_endpoint(request: ChatRequest):
    """Streaming endpoint yielding Server-Sent Events (SSE)."""
    async def event_generator():
        config = {"configurable": {"thread_id": request.thread_id}}
        initial_state = {
            "messages": [HumanMessage(content=request.message)],
            "retrieved_questions": "",
            "student_answer": "",
            "active_agent": "start",
        }
        
        try:
            # Yield chunks of the response node-by-node
            async for event in app_graph.astream(initial_state, config=config):
                for node, state in event.items():
                    data = {"node": node, "status": "processing"}
                    
                    if "messages" in state and state["messages"]:
                        last_msg = state["messages"][-1]
                        if hasattr(last_msg, "content") and last_msg.content:
                            data["content"] = str(last_msg.content)
                            
                    yield f"data: {json.dumps(data)}\n\n"
                    # Add a small delay to ensure stream flushing if needed
                    await asyncio.sleep(0.05)
                    
            yield f"data: {json.dumps({'node': 'end', 'status': 'done'})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
            
    return StreamingResponse(event_generator(), media_type="text/event-stream")

if __name__ == "__main__":
    import uvicorn
    # Allow running directly via python main.py
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
