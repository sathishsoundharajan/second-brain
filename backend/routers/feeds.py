from fastapi import APIRouter
from typing import List
import asyncio
from database import get_db
from schemas import FeedCreate, FeedListResponse

router = APIRouter(prefix="/api", tags=["Feeds"])

@router.get("/feeds", response_model=FeedListResponse)
async def list_feeds():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM rss_feeds ORDER BY name").fetchall()
    return {"feeds": [dict(r) for r in rows]}

@router.post("/feeds")
async def add_feed(body: FeedCreate):
    from collectors.rss_collector import add_feed as _add_feed
    _add_feed(body.url, body.name, body.category)
    return {"added": True}

@router.delete("/feeds/{feed_id}")
async def delete_feed(feed_id: int):
    with get_db() as conn:
        conn.execute("UPDATE rss_feeds SET is_active=0 WHERE id=?", (feed_id,))
    return {"deactivated": True}

@router.post("/digest/send")
async def trigger_digest():
    """Manually trigger morning digest — useful for testing."""
    from agents.resurfacing_agent import send_morning_digest
    asyncio.create_task(send_morning_digest())
    return {"triggered": True}
