"""
main.py — FastAPI application entry point.

Handles:
  - App lifespan (startup/shutdown)
  - All REST API endpoints
  - Telegram bot background task
  - Scheduler startup
  - CORS for browser extension
"""

import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from config import settings
from database import (
    init_db, article_exists, create_article,
    get_article, list_articles, update_article,
    get_stats, get_db, db_log
)
from utils.platform_detector import detect_platform, clean_url, extract_youtube_video_id
from scheduler import scheduler, setup_scheduler
from agents.graph_agent import build_graph_json

# ── Logging ───────────────────────────────────────────────────
log_dir = Path(settings.DATABASE_PATH).parent
log_dir.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(log_dir / "secondbrain.log"),
    ],
)
logger = logging.getLogger("main")


# ── Lifespan ─────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    logger.info("=== Second Brain starting up ===")
    settings.validate()

    # Initialise DB
    init_db()
    logger.info("Database ready")

    # Start scheduler
    setup_scheduler()
    scheduler.start()
    logger.info("Scheduler started")

    # Start Telegram bot
    bot_task = None
    if settings.TELEGRAM_BOT_TOKEN:
        from collectors.telegram_collector import start_bot, stop_bot
        bot_task = asyncio.create_task(start_bot())
        logger.info("Telegram bot task created")

    # Run collectors once on startup
    asyncio.create_task(_startup_collect())

    yield  # Server is live

    # Graceful shutdown
    logger.info("=== Second Brain shutting down ===")
    if bot_task:
        from collectors.telegram_collector import stop_bot
        await stop_bot()
    scheduler.shutdown(wait=False)
    logger.info("Shutdown complete")


async def _startup_collect():
    """Run collectors once at startup to catch up on any missed items."""
    await asyncio.sleep(5)  # Brief delay for everything to initialise
    try:
        from collectors.rss_collector import run_collector as rss_collect
        await rss_collect()
    except Exception as e:
        logger.warning("Startup RSS collect failed: %s", e)


# ── App ───────────────────────────────────────────────────────

app = FastAPI(
    title="Second Brain API",
    description="Personal Knowledge Aggregator",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS for browser extension and local frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",   # Next.js frontend
        "http://localhost:3001",
        "chrome-extension://*",    # Browser extension
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Auth dependency (for browser extension) ───────────────────

def verify_extension_token(x_api_secret: Optional[str] = Header(None)):
    """Verify browser extension API secret. Skip if not configured."""
    if not settings.API_SECRET:
        return True  # No secret configured → open (localhost only anyway)
    if x_api_secret != settings.API_SECRET:
        raise HTTPException(status_code=401, detail="Invalid API secret")
    return True


# ── Pydantic models ───────────────────────────────────────────

class ArticleCreate(BaseModel):
    url: str
    title: Optional[str] = None
    highlight: Optional[str] = None  # Selected text from browser extension
    source: str = "extension"
    notes: Optional[str] = None
    tags: Optional[str] = None


class FeedCreate(BaseModel):
    url: str
    name: str
    category: str = "general"


class ArticleUpdate(BaseModel):
    title: Optional[str] = None
    notes: Optional[str] = None
    is_read: Optional[int] = None
    is_starred: Optional[int] = None
    tags: Optional[str] = None


# ── Health ────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


# ── Articles ─────────────────────────────────────────────────

@app.get("/api/articles")
async def get_articles(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    platform: Optional[str] = None,
    is_read: Optional[int] = None,
    is_starred: Optional[int] = None,
    source: Optional[str] = None,
    search: Optional[str] = None,
):
    articles = list_articles(
        limit=limit,
        offset=offset,
        platform=platform,
        source=source,
        is_read=is_read,
        is_starred=is_starred,
        search=search,
    )
    return {"articles": articles, "count": len(articles), "offset": offset}


@app.get("/api/articles/{article_id}")
async def get_article_detail(article_id: int):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    # Fetch related articles via shared entities
    related = _get_related_articles(article_id, limit=5)
    return {**article, "related": related}


@app.post("/api/articles")
async def save_article(
    body: ArticleCreate,
    _: bool = Depends(verify_extension_token),
):
    """Save article from browser extension or API."""
    url = clean_url(body.url)
    platform, content_type = detect_platform(url)
    
    # If it's an RSS feed, add to feeds instead of articles (even if it exists as an article)
    if platform == "rss":
        from collectors.rss_collector import add_feed
        add_feed(url, body.title or url, "general")
        return {"saved": True, "article_id": None, "platform": "rss", "type": "feed"}

    if article_exists(url):
        return {"saved": False, "duplicate": True}

    video_id = extract_youtube_video_id(url) if platform == "youtube" else None

    data = {
        "url": url,
        "title": body.title,
        "source": body.source,
        "platform": platform,
        "content_type": content_type,
        "extraction_status": "pending",
        "ai_status": "pending",
        "notes": body.notes,
        "tags": body.tags,
    }
    if video_id:
        data["youtube_video_id"] = video_id

    article_id = create_article(data)
    db_log("INFO", "api", "Article saved via API", {"url": url, "id": article_id})
    return {"saved": True, "article_id": article_id, "platform": platform}


@app.patch("/api/articles/{article_id}")
async def patch_article(article_id: int, body: ArticleUpdate):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    
    update_data = body.model_dump(exclude_unset=True)
    if update_data:
        update_article(article_id, update_data)
    return {"updated": True}


@app.patch("/api/articles/{article_id}/read")
async def mark_read(article_id: int):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    from datetime import datetime
    update_article(article_id, {"is_read": 1, "read_at": datetime.now().isoformat()})
    return {"updated": True}


@app.patch("/api/articles/{article_id}/star")
async def toggle_star(article_id: int):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    new_val = 0 if article.get("is_starred") else 1
    update_article(article_id, {"is_starred": new_val})
    return {"is_starred": bool(new_val)}


@app.patch("/api/articles/{article_id}/archive")
async def archive_article(article_id: int):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    update_article(article_id, {"is_archived": 1, "is_read": 1})
    return {"archived": True}


@app.delete("/api/articles/{article_id}")
async def delete_article(article_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM articles WHERE id=?", (article_id,))
    return {"deleted": True}


# ── Stats ─────────────────────────────────────────────────────

@app.get("/api/stats")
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


@app.get("/api/insights")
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
        return {"insights": None}
        
    try:
        return {"insights": json.loads(row["detail"])}
    except Exception:
        return {"insights": None}


@app.get("/api/articles/{article_id}/export")
async def export_article(article_id: int):
    """Export article and notes to Markdown."""
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    tags = json.loads(article.get("tags", "[]"))
    tag_str = ", ".join(tags)

    md = f"""# {article.get('title', 'Untethered Node')}

**Source:** {article.get('url')}
**Platform:** {article.get('platform', 'unknown')}
**Taxonomy:** {tag_str}
**Captured:** {article.get('created_at')}

## Summary
{article.get('summary', 'No summary available.')}

## Personal Thoughts
{article.get('notes', '_No notes recorded._')}

---
**Neural Connection:** {len(_get_related_articles(article_id))} related items found in graph.
"""
    return {"markdown": md, "filename": f"insight_{article_id}.md"}


# ── Graph ─────────────────────────────────────────────────────

@app.get("/api/graph")
async def get_graph(
    min_weight: int = Query(1, ge=1),
    limit: int = Query(300, ge=10, le=1000),
    tag: Optional[str] = None,
    platform: Optional[str] = None,
):
    from agents.graph_agent import build_graph_json
    return build_graph_json(min_weight=min_weight, limit_nodes=limit, tag=tag, platform=platform)


@app.get("/api/graph/entity/{entity_id}/articles")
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


# ── Feeds ─────────────────────────────────────────────────────

@app.get("/api/feeds")
async def list_feeds():
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM rss_feeds ORDER BY name").fetchall()
    return {"feeds": [dict(r) for r in rows]}


@app.post("/api/feeds")
async def add_feed(body: FeedCreate):
    from collectors.rss_collector import add_feed as _add_feed
    _add_feed(body.url, body.name, body.category)
    return {"added": True}


@app.delete("/api/feeds/{feed_id}")
async def delete_feed(feed_id: int):
    with get_db() as conn:
        conn.execute("UPDATE rss_feeds SET is_active=0 WHERE id=?", (feed_id,))
    return {"deactivated": True}


# ── Digest ────────────────────────────────────────────────────

@app.post("/api/digest/send")
async def trigger_digest():
    """Manually trigger morning digest — useful for testing."""
    from agents.resurfacing_agent import send_morning_digest
    asyncio.create_task(send_morning_digest())
    return {"triggered": True}


# ── Logs ──────────────────────────────────────────────────────

@app.get("/api/logs")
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


# ── Helpers ───────────────────────────────────────────────────

def _get_related_articles(article_id: int, limit: int = 5) -> list[dict]:
    """Articles sharing entities with the given article."""
    with get_db() as conn:
        entity_ids = [
            r["entity_id"] for r in conn.execute(
                "SELECT entity_id FROM article_entities WHERE article_id=?",
                (article_id,)
            ).fetchall()
        ]
        if not entity_ids:
            return []

        placeholders = ",".join("?" * len(entity_ids))
        rows = conn.execute(
            f"""SELECT a.id, a.title, a.url, a.platform, a.reading_time_min,
                       a.is_read, COUNT(ae.entity_id) as shared_entities
                FROM articles a
                JOIN article_entities ae ON ae.article_id = a.id
                WHERE ae.entity_id IN ({placeholders})
                  AND a.id != ?
                GROUP BY a.id
                ORDER BY shared_entities DESC, a.created_at DESC
                LIMIT ?""",
            entity_ids + [article_id, limit]
        ).fetchall()
    return [dict(r) for r in rows]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=settings.APP_PORT,
        reload=False,
        log_level=settings.LOG_LEVEL.lower(),
    )
