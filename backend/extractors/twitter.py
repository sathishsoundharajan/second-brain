import re
import logging
import httpx
import trafilatura
from typing import Dict, Any
from .base import BaseExtractor
from .utils import fetch_with_browser, HEADERS

logger = logging.getLogger("extractors.twitter")

class TwitterExtractor(BaseExtractor):
    async def extract(self, url: str, **kwargs) -> Dict[str, Any]:
        """X/Twitter extraction using Playwright with Nitter fallback."""
        # Try with a more specific tweet selector first
        html = await fetch_with_browser(url, wait_selector='[data-testid="tweetText"]')
        
        if html and html != "BLOCKED":
            text = trafilatura.extract(html, url=url, include_comments=False)
            
            if text:
                junk_indicators = [
                    "Trending now", "What’s happening", "Sign up now", 
                    "personalized timeline", "Making sure you're not a bot",
                    "administrator of this website has set up Anubis"
                ]
                is_junk = any(ind in text for ind in junk_indicators)
                
                if len(text) > 20 and not is_junk:
                    return {
                        "title": "Twitter Post",  # Placeholder for AI enrichment
                        "clean_text": text,
                        "word_count": len(text.split()),
                        "reading_time_min": 1,
                        "extraction_status": "done",
                        "_extractor": "playwright/twitter",
                    }
                elif is_junk:
                    logger.info("Captured junk/sidebar content for %s, falling back", url)

        # Fallback to nitter logic
        nitter_instances = [
            "nitter.poast.org",
            "nitter.privacydev.net",
            "nitter.1d4.us",
            "nitter.net",
            "nitter.cz",
            "nitter.it"
        ]
        tweet_id = re.search(r"/status/(\d+)", url)
        if not tweet_id:
            return self._url_only(url)

        tid = tweet_id.group(1)
        for instance in nitter_instances:
            nitter_url = f"https://{instance}/i/status/{tid}"
            try:
                async with httpx.AsyncClient(headers=HEADERS, timeout=10, follow_redirects=True) as client:
                    resp = await client.get(nitter_url)
                    if resp.status_code == 200:
                        text = trafilatura.extract(resp.text, url=nitter_url, include_comments=False)
                        
                        is_nitter_junk = not text or any(ind in text for ind in [
                            "Making sure you're not a bot",
                            "administrator of this website has set up Anubis",
                            "Perché i jeans vanno messi in frigo"
                        ])
                        
                        if text and len(text) > 20 and not is_nitter_junk:
                            return {
                                "title": "Twitter Post", # Placeholder for AI enrichment
                                "clean_text": text,
                                "word_count": len(text.split()),
                                "reading_time_min": 1,
                                "extraction_status": "done",
                                "_extractor": f"nitter/{instance}",
                            }
                        else:
                            logger.info("Nitter instance %s returned junk or bot wall, skipping", instance)
            except Exception:
                continue

        return self._url_only(url)

    def _url_only(self, url: str) -> Dict[str, Any]:
        """Fallback when tweet text cannot be extracted."""
        return {
            "title": f"Twitter Post: {url.split('/')[-1]}",
            "clean_text": f"Tweet saved: {url}\n\nNote: This content was preserved as a bookmark because direct automated extraction was blocked by X/Twitter security measures.",
            "word_count": 20,
            "reading_time_min": 1,
            "extraction_status": "partial",
            "_extractor": "url_only",
        }
