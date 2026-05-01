"""
Cookie Grabber — extracts Taobao login cookies from local browsers.

Supports: Chrome, Edge, Arc, Firefox.
Returns a dict of cookies suitable for passing to requests/httpx.
"""

import logging
from typing import Dict, Optional

from app.config import COOKIE_BROWSER

logger = logging.getLogger(__name__)

# Taobao domains that carry session cookies
TAOBAO_DOMAINS = [
    ".taobao.com",
    ".tmall.com",
    ".alibaba.com",
    "login.taobao.com",
    "h5api.m.taobao.com",
]


def get_taobao_cookies(browser: Optional[str] = None) -> Dict[str, str]:
    """
    Extract cookies for Taobao from the specified browser.

    Args:
        browser: 'chrome', 'edge', 'arc', 'firefox'. Defaults to COOKIE_BROWSER env.

    Returns:
        Dict of cookie name -> value.

    Raises:
        RuntimeError: If cookie extraction fails.
    """
    browser = (browser or COOKIE_BROWSER).lower().strip()

    try:
        if browser == "chrome":
            import browser_cookie3
            cj = browser_cookie3.chrome(domain_name=".taobao.com")
        elif browser == "edge":
            import browser_cookie3
            cj = browser_cookie3.edge(domain_name=".taobao.com")
        elif browser == "arc":
            import browser_cookie3
            cj = browser_cookie3.arc(domain_name=".taobao.com")
        elif browser == "firefox":
            import browser_cookie3
            cj = browser_cookie3.firefox(domain_name=".taobao.com")
        else:
            raise ValueError(f"Unsupported browser: {browser}")
    except Exception as e:
        raise RuntimeError(
            f"Failed to extract cookies from {browser}. "
            f"Make sure {browser} is installed and you're logged into Taobao. Error: {e}"
        ) from e

    cookies = {}
    for cookie in cj:
        if any(d in cookie.domain for d in TAOBAO_DOMAINS):
            cookies[cookie.name] = cookie.value

    if not cookies:
        raise RuntimeError(
            f"No Taobao cookies found in {browser}. "
            "Please log into Taobao in your browser first."
        )

    logger.info("Extracted %d Taobao cookies from %s", len(cookies), browser)
    return cookies


def get_session_headers(cookies: Dict[str, str]) -> Dict[str, str]:
    """Build request headers that mimic a real browser session."""
    cookie_str = "; ".join(f"{k}={v}" for k, v in cookies.items())
    return {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Referer": "https://www.taobao.com/",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Cookie": cookie_str,
    }
