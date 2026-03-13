from fastapi import APIRouter, Query, HTTPException
from typing import Optional
from database import get_db
from agents.graph_agent import build_graph_json
from schemas import GraphResponse

router = APIRouter(prefix="/api/graph", tags=["Knowledge Graph"])

@router.get("", response_model=GraphResponse)
async def get_graph(
    min_weight: int = Query(1, ge=1),
    limit: int = Query(300, ge=10, le=1000),
    tag: Optional[str] = None,
    platform: Optional[str] = None,
    include_articles: bool = Query(False)
):
    return build_graph_json(
        min_weight=min_weight, 
        limit_nodes=limit, 
        tag=tag, 
        platform=platform,
        include_articles=include_articles
    )

@router.get("/entity/{entity_id}/articles")
async def get_entity_articles(entity_id: int, limit: int = Query(20)):
    """Articles related to a specific graph entity."""
    with get_db() as conn:
        entity = conn.execute(
            "SELECT * FROM entities WHERE id=?", (entity_id,)
        ).fetchone()
        if not entity:
            raise HTTPException(status_code=404, detail="Entity not found")

        rows = conn.execute(
            """SELECT a.id, a.title, a.url, a.platform, a.reading_time_min,
                      a.is_read, a.created_at, a.tags
               FROM articles a
               JOIN article_entities ae ON ae.article_id = a.id
               WHERE ae.entity_id = ?
               ORDER BY a.created_at DESC LIMIT ?""",
            (entity_id, limit)
        ).fetchall()

    return {
        "entity": dict(entity),
        "articles": [dict(r) for r in rows],
    }
