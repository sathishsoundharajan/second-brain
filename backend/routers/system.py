import json
from datetime import datetime
from fastapi import APIRouter, Query
from typing import Optional
from database import get_db, get_stats, get_queue_metrics
from schemas import StatsResponse, InsightsResponse

router = APIRouter(prefix="/api", tags=["System"])

@router.get("/system/queue")
async def get_queue_status():
    """Detailed breakdown of processing queue."""
    return {"queue": get_queue_metrics()}

@router.get("/stats", response_model=StatsResponse)
async def get_system_stats():
    stats = get_stats()
    # Add reading velocity
    with get_db() as conn:
        saved_week = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE created_at > datetime('now','-7 days')"
        ).fetchone()[0]
        read_week = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE read_at > datetime('now','-7 days')"
        ).fetchone()[0]
        entity_count = conn.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
        graph_edges = conn.execute("SELECT COUNT(*) FROM entity_cooccurrence").fetchone()[0]

    return {
        **stats,
        "saved_this_week": saved_week,
        "read_this_week": read_week,
        "entity_count": entity_count,
        "graph_edges": graph_edges,
    }

@router.get("/insights", response_model=InsightsResponse)
async def get_insights():
    """surfaces recent graph analysis results from logs."""
    with get_db() as conn:
        row = conn.execute(
            """SELECT detail FROM logs 
               WHERE component='agent.graph' 
               AND message='Nightly analysis complete'
               ORDER BY created_at DESC LIMIT 1"""
        ).fetchone()
        
    if not row:
        return {"trending_topics": [], "central_concepts": [], "suggested_connections": [], "generated_at": ""}
        
    try:
        data = json.loads(row["detail"])
        return {
            "trending_topics": data.get("trending_topics", []),
            "central_concepts": data.get("central_concepts", []),
            "suggested_connections": data.get("suggested_connections", []),
            "generated_at": data.get("generated_at", "")
        }
    except Exception:
        return {"trending_topics": [], "central_concepts": [], "suggested_connections": [], "generated_at": ""}

@router.get("/logs")
async def get_logs(limit: int = Query(50), level: Optional[str] = None):
    with get_db() as conn:
        if level:
            rows = conn.execute(
                "SELECT * FROM logs WHERE level=? ORDER BY created_at DESC LIMIT ?",
                (level, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM logs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
    return {"logs": [dict(r) for r in rows]}

@router.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}

@router.get("/system/export")
async def export_brain_data():
    """Generates a full JSON export of articles, feeds, and analytics."""
    with get_db() as conn:
        articles = [dict(r) for r in conn.execute("SELECT * FROM articles").fetchall()]
        feeds = [dict(r) for r in conn.execute("SELECT * FROM rss_feeds").fetchall()]
        entities = [dict(r) for r in conn.execute("SELECT * FROM entities").fetchall()]
        
    export_data = {
        "metadata": {
            "version": "1.0",
            "exported_at": datetime.now().isoformat(),
            "app": "Second Brain"
        },
        "articles": articles,
        "rss_feeds": feeds,
        "knowledge_graph": {
            "entities": entities
        }
    }
    return export_data
