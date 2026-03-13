import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from agents.rag_agent import answer_question, semantic_search

logger = logging.getLogger("api.chat")
router = APIRouter(prefix="/api/chat", tags=["Chat"])

class ChatRequest(BaseModel):
    message: str

class ChatSource(BaseModel):
    id: int
    title: str
    url: str

class ChatResponse(BaseModel):
    answer: str
    sources: List[ChatSource] = []

@router.post("/", response_model=ChatResponse)
async def chat_with_brain(request: ChatRequest):
    """Ask your Second Brain a question and get a context-aware answer."""
    try:
        result = await answer_question(request.message)
        if "error" in result:
            raise HTTPException(status_code=500, detail=result["error"])
        return result
    except Exception as e:
        logger.error("Chat error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/semantic-search")
async def semantic_search_endpoint(q: str, limit: int = 5):
    """Pure semantic search without LLM answering."""
    try:
        results = await semantic_search(q, limit=limit)
        return results
    except Exception as e:
        logger.error("Semantic search error: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
