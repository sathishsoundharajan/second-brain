import re
import logging
import trafilatura
from typing import Dict, Any
from .base import BaseExtractor
from .utils import fetch_with_browser, fetch_html

logger = logging.getLogger("extractors.linkedin")

class LinkedInExtractor(BaseExtractor):
    async def extract(self, url: str, **kwargs) -> Dict[str, Any]:
        """LinkedIn extraction using Playwright with Embed fallback."""
        def get_val(obj, key, default=None):
            if isinstance(obj, dict): return obj.get(key, default)
            return getattr(obj, key, default)

        # 1. Try public post view
        html = await fetch_with_browser(url, wait_selector="p.update-components-update-v2__commentary")
        
        # 2. If blocked or failed, try EBEMD view
        if not html or html == "BLOCKED":
            # Extract activity ID
            # Example: ...activity-7123456789-abcd
            activity_id = None
            act_match = re.search(r"activity-(\d+)", url)
            if act_match:
                activity_id = act_match.group(1)
            else:
                # Try URN match
                urn_match = re.search(r"urn:li:(?:activity|share):(\d+)", url)
                if urn_match:
                    activity_id = urn_match.group(1)
            
            if activity_id:
                embed_url = f"https://www.linkedin.com/embed/feed/update/urn:li:share:{activity_id}"
                logger.info("LinkedIn main view blocked, trying embed view: %s", embed_url)
                html = await fetch_with_browser(embed_url, wait_selector=".breaking-news-v2-container, p")
        
        if html and html != "BLOCKED":
            result = trafilatura.bare_extraction(html, url=url)
            text = get_val(result, "text")
            
            if text and len(text) > 30:
                title = get_val(result, "title")
                if not title or "LinkedIn" in title:
                    match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE)
                    if match:
                        title = match.group(1)
                
                if title:
                    title = re.sub(r"\s*\|\s*.*\|\s*\d+\s*comments.*", "", title, flags=re.IGNORECASE).strip()
                    if "Sign Up" in title: title = "LinkedIn Post"

                return {
                    "clean_text": text,
                    "title": title or "LinkedIn Post",
                    "word_count": len(text.split()),
                    "reading_time_min": max(1, len(text.split()) // 200),
                    "extraction_status": "done",
                    "_extractor": "playwright/linkedin",
                }

        # Fallback to simple fetch/archive
        html = await fetch_html(url)
        if html:
            result = trafilatura.bare_extraction(html, url=url)
            text = get_val(result, "text")
            if text and len(text) > 150:
                title = get_val(result, "title")
                if title and "Sign Up" in title: title = "LinkedIn Post"
                return {
                    "clean_text": text,
                    "title": title or "LinkedIn Post",
                    "word_count": len(text.split()),
                    "reading_time_min": max(1, len(text.split()) // 200),
                    "extraction_status": "done",
                    "_extractor": "trafilatura/linkedin",
                }

        # LinkedIn blocked — store as URL-only bookmark
        return {
            "title": "LinkedIn Post",
            "clean_text": f"LinkedIn post saved: {url}\n\nNote: LinkedIn limits automated extraction. URL is preserved as your bookmark.",
            "word_count": 15,
            "reading_time_min": 1,
            "extraction_status": "partial",
            "_extractor": "url_only",
        }
