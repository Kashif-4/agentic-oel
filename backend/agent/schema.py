from pydantic import BaseModel, Field

class ChatRequest(BaseModel):
    message: str = Field(..., description="The user's input message")
    thread_id: str = Field(..., description="Unique identifier for the conversation thread")

class ChatResponse(BaseModel):
    status: str = Field(..., description="Status of the response")
    final_answer: str = Field(..., description="The agent's final answer")
