"""
Search Providers for Backlink Opportunity Finder
Uses FREE search methods with automatic fallbacks.
"""

import re
import time
import random
import logging
from typing import List, Dict, Any, Tuple
from urllib.parse import quote_plus, unquote

import requests
from bs4 import BeautifulSoup

from utils import is_blocked_domain

logger = logging.getLogger(__name__)

# Configuration
REQUEST_TIMEOUT = 15
MIN_DELAY = 2
MAX_DELAY = 5

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
]

# SearXNG instances - updated list
SEARXNG_INSTANCES = [
    "https://search.brave.com",  # Brave Search (primary)
    "https://lite.duckduckgo.com",
]

BLOCK_KEYWORDS = ["captcha", "unusual traffic", "verify"]


def get_random_headers() -> Dict[str, str]:
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    }


def is_response_blocked(html: str, status_code: int) -> bool:
    if status_code >= 400:
        return True
    html_lower = html.lower()
    return any(kw in html_lower for kw in BLOCK_KEYWORDS)


def filter_results(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Filter out blocked domains."""
    return [r for r in results if r.get("url") and not is_blocked_domain(r["url"])]


def search_brave(query: str, max_results: int = 30) -> Tuple[List[Dict[str, Any]], bool, str]:
    """Search using Brave Search (free, no API key needed)."""
    results = []
    seen_urls = set()
    
    try:
        response = requests.get(
            f"https://search.brave.com/search?q={quote_plus(query)}",
            headers=get_random_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        
        if is_response_blocked(response.text, response.status_code):
            return [], True, "Blocked"
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Brave uses specific CSS classes
        for item in soup.select("div.snippet"):
            link = item.select_one("a.heading-url, a[href]")
            if not link:
                continue
                
            url = link.get("href", "")
            if not url.startswith("http") or url in seen_urls:
                continue
            
            seen_urls.add(url)
            title = item.select_one("span.title, div.title")
            
            results.append({
                "url": url,
                "title": title.get_text(strip=True) if title else "",
                "snippet": "",
                "engine": "Brave",
            })
        
        results = filter_results(results)[:max_results]
        logger.info(f"[Brave] Found {len(results)} results")
        return results, False, ""
        
    except Exception as e:
        logger.error(f"[Brave] Error: {e}")
        return [], True, str(e)


def search_duckduckgo_lite(query: str, max_results: int = 30) -> Tuple[List[Dict[str, Any]], bool, str]:
    """Search DuckDuckGo Lite (lighter HTML version)."""
    results = []
    seen_urls = set()
    
    try:
        # DDG Lite requires POST
        response = requests.post(
            "https://lite.duckduckgo.com/lite/",
            data={"q": query},
            headers=get_random_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        
        if is_response_blocked(response.text, response.status_code):
            return [], True, "Blocked"
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # DDG Lite format: table rows with links
        for row in soup.select("table tr"):
            link = row.select_one("a.result-link")
            if not link:
                continue
            
            url = link.get("href", "")
            if not url.startswith("http") or url in seen_urls:
                continue
            
            seen_urls.add(url)
            results.append({
                "url": url,
                "title": link.get_text(strip=True),
                "snippet": "",
                "engine": "DuckDuckGo",
            })
        
        results = filter_results(results)[:max_results]
        logger.info(f"[DDG Lite] Found {len(results)} results")
        return results, False, ""
        
    except Exception as e:
        logger.error(f"[DDG Lite] Error: {e}")
        return [], True, str(e)


def search_duckduckgo(query: str, max_results: int = 30) -> Tuple[List[Dict[str, Any]], bool, str]:
    """Search DuckDuckGo HTML version."""
    results = []
    seen_urls = set()
    
    try:
        response = requests.get(
            f"https://html.duckduckgo.com/html/?q={quote_plus(query)}",
            headers=get_random_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        
        if is_response_blocked(response.text, response.status_code):
            # Try lite version
            return search_duckduckgo_lite(query, max_results)
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Find all links with uddg parameter
        for link in soup.find_all("a", href=True):
            href = link.get("href", "")
            
            if "uddg=" not in href:
                continue
                
            match = re.search(r'uddg=([^&]+)', href)
            if not match:
                continue
                
            url = unquote(match.group(1))
            if not url.startswith("http") or url in seen_urls:
                continue
            
            seen_urls.add(url)
            title = link.get_text(strip=True)
            
            # Skip navigation links
            if len(title) < 5 or title.lower() in ["next", "previous", "more"]:
                continue
            
            results.append({
                "url": url,
                "title": title,
                "snippet": "",
                "engine": "DuckDuckGo",
            })
        
        results = filter_results(results)[:max_results]
        logger.info(f"[DuckDuckGo] Found {len(results)} results")
        return results, False, ""
        
    except Exception as e:
        logger.error(f"[DuckDuckGo] Error: {e}")
        return [], True, str(e)


def search_bing(query: str, max_results: int = 30) -> Tuple[List[Dict[str, Any]], bool, str]:
    """Search Bing HTML version."""
    import base64
    results = []
    seen_urls = set()
    
    try:
        response = requests.get(
            f"https://www.bing.com/search?q={quote_plus(query)}&count=50",
            headers=get_random_headers(),
            timeout=REQUEST_TIMEOUT,
        )
        
        if is_response_blocked(response.text, response.status_code):
            return [], True, "Blocked"
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Try multiple selectors for Bing's changing layout
        selectors = ["li.b_algo h2 a", "div.b_algo h2 a", "h2 a[href*='http']"]
        
        for selector in selectors:
            links = soup.select(selector)
            if links:
                break
        else:
            links = []
        
        for link in links:
            url = link.get("href", "")
            
            # Handle Bing redirect URLs
            if "/ck/a" in url or url.startswith("/ck/"):
                match = re.search(r'[?&]u=a1([^&]+)', url)
                if match:
                    try:
                        encoded = match.group(1)
                        padding = 4 - len(encoded) % 4
                        if padding != 4:
                            encoded += '=' * padding
                        url = base64.urlsafe_b64decode(encoded).decode('utf-8')
                    except:
                        continue
            
            if not url.startswith("http") or url in seen_urls:
                continue
            if "bing.com" in url or "microsoft.com" in url:
                continue
            
            seen_urls.add(url)
            results.append({
                "url": url,
                "title": link.get_text(strip=True),
                "snippet": "",
                "engine": "Bing",
            })
        
        results = filter_results(results)[:max_results]
        logger.info(f"[Bing] Found {len(results)} results")
        return results, False, ""
        
    except Exception as e:
        logger.error(f"[Bing] Error: {e}")
        return [], True, str(e)


def apply_delay():
    time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))


class SearchEngine:
    """Search engine manager with fallback support."""
    
    def __init__(self):
        self.blocked_engines = set()
        self.total_results = 0
    
    def reset_blocked_engines(self):
        self.blocked_engines.clear()
        self.total_results = 0
    
    def search(self, query: str, engine: str, max_results: int = 30, apply_delay_before: bool = True) -> Tuple[List[Dict[str, Any]], bool, str]:
        engine_lower = engine.lower()
        
        if engine_lower in self.blocked_engines:
            return [], True, f"{engine} is blocked"
        
        if apply_delay_before:
            apply_delay()
        
        # Primary search
        if engine_lower == "duckduckgo":
            results, blocked, error = search_duckduckgo(query, max_results)
        elif engine_lower == "bing":
            results, blocked, error = search_bing(query, max_results)
        else:
            return [], True, f"Unknown engine: {engine}"
        
        # Fallback to Brave if primary fails
        if blocked or len(results) == 0:
            logger.info(f"[{engine}] Falling back to Brave...")
            results, blocked, error = search_brave(query, max_results)
            if results:
                for r in results:
                    r["engine"] = engine
        
        if blocked:
            self.blocked_engines.add(engine_lower)
        else:
            self.total_results += len(results)
        
        return results, blocked, error


# Global instance
search_engine = SearchEngine()
