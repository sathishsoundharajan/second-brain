"""
platform_detector.py — Classify any URL into platform + content_type.
Used by the Telegram bot and Agent 1 (Intake Agent).
"""

import re
from urllib.parse import urlparse
from typing import Tuple


PLATFORM_PATTERNS: list[Tuple[list[str], str, str]] = [
    # (url_patterns, platform, content_type)
    (["youtube.com/watch", "youtu.be/", "youtube.com/shorts/"],    "youtube",   "video"),
    (["youtube.com/playlist"],                                       "youtube",   "playlist"),
    (["linkedin.com/posts/", "linkedin.com/feed/update/",
      "linkedin.com/pulse/"],                                        "linkedin",  "post"),
    (["linkedin.com/in/"],                                           "linkedin",  "profile"),
    (["twitter.com/", "x.com/"],                                     "twitter",   "post"),
    (["medium.com/", ".medium.com/"],                                "medium",    "article"),
    (["substack.com/"],                                              "newsletter","article"),
    (["github.com/"],                                                "github",    "repo"),
    (["arxiv.org/abs/", "arxiv.org/pdf/"],                          "arxiv",     "paper"),
    (["dev.to/"],                                                    "devto",     "article"),
    (["hackernews.com", "news.ycombinator.com"],                    "hackernews","post"),
    (["reddit.com/r/"],                                              "reddit",    "post"),
    (["notion.so/"],                                                 "notion",    "doc"),
    (["feeds.feedburner.com/", "/rss", "/feed", ".xml"],             "rss",       "feed"),
]


def detect_platform(url: str) -> Tuple[str, str]:
    """
    Returns (platform, content_type) for a URL.
    Falls back to ('blog', 'article') for unknown URLs.
    """
    url_lower = url.lower()
    for patterns, platform, content_type in PLATFORM_PATTERNS:
        if any(p in url_lower for p in patterns):
            return platform, content_type
    return "blog", "article"


def extract_youtube_video_id(url: str) -> str | None:
    """Extract YouTube video ID from any YouTube URL format."""
    patterns = [
        r"youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})",
        r"youtu\.be/([a-zA-Z0-9_-]{11})",
        r"youtube\.com/shorts/([a-zA-Z0-9_-]{11})",
        r"youtube\.com/embed/([a-zA-Z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def extract_urls_from_text(text: str) -> list[str]:
    """Extract all URLs from a block of text."""
    url_pattern = re.compile(
        r"https?://[^\s<>\"{}|\\^`\[\]']+"
    )
    return url_pattern.findall(text)


def clean_url(url: str) -> str:
    """Remove tracking params, normalise URL."""
    # Strip common tracking parameters
    tracking_params = {
        "utm_source", "utm_medium", "utm_campaign", "utm_term",
        "utm_content", "fbclid", "gclid", "ref", "source",
        "feature", "si",  # YouTube sharing param
    }
    try:
        parsed = urlparse(url)
        if parsed.query:
            from urllib.parse import parse_qs, urlencode
            params = parse_qs(parsed.query, keep_blank_values=False)
            clean_params = {k: v for k, v in params.items() if k not in tracking_params}
            clean_query = urlencode(clean_params, doseq=True)
            # Rebuild URL without tracking params
            url = parsed._replace(query=clean_query).geturl()
    except Exception:
        pass
    return url.rstrip("/")
