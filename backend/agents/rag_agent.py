import logging
import httpx
import numpy as np
from typing import List, Dict, Any, Optional
from config import settings
from database import get_all_embeddings, get_article

logger = logging.getLogger("agent.rag")

async def get_query_embedding(query: str) -> Optional[List[float]]:
    """Generate embedding for a search query via Ollama."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/embeddings",
                json={
                    "model": settings.OLLAMA_EMBED_MODEL,
                    "prompt": query
                }
            )
            response.raise_for_status()
            return response.json().get("embedding")
    except Exception as e:
        logger.error("Error getting query embedding: %s", e)
        return None

def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    a = np.array(v1)
    b = np.array(v2)
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

async def semantic_search(query: str, limit: int = 5) -> List[Dict[str, Any]]:
    """Perform semantic search across all stored articles."""
    query_vec = await get_query_embedding(query)
    if not query_vec:
        return []

    # Get all embeddings from DB
    embeddings_data = get_all_embeddings(model=settings.OLLAMA_EMBED_MODEL)
    if not embeddings_data:
        return []

    # Calculate similarities
    results = []
    for item in embeddings_data:
        score = cosine_similarity(query_vec, item["vector"])
        results.append({
            "article_id": item["article_id"],
            "score": float(score)
        })

    # Sort and take top K
    results.sort(key=lambda x: x["score"], reverse=True)
    top_results = results[:limit]

    # Enrich with article data
    enriched_results = []
    for res in top_results:
        article = get_article(res["article_id"])
        if article:
            enriched_results.append({
                **article,
                "semantic_score": res["score"]
            })

    return enriched_results

async def answer_question(question: str) -> Dict[str, Any]:
    """Answer a user question using RAG (semantic search + LLM)."""
    # 1. Retrieve relevant context
    context_articles = await semantic_search(question, limit=3)
    
    if not context_articles:
        return {
            "answer": "I don't have any specific information in my brain about that yet.",
            "sources": []
        }

    # 2. Build prompt
    context_text = "\n\n".join([
        f"Source: {a['title']}\nContent: {a['clean_text'][:1500]}..."
        for a in context_articles if a.get("clean_text")
    ])

    prompt = f"""
You are "Second Brain", a personal knowledge assistant.
Answer the user's question based ONLY on the provided context from their saved articles.
If the answer isn't in the context, say you don't know based on your current knowledge.

Context:
{context_text}

User Question: {question}

Answer concisely and accurately. Include references to the sources if helpful.
"""

    # 3. Call LLM
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(
                f"{settings.OLLAMA_BASE_URL}/api/generate",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False
                }
            )
            response.raise_for_status()
            answer_text = response.json().get("response", "")
            
            return {
                "answer": answer_text,
                "sources": [
                    {"id": a["id"], "title": a["title"], "url": a["url"]} 
                    for a in context_articles
                ]
            }
    except Exception as e:
        logger.error("Error generating RAG answer: %s", e)
        return {"error": str(e)}
