import json
from datetime import datetime

from fastapi import APIRouter, Query

from database import get_db, get_queue_metrics, get_stats
from schemas import InsightsResponse, StatsResponse

router = APIRouter(prefix="/api", tags=["System"])

@router.get("/system/queue")
async def get_queue_status():
    """Detailed breakdown of processing queue."""
    return {"queue": get_queue_metrics()}

@router.get("/system/network")
async def get_network_info():
    """Returns local network access details."""
    import config
    return {
        "local_ip": config.settings.LOCAL_IP,
        "port": config.settings.APP_PORT,
        "access_url": f"http://{config.settings.LOCAL_IP}:{config.settings.APP_PORT}"
    }

@router.get("/system/notifications")
async def get_notification_counts():
    """Returns counts for unread (new) and pending processing."""
    with get_db() as conn:
        new_unread = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE is_read=0 AND source != 'system'"
        ).fetchone()[0]
        
        pending_queue = conn.execute(
            "SELECT COUNT(*) FROM queue WHERE status='pending'"
        ).fetchone()[0]
        
    return {
        "unread_count": new_unread,
        "pending_count": pending_queue
    }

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
        return {"insights": {}}

    try:
        return {"insights": json.loads(row["detail"])}
    except Exception:
        return {"insights": {}}

@router.get("/logs")
async def get_logs(limit: int = Query(50), level: str | None = None):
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
    return {"status": "ok", "version": "1.1.0"}

@router.get("/system/config")
async def get_config():
    """Returns application configuration from DB merging with defaults."""
    from database import get_settings
    import config
    
    db_settings = get_settings()
    # Merge env-based defaults with DB overrides
    return {
        "collect_interval_hours": db_settings.get("collect_interval_hours", config.settings.COLLECT_INTERVAL_HOURS),
        "morning_digest_hour": db_settings.get("morning_digest_hour", config.settings.MORNING_DIGEST_HOUR),
        "theme": db_settings.get("theme", "light")
    }

@router.patch("/system/config")
async def update_config(data: dict):
    """Updates one or more configuration keys."""
    from database import update_setting
    for k, v in data.items():
        update_setting(k, v)
    return {"status": "updated"}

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
