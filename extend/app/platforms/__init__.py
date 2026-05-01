from app.platforms.base import Platform, PlatformResult
from app.platforms.taobao import TaobaoPlatform
from app.platforms.alibaba1688 import Alibaba1688Platform
from app.platforms.jd import JDPlatform
from app.platforms.pinduoduo import PinduoduoPlatform

PLATFORMS = {
    "taobao": TaobaoPlatform,
    "1688": Alibaba1688Platform,
    "jd": JDPlatform,
    "pdd": PinduoduoPlatform,
}


def detect_platform(url: str) -> str:
    """Auto-detect platform from URL."""
    url_lower = url.lower()
    if "taobao.com" in url_lower or "tmall.com" in url_lower:
        return "taobao"
    elif "1688.com" in url_lower:
        return "1688"
    elif "jd.com" in url_lower or "jd.hk" in url_lower:
        return "jd"
    elif "pinduoduo.com" in url_lower or "yangkeduo.com" in url_lower:
        return "pdd"
    return "taobao"  # default


def get_platform(name: str) -> Platform:
    """Get platform instance by name."""
    cls = PLATFORMS.get(name.lower())
    if not cls:
        raise ValueError(f"Unknown platform: {name}")
    return cls()
