import logging
import trafilatura
import httpx
from io import BytesIO
from typing import Dict, Any, Optional
from .base import BaseExtractor
from .utils import fetch_html, fetch_with_browser

logger = logging.getLogger("extractors.web")

class WebExtractor(BaseExtractor):
    async def extract(self, url: str, **kwargs) -> Dict[str, Any]:
        """General web article extraction with PDF support and JS fallback."""
        if url.lower().endswith(".pdf"):
            return await self._extract_pdf(url)

        html = await fetch_html(url)
        if html:
            result = await self._extract_with_trafilatura(url, html)
            if result:
                return result
            
            # JS Fallback
            if "<div id=\"root\"" in html or "<div id=\"__next\"" in html:
                logger.info("Page seems to need JS — trying playwright for %s", url)
                js_html = await fetch_with_browser(url)
                if js_html:
                    result = await self._extract_with_trafilatura(url, js_html)
                    if result:
                        result["_extractor"] = "playwright/trafilatura"
                        return result

        # Universal Cleanup Fallback
        logger.info("Universal cleanup: trying playwright for %s", url)
        js_html = await fetch_with_browser(url)
        if js_html:
            result = await self._extract_with_trafilatura(url, js_html)
            if result:
                result["_extractor"] = "playwright/trafilatura"
                return result

        return {
            "clean_text": f"Article saved: {url}\n\nNote: Extraction failed or site is gated.",
            "word_count": 10,
            "extraction_status": "partial",
            "_extractor": "none",
        }

    async def _extract_pdf(self, url: str) -> Dict[str, Any]:
        """Extract text from PDF using pypdf."""
        try:
            from pypdf import PdfReader
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.get(url)
                if resp.status_code == 200:
                    pdf = PdfReader(BytesIO(resp.content))
                    text = ""
                    for page in pdf.pages:
                        text += page.extract_text() + "\n"
                    
                    if len(text.strip()) > 100:
                        return {
                            "clean_text": text.strip(),
                            "word_count": len(text.split()),
                            "reading_time_min": max(1, len(text.split()) // 200),
                            "extraction_status": "done",
                            "_extractor": "pypdf",
                        }
        except Exception as e:
            logger.error("PDF extraction failed for %s: %s", url, e)
        return {}

    async def _extract_with_trafilatura(self, url: str, html: str) -> Optional[Dict[str, Any]]:
        try:
            result = trafilatura.bare_extraction(
                html, url=url,
                include_comments=False,
                include_tables=True,
                favor_precision=True,
            )
            
            # Trafilatura compatibility check
            def get_val(obj, key, default=None):
                if isinstance(obj, dict): return obj.get(key, default)
                return getattr(obj, key, default)

            text = get_val(result, "text")
            if text and len(text) > 150:
                return {
                    "clean_text": text,
                    "title": get_val(result, "title"),
                    "author": get_val(result, "author"),
                    "published_at": get_val(result, "date"),
                    "word_count": len(text.split()),
                    "reading_time_min": max(1, len(text.split()) // 200),
                    "extraction_status": "done",
                    "_extractor": "trafilatura",
                }
        except Exception as e:
            logger.debug("trafilatura error: %s", e)
        return None
