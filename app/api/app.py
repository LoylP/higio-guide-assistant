from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn
import os
import sys

# Add the parent directory (app) to sys.path to enable imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from assistant.guide_chat import GuideChatService

app = FastAPI(title="HigioCloud Guide Assistant API")
assistant = GuideChatService()


class ChatRequest(BaseModel):
    query: str
    top_k: int = 10


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat")
def chat(req: ChatRequest):
    return assistant.answer(req.query, top_k=req.top_k)


if __name__ == "__main__":
    uvicorn.run(
        "api.app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )