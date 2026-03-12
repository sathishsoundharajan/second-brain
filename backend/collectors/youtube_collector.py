"""
collectors/youtube_collector.py — YouTube Data API v3 collector.

Pulls liked videos and Watch Later playlist automatically every N hours.
Requires: YouTube Data API v3 key + OAuth2 for private playlists.

First-run: opens browser for OAuth consent. Token auto-refreshes after.
"""

import json
import logging
from pathlib import Path

from config import settings
from database import article_exists, create_article, db_log
from utils.platform_detector import clean_url

logger = logging.getLogger("collector.youtube")


def get_youtube_service():
    """Build authenticated YouTube API service."""
    try:
        from googleapiclient.discovery import build
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        import pickle

        SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]
        token_path = Path("./data/youtube_token.pickle")
        creds = None

        if token_path.exists():
            with open(token_path, "rb") as f:
                creds = pickle.load(f)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    settings.YOUTUBE_CLIENT_SECRETS_FILE, SCOPES
                )
                creds = flow.run_local_server(port=0)
            with open(token_path, "wb") as f:
                pickle.dump(creds, f)

        return build("youtube", "v3", credentials=creds)
    except Exception as e:
        logger.error("Failed to build YouTube service: %s", e)
        return None


async def collect_liked_videos(service, max_results: int = 50) -> int:
    """Collect recently liked videos. Returns count of new saves."""
    saved = 0
    try:
        request = service.videos().list(
            part="snippet,contentDetails,statistics",
            myRating="like",
            maxResults=min(max_results, 50),
        )
        response = request.execute()

        for item in response.get("items", []):
            snippet = item.get("snippet", {})
            video_id = item["id"]
            url = f"https://www.youtube.com/watch?v={video_id}"
            url = clean_url(url)

            if article_exists(url):
                continue

            duration_str = item.get("contentDetails", {}).get("duration", "PT0S")
            duration_secs = _parse_duration(duration_str)

            article_data = {
                "url": url,
                "title": snippet.get("title"),
                "author": snippet.get("channelTitle"),
                "thumbnail_url": (
                    snippet.get("thumbnails", {}).get("high", {}).get("url")
                    or snippet.get("thumbnails", {}).get("default", {}).get("url")
                ),
                "source": "youtube",
                "platform": "youtube",
                "content_type": "video",
                "youtube_video_id": video_id,
                "youtube_channel": snippet.get("channelTitle"),
                "youtube_duration": duration_secs,
                "published_at": snippet.get("publishedAt"),
                "extraction_status": "pending",
                "ai_status": "pending",
            }
            create_article(article_data)
            saved += 1

    except Exception as e:
        logger.error("Error collecting liked videos: %s", e)

    return saved


async def collect_watch_later(service, max_results: int = 50) -> int:
    """Collect Watch Later playlist items."""
    saved = 0
    try:
        # Get Watch Later playlist ID (WL)
        channels_resp = service.channels().list(
            part="contentDetails", mine=True
        ).execute()
        if not channels_resp.get("items"):
            return 0

        wl_id = (
            channels_resp["items"][0]
            .get("contentDetails", {})
            .get("relatedPlaylists", {})
            .get("watchLater", "WL")
        )

        request = service.playlistItems().list(
            part="snippet,contentDetails",
            playlistId=wl_id,
            maxResults=min(max_results, 50),
        )
        response = request.execute()

        for item in response.get("items", []):
            snippet = item.get("snippet", {})
            video_id = snippet.get("resourceId", {}).get("videoId")
            if not video_id:
                continue

            url = clean_url(f"https://www.youtube.com/watch?v={video_id}")
            if article_exists(url):
                continue

            article_data = {
                "url": url,
                "title": snippet.get("title"),
                "author": snippet.get("videoOwnerChannelTitle"),
                "thumbnail_url": (
                    snippet.get("thumbnails", {}).get("high", {}).get("url")
                ),
                "source": "youtube",
                "platform": "youtube",
                "content_type": "video",
                "youtube_video_id": video_id,
                "youtube_channel": snippet.get("videoOwnerChannelTitle"),
                "published_at": snippet.get("publishedAt"),
                "extraction_status": "pending",
                "ai_status": "pending",
            }
            create_article(article_data)
            saved += 1

    except Exception as e:
        logger.error("Error collecting Watch Later: %s", e)

    return saved


def _parse_duration(duration: str) -> int:
    """Convert ISO 8601 duration (PT4M13S) to seconds."""
    import re
    match = re.match(
        r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration
    )
    if not match:
        return 0
    hours   = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


async def run_collector():
    """Main entry point — called by APScheduler."""
    if not settings.YOUTUBE_CLIENT_SECRETS_FILE:
        logger.info("YouTube credentials not configured — skipping")
        return

    service = get_youtube_service()
    if not service:
        return

    liked  = await collect_liked_videos(service)
    wl     = await collect_watch_later(service)
    total  = liked + wl

    db_log("INFO", "collector.youtube", f"YouTube collection complete", {
        "liked": liked, "watch_later": wl, "total_new": total
    })
    logger.info("YouTube collected: %d liked + %d Watch Later = %d new", liked, wl, total)
