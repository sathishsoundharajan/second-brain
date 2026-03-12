import re
import logging
from typing import Dict, Type, Optional
from .base import BaseExtractor

logger = logging.getLogger("extractors.registry")

class ExtractorRegistry:
    """
    Registry for content extractors, routing URLs to the appropriate implementation.
    """
    
    def __init__(self):
        self._extractors: Dict[str, BaseExtractor] = {}
        self._platform_patterns: Dict[str, str] = {
            "twitter": r"(x\.com|twitter\.com)",
            "linkedin": r"linkedin\.com",
            "youtube": r"(youtube\.com|youtu\.be)",
            "github": r"github\.com",
        }
        self._setup_defaults()

    def _setup_defaults(self):
        from .twitter import TwitterExtractor
        from .linkedin import LinkedInExtractor
        from .youtube import YouTubeExtractor
        from .github import GitHubExtractor
        from .web import WebExtractor
        from .vision import VisionExtractor

        self.register("twitter", TwitterExtractor())
        self.register("linkedin", LinkedInExtractor())
        self.register("youtube", YouTubeExtractor())
        self.register("github", GitHubExtractor())
        self.register("web", WebExtractor())
        self.register("vision", VisionExtractor())

    def register(self, name: str, extractor: BaseExtractor):
        self._extractors[name] = extractor
        logger.debug("Registered extractor: %s", name)

    def get_extractor_for_url(self, url: str, platform: Optional[str] = None) -> BaseExtractor:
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
