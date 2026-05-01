"""Abstract base for all platform scrapers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List


@dataclass
class PlatformResult:
    """Standardized result from any platform."""
    platform: str = ""
    product_id: str = ""
    product_name: str = ""
    product_url: str = ""
    shop_name: str = ""
    price: float = 0.0
    original_price: Optional[float] = None
    currency: str = "CNY"
    discount_pct: float = 0.0
    sales_count: int = 0
    rating: float = 0.0
    images: List[str] = field(default_factory=list)
    specs: Dict[str, str] = field(default_factory=dict)
    error: Optional[str] = None


class Platform(ABC):
    """Base class for platform scrapers."""

    name: str = "unknown"
    base_url: str = ""
    currency: str = "CNY"

    @abstractmethod
    def extract_product_id(self, url: str) -> Optional[str]:
        """Extract product ID from URL."""
        ...

    @abstractmethod
    def fetch_product(self, url: str, cookies: Optional[Dict[str, str]] = None) -> PlatformResult:
        """Fetch product details including price."""
        ...

    @abstractmethod
    def search_products(self, keyword: str, limit: int = 10) -> List[PlatformResult]:
        """Search products by keyword."""
        ...

    def _safe_float(self, val: Any, default: float = 0.0) -> float:
        """Safely convert to float."""
        import re
        if val is None:
            return default
        cleaned = re.sub(r'[^\d.]', '', str(val))
        try:
            return float(cleaned) if cleaned else default
        except (ValueError, TypeError):
            return default
