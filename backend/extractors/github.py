import re
import logging
import httpx
from typing import Dict, Any
from .base import BaseExtractor
from .utils import HEADERS

logger = logging.getLogger("extractors.github")

class GitHubExtractor(BaseExtractor):
    async def extract(self, url: str, **kwargs) -> Dict[str, Any]:
        """GitHub: README via raw content API."""
        match = re.match(r"https?://github\.com/([^/]+)/([^/#?]+)", url)
        if not match:
            return {}
        owner, repo = match.group(1), match.group(2)
        for branch in ["main", "master"]:
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/README.md"
            try:
                async with httpx.AsyncClient(headers=HEADERS, timeout=15) as client:
                    resp = await client.get(raw_url)
                    if resp.status_code == 200 and len(resp.text) > 100:
                        text = resp.text
                        return {
                            "clean_text": text,
                            "title": f"{owner}/{repo}",
                            "word_count": len(text.split()),
                            "reading_time_min": max(1, len(text.split()) // 200),
                            "extraction_status": "done",
                            "_extractor": "github_raw",
                        }
            except Exception:
                continue
        return {}
