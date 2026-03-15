import logging
import re

from .base import BaseExtractor
from .github import GitHubExtractor
from .linkedin import LinkedInExtractor
from .twitter import TwitterExtractor
from .vision import VisionExtractor
from .web import WebExtractor
from .youtube import YouTubeExtractor

logger = logging.getLogger("extractors.registry")

class ExtractorRegistry:
    """
    Registry for content extractors, routing URLs to the appropriate implementation.
    """

    def __init__(self):
        self._extractors: dict[str, BaseExtractor] = {}
        self._platform_patterns: dict[str, str] = {
            "twitter": r"(x\.com|twitter\.com)",
            "linkedin": r"linkedin\.com",
            "youtube": r"(youtube\.com|youtu\.be)",
            "github": r"github\.com",
        }
        self._setup_defaults()

    def _setup_defaults(self):

        self.register("twitter", TwitterExtractor())
        self.register("linkedin", LinkedInExtractor())
        self.register("youtube", YouTubeExtractor())
        self.register("github", GitHubExtractor())
        self.register("web", WebExtractor())
        self.register("vision", VisionExtractor())

    def register(self, name: str, extractor: BaseExtractor):
        self._extractors[name] = extractor
        logger.debug("Registered extractor: %s", name)

    def get_extractor_for_url(self, url: str, platform: str | None = None) -> BaseExtractor:
        # 1. Explicit platform check
        if platform in self._extractors:
            return self._extractors[platform]

        # 2. Pattern matching
        for name, pattern in self._platform_patterns.items():
            if re.search(pattern, url, re.IGNORECASE):
                if name in self._extractors:
                    return self._extractors[name]

        # 3. Default to web
        return self._extractors.get("web")

# Global registry instance
registry = ExtractorRegistry()
