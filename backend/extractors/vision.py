import base64
import logging
import asyncio
import httpx
from typing import Dict, Any, Optional
from playwright.async_api import async_playwright
from config import settings
from .base import BaseExtractor
from .utils import HEADERS

logger = logging.getLogger("extractors.vision")

VISION_PROMPT = """You are a helpful assistant. I am showing you a screenshot of a webpage that was blocked from traditional text extraction.
Please look at this image and extract ONLY the main textual content (the post, article, or tweet). 
Ignore navigation bars, ads, sidebar trending topics, and footer links.
Return just the extracted text. If it is a tweet, include the author and the tweet content.
"""

class VisionExtractor(BaseExtractor):
    async def extract(self, url: str, **kwargs) -> Dict[str, Any]:
        """Vision-based extraction: Take a screenshot and use Ollama Vision to extract text."""
        logger.info("Starting Vision-based extraction for %s", url)
        
        screenshot_b64 = await self._capture_screenshot(url)
        if not screenshot_b64:
            return {"extraction_status": "failed", "_extractor": "vision"}

        text = await self._call_vision_llm(screenshot_b64)
        if text and len(text) > 20:
            return {
                "clean_text": text,
                "word_count": len(text.split()),
                "reading_time_min": max(1, len(text.split()) // 200),
                "extraction_status": "done",
                "_extractor": "playwright/vision",
            }

        return {"extraction_status": "failed", "_extractor": "vision"}

    async def _capture_screenshot(self, url: str) -> Optional[str]:
        """Capture a screenshot of the page using Playwright and return Base64."""
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(
                    viewport={'width': 1280, 'height': 1200}, # Taller for full content
                    user_agent=HEADERS["User-Agent"]
                )
                page = await context.new_page()
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                
                # Check for login walls before screenshot
                content = await page.content()
                is_wall = any(wall in content for wall in ["Sign in to X", "Sign in to Twitter", "Sign Up | LinkedIn"]) or any(wall in page.url for wall in ["/login", "/signup"])
                
                if is_wall:
                    logger.info("Vision hit a login wall at %s, aborting", page.url)
                    await browser.close()
                    return None

                # Force a small scroll to trigger lazy loads
                await page.mouse.wheel(0, 500)
                await asyncio.sleep(2)

                # Take screenshot
                screenshot_bytes = await page.screenshot(type='png')
                await browser.close()
                return base64.b64encode(screenshot_bytes).decode('utf-8')
        except Exception as e:
            logger.error("Vision screenshot failed: %s", e)
            return None

    async def _call_vision_llm(self, image_b64: str) -> Optional[str]:
        """Call Ollama with the vision model (default: llava)."""
        model = getattr(settings, "OLLAMA_VISION_MODEL", "llava")
        try:
            async with httpx.AsyncClient(timeout=120) as client:
                resp = await client.post(
                    f"{settings.OLLAMA_BASE_URL}/api/generate",
                    json={
                        "model": model,
                        "prompt": VISION_PROMPT,
                        "stream": False,
                        "images": [image_b64],
                        "options": {"temperature": 0.1}
                    }
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return data.get("response", "").strip()
        except Exception as e:
            logger.error("Vision LLM call failed: %s", e)
        return None
