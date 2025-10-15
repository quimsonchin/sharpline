from __future__ import annotations

import json
import re
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, Optional
from urllib.parse import urlparse, urlunparse

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager


CACHE_DIR = Path(__file__).resolve().parent / "_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def _chromedriver_path() -> str:
    """Install ChromeDriver once per process and reuse the path."""
    return ChromeDriverManager().install()


def create_driver(headless: bool = True) -> webdriver.Chrome:
    """
    Construct a Chrome WebDriver with the shared configuration used across scrapers.
    ChromeDriver installation is cached so repeated calls skip the download step.
    """
    options = Options()

    if headless:
        options.add_argument("--headless=new")

    # Common hardening/performance tweaks
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-infobars")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--window-size=1024,768")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument("--log-level=3")
    options.page_load_strategy = "eager"

    service = Service(_chromedriver_path())
    driver = webdriver.Chrome(service=service, options=options)

    # Reduce automation fingerprints
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {
            "source": """
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined,
                });
            """
        },
    )

    driver.set_page_load_timeout(30)
    driver.implicitly_wait(3)
    return driver


def _cache_file(name: str) -> Path:
    return CACHE_DIR / f"{name}.json"


def load_cache(name: str, max_age_hours: Optional[float] = None) -> Optional[Any]:
    """
    Load JSON payload from cache. Returns None if missing, stale or invalid.

    Args:
        name: Cache identifier (filename sans suffix).
        max_age_hours: Optional freshness limit. None keeps cache indefinitely.
    """
    path = _cache_file(name)
    if not path.exists():
        return None

    if max_age_hours is not None:
        age_hours = (time.time() - path.stat().st_mtime) / 3600.0
        if age_hours > max_age_hours:
            return None

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def save_cache(name: str, payload: Any) -> None:
    """Persist JSON-serialisable payload to the cache directory."""
    path = _cache_file(name)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
    tmp.replace(path)


def load_cookies(cache_key: str, max_age_hours: Optional[float] = None) -> Optional[list]:
    """Thin wrapper around load_cache tailored for cookie jars."""
    return load_cache(f"cookies_{cache_key}", max_age_hours=max_age_hours)


def save_cookies(cache_key: str, cookies: Iterable[Dict[str, Any]]) -> None:
    cookies_list = list(cookies)
    if not cookies_list:
        return
    save_cache(f"cookies_{cache_key}", cookies_list)


def _base_domain(url: str) -> str:
    parsed = urlparse(url)
    return urlunparse((parsed.scheme, parsed.netloc, "", "", "", ""))


def prime_cookies(driver: webdriver.Chrome, base_url: str, cache_key: str) -> None:
    """
    Preload cached cookies for the MoJ domain to avoid re-accepting consent popups.
    This function navigates to a lightweight resource first so Selenium is allowed
    to set cookies before loading the actual page.
    """
    cached = load_cookies(cache_key, max_age_hours=24 * 7)  # keep cookies up to a week
    if not cached:
        return

    domain_url = _base_domain(base_url)
    robots_url = f"{domain_url}/robots.txt"

    try:
        driver.get(robots_url)
    except Exception:
        # Fallback to base URL if robots is not accessible
        driver.get(domain_url)

    try:
        driver.delete_all_cookies()
    except Exception:
        pass

    for cookie in cached:
        try:
            driver.add_cookie(cookie)
        except Exception:
            # Ignore cookies that no longer match the domain
            continue


def persist_cookies(driver: webdriver.Chrome, cache_key: str) -> None:
    """Store the latest cookies for reuse in later sessions."""
    try:
        cookies = driver.get_cookies()
    except Exception:
        return
    save_cookies(cache_key, cookies)


_MATCH_COUNT_RE = re.compile(r"\((\d+)\)\s*$")


def parse_match_count(text: str) -> Optional[int]:
    """
    Extract the trailing integer in parentheses from link text such as "Matches (12)".
    Returns None when no count is present.
    """
    if not text:
        return None
    match = _MATCH_COUNT_RE.search(text.strip())
    if not match:
        return None
    try:
        return int(match.group(1))
    except ValueError:
        return None


def ensure_absolute_url(base_domain: str, href: str) -> str:
    """
    Combine a base domain (e.g., https://miseojeu.lotoquebec.com) with a relative href.
    Leaves absolute URLs untouched.
    """
    if not href:
        return ""
    href = href.strip()
    if href.lower().startswith("http"):
        return href
    return f"{base_domain.rstrip('/')}/{href.lstrip('/')}"
