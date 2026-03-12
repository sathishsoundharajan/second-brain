from abc import ABC, abstractmethod
from typing import Optional, Dict, Any

class BaseExtractor(ABC):
    """
    Abstract base class for all content extractors.
    """
    
    @abstractmethod
    async def extract(self, url: str, **kwargs) -> Dict[str, Any]:
        """
        Extract content from the given URL.
        Returns a dictionary with:
            - clean_text (str)
            - title (Optional[str])
            - extraction_status (str: "done", "partial", "failed")
            - _extractor (str: identifier of the extractor used)
            - ... other optional metadata
        """
        pass
