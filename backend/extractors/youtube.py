import re
import logging
import trafilatura
from typing import Dict, Any
from .base import BaseExtractor
from .utils import fetch_with_browser
from utils.platform_detector import extract_youtube_video_id

logger = logging.getLogger("extractors.youtube")

class YouTubeExtractor(BaseExtractor):
    async def extract(self, url: str, **kwargs) -> Dict[str, Any]:
        """YouTube extraction via transcript API or metadata fallback."""
        video_id = extract_youtube_video_id(url)
        if not video_id:
            return {}

        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            api = YouTubeTranscriptApi()
            transcript_list = api.list(video_id)

            transcript = None
            for getter in [
                lambda: transcript_list.find_manually_created_transcript(["en"]),
                lambda: transcript_list.find_generated_transcript(["en"]),
                lambda: next(iter(transcript_list)),
            ]:
                try:
                    transcript = getter()
                    break
                except Exception:
                    continue

            if transcript:
                raw = transcript.fetch()
                def get_text(item):
                    if isinstance(item, dict): return item.get("text", "")
                    return getattr(item, "text", "")

                clean_text = " ".join(get_text(item) for item in raw).replace("\n", " ")
                return {
                    "title": "YouTube Video", # Placeholder for AI enrichment
                    "clean_text": clean_text,
                    "word_count": len(clean_text.split()),
                    "reading_time_min": max(1, len(clean_text.split()) // 150),
                    "extraction_status": "done",
                    "_extractor": "youtube_transcript",
                }
        except Exception as e:
            logger.debug("YouTube transcript failed for %s: %s", video_id, e)

        # Fallback to metadata
        logger.info("YouTube transcript unavailable for %s — attempting metadata extraction", video_id)
        html = await fetch_with_browser(url)
        if html:
            result = trafilatura.bare_extraction(html)
            
            def get_val(obj, key, default=None):
                if isinstance(obj, dict): return obj.get(key, default)
                return getattr(obj, key, default)

            title = get_val(result, "title")
            if not title:
                match = re.search(r"<title>(.*?)</title>", html, re.IGNORECASE)
                if match:
                    title = match.group(1).replace(" - YouTube", "")

            if title:
                text = f"YouTube video: {title}\n\nDescription:\n{get_val(result, 'text', 'No description found.')}"
                return {
                    "title": title,
                    "clean_text": text,
                    "word_count": len(text.split()),
                    "reading_time_min": 1,
                    "extraction_status": "done",
                    "_extractor": "playwright/youtube_meta",
                }

        return {
            "title": "YouTube Video",
            "clean_text": f"YouTube video saved: {url}\n\nNo transcript or metadata available.",
            "word_count": 10,
            "reading_time_min": 1,
            "extraction_status": "partial",
            "_extractor": "url_only",
        }
