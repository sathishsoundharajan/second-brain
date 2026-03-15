import json
import logging
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

import collectors.rss_collector as rss_collector
import config
from database import (
    article_exists,
    bulk_delete_articles,
    bulk_update_articles,
    create_article,
    db_log,
    get_article,
    get_db,
    get_related_articles,
    list_articles,
    update_article,
)
from schemas import (
    ArticleBulkAction,
    ArticleCreate,
    ArticleListResponse,
    ArticleUpdate,
)
from utils.platform_detector import clean_url, detect_platform, extract_youtube_video_id

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/articles", tags=["Articles"])

def verify_extension_token(request: Request, x_api_secret: str | None = Header(None)):
    """Verify browser extension API secret. Skip if not configured or from local frontend."""
    if not config.settings.API_SECRET:
        return True

    # Trusted internal origins (web frontend)
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")

    logger.debug("Verify Token: Origin=%s, Referer=%s", origin, referer)

    trusted_origins = ["http://localhost:3000", "http://localhost:3001"]

    is_trusted = any(o in (origin or "") for o in trusted_origins) or \
                 any(o in (referer or "") for o in trusted_origins)

    if is_trusted:
        logger.debug("Trusted origin detected, bypassing secret check")
        return True

    if x_api_secret != config.settings.API_SECRET:
        raise HTTPException(status_code=401, detail="Invalid API secret")
    return True

@router.get("", response_model=ArticleListResponse)
async def get_articles(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    platform: str | None = None,
    is_read: int | None = None,
    is_starred: int | None = None,
    source: str | None = None,
    include_system: bool = Query(False),
    search: str | None = None,
):
    # Hide synthesis/system articles by default unless requested
    effective_source = source
    if not include_system and source is None:
        effective_source = "!system"

    articles = list_articles(
        limit=limit,
        offset=offset,
        platform=platform,
        source=effective_source,
        is_read=is_read,
        is_starred=is_starred,
        search=search,
    )
    return {"articles": articles, "total": len(articles)}

@router.get("/{article_id}")
async def get_article_detail(article_id: int):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    related = get_related_articles(article_id, limit=5)
    return {**article, "related": related}

@router.post("")
async def save_article(
    body: ArticleCreate,
    _: bool = Depends(verify_extension_token),
):
    """Save article from browser extension or API."""
    url = clean_url(body.url)
    platform, content_type = detect_platform(url)

    if platform == "rss":
        rss_collector.add_feed(url, body.title or url, "general")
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
        "extraction_status": "done" if body.clean_text else "pending",
        "ai_status": "pending",
        "notes": body.notes,
        "tags": body.tags,
        "raw_html": body.raw_html,
        "clean_text": body.clean_text,
        "thumbnail_url": body.thumbnail_url,
    }
    if body.selection:
        data["notes"] = (data["notes"] or "") + f"\n\nSelection:\n{body.selection}"
    if video_id:
        data["youtube_video_id"] = video_id

    article_id = create_article(data)
    db_log("INFO", "api", "Article saved via API", {"url": url, "id": article_id})
    return {"saved": True, "article_id": article_id, "platform": platform}

@router.patch("/{article_id}")
async def patch_article(article_id: int, body: ArticleUpdate):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    update_data = body.model_dump(exclude_unset=True)
    if update_data:
        update_article(article_id, update_data)
    return {"updated": True}

@router.patch("/{article_id}/read")
async def mark_read(article_id: int):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    update_article(article_id, {"is_read": 1, "read_at": datetime.now().isoformat()})
    return {"updated": True}

@router.patch("/{article_id}/star")
async def toggle_star(article_id: int):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    new_val = 0 if article.get("is_starred") else 1
    update_article(article_id, {"is_starred": new_val})
    return {"is_starred": bool(new_val)}

@router.patch("/{article_id}/archive")
async def archive_article(article_id: int):
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    update_article(article_id, {"is_archived": 1, "is_read": 1})
    return {"archived": True}

@router.delete("/{article_id}")
async def delete_article(article_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM articles WHERE id=?", (article_id,))
    return {"deleted": True}

@router.post("/bulk")
async def bulk_action(body: ArticleBulkAction):
    """Perform action on multiple articles."""
    if body.action == "delete":
        deleted = bulk_delete_articles(body.ids)
        return {"action": "delete", "count": deleted}

    update_data = {}
    if body.action == "read":
        update_data = {"is_read": 1, "read_at": datetime.now().isoformat()}
    elif body.action == "unread":
        update_data = {"is_read": 0}
    elif body.action == "star":
        update_data = {"is_starred": 1}
    elif body.action == "unstar":
        update_data = {"is_starred": 0}
    elif body.action == "archive":
        update_data = {"is_archived": 1, "is_read": 1}

    if update_data:
        updated = bulk_update_articles(body.ids, update_data)
        return {"action": body.action, "count": updated}

    raise HTTPException(status_code=400, detail=f"Unsupported action: {body.action}")

@router.get("/{article_id}/export")
async def export_article_route(article_id: int):
    """Export article and notes to Markdown."""
    article = get_article(article_id)
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")

    tags = json.loads(article.get("tags", "[]"))
    tag_str = ", ".join(tags)

    title = article.get('title') or (article.get('platform') + ' Post' if article.get('platform') else 'New Entry')
    md = f"""# {title}

**Source:** {article.get('url')}
**Platform:** {article.get('platform', 'unknown')}
**Taxonomy:** {tag_str}
**Captured:** {article.get('created_at')}

## Summary
{article.get('summary', 'No summary available.')}

## Personal Thoughts
{article.get('notes', '_No notes recorded._')}

---
**Neural Connection:** {len(get_related_articles(article_id))} related items found in graph.
"""
    return {"markdown": md, "filename": f"insight_{article_id}.md"}
