"""
Search Providers for Backlink Opportunity Finder
Robust search with proper delays, backoff, and URL decoding.
"""

import re
import time
import random
import logging
from typing import List, Dict, Any, Tuple, Optional
from urllib.parse import quote_plus, unquote

import requests
from bs4 import BeautifulSoup

from utils import decode_bing_url, is_blocked_domain, normalize_url

logger = logging.getLogger(__name__)

# Configuration
REQUEST_TIMEOUT = 15
MIN_DELAY = 4
MAX_DELAY = 10

# User agents (rotate)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
]

BLOCK_INDICATORS = [
    "captcha", "unusual traffic", "blocked", "too many requests", 
    "rate limit", "access denied", "verify you are human", "robot",
    "automated", "suspicious activity"
]


def get_random_delay() -> float:
    """Get random delay between requests."""
    return random.uniform(MIN_DELAY, MAX_DELAY)


def apply_delay():
    """Apply random delay between requests."""
    delay = get_random_delay()
    logger.debug(f"Waiting {delay:.1f}s...")
    time.sleep(delay)


def create_session(engine: str) -> requests.Session:
    """Create session with realistic headers."""
    session = requests.Session()
    
    referer_map = {
        "duckduckgo": "https://duckduckgo.com/",
        "bing": "https://www.bing.com/",
        "brave": "https://search.brave.com/",
    }
    
    session.headers.update({
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate",
        "Referer": referer_map.get(engine.lower(), "https://www.google.com/"),
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    })
    
    return session


def is_blocked_response(html: str, status_code: int) -> Tuple[bool, str]:
    """Check if response indicates blocking/captcha."""
    if status_code in (403, 429, 503):
        return True, f"HTTP {status_code}"
    if status_code >= 400:
        return True, f"HTTP {status_code}"
    
    html_lower = html.lower()
    for indicator in BLOCK_INDICATORS:
        if indicator in html_lower:
            return True, f"Blocked: {indicator}"
    
    return False, ""


def extract_clean_url(href: str, engine: str) -> Optional[str]:
    """Extract and clean URL from search result link."""
    if not href:
        return None
    
    # Handle Bing redirect URLs
    if engine.lower() == "bing":
        decoded = decode_bing_url(href)
        if not decoded:
            return None
        href = decoded
    
    # Handle DuckDuckGo redirect URLs
    if "uddg=" in href:
        match = re.search(r'uddg=([^&]+)', href)
        if match:
            href = unquote(match.group(1))
    
    # Must start with http
    if not href.startswith("http"):
        return None
    
    # Skip search engine pages
    skip_domains = ["bing.com", "duckduckgo.com", "google.com", "microsoft.com", "brave.com"]
    for domain in skip_domains:
        if domain in href.lower():
            return None
    
    # Skip blocked domains
    if is_blocked_domain(href):
        return None
    
    return normalize_url(href)


# =============================================================================
# DuckDuckGo Search
# =============================================================================

def search_duckduckgo(query: str, max_results: int = 40) -> Tuple[List[Dict[str, Any]], bool, str]:
    """Search DuckDuckGo HTML version."""
    results = []
    
    try:
        session = create_session("duckduckgo")
        encoded_query = quote_plus(query)
        url = f"https://html.duckduckgo.com/html/?q={encoded_query}"
        
        logger.info(f"[DDG] Searching: {query[:50]}...")
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        
        blocked, reason = is_blocked_response(response.text, response.status_code)
        if blocked:
            logger.warning(f"[DDG] Blocked: {reason}")
            return [], True, reason
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Try multiple selectors
        links = soup.find_all("a", class_="result__a")
        if not links:
            links = soup.select("a[href*='uddg=']")
        if not links:
            links = soup.select(".result__title a")
        
        for link in links[:max_results * 2]:  # Get more, filter later
            href = link.get("href", "")
            clean_url = extract_clean_url(href, "duckduckgo")
            
            if clean_url:
                title = link.get_text(strip=True)
                results.append({
                    "url": clean_url,
                    "title": title,
                    "snippet": "",
                    "engine": "DuckDuckGo",
                })
            
            if len(results) >= max_results:
                break
        
        logger.info(f"[DDG] Found {len(results)} results")
        return results, False, ""
        
    except requests.exceptions.Timeout:
        logger.warning("[DDG] Timeout")
        return [], True, "Timeout"
    except Exception as e:
        logger.error(f"[DDG] Error: {e}")
        return [], True, str(e)


# =============================================================================
# Bing Search
# =============================================================================

def search_bing(query: str, max_results: int = 40) -> Tuple[List[Dict[str, Any]], bool, str]:
    """Search Bing HTML version."""
    results = []
    
    try:
        session = create_session("bing")
        encoded_query = quote_plus(query)
        url = f"https://www.bing.com/search?q={encoded_query}&count=50"
        
        logger.info(f"[Bing] Searching: {query[:50]}...")
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        
        blocked, reason = is_blocked_response(response.text, response.status_code)
        if blocked:
            logger.warning(f"[Bing] Blocked: {reason}")
            return [], True, reason
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Primary selector: result items
        result_items = soup.select("li.b_algo")
        
        for item in result_items[:max_results * 2]:
            try:
                # Get link from h2 > a
                link_elem = item.select_one("h2 a")
                if not link_elem:
                    continue
                
                href = link_elem.get("href", "")
                clean_url = extract_clean_url(href, "bing")
                
                if not clean_url:
                    continue
                
                title = link_elem.get_text(strip=True)
                
                # Get snippet
                snippet = ""
                snippet_elem = item.select_one("p") or item.select_one(".b_caption p")
                if snippet_elem:
                    snippet = snippet_elem.get_text(strip=True)
                
                results.append({
                    "url": clean_url,
                    "title": title,
                    "snippet": snippet,
                    "engine": "Bing",
                })
                
                if len(results) >= max_results:
                    break
                    
            except Exception:
                continue
        
        logger.info(f"[Bing] Found {len(results)} results")
        return results, False, ""
        
    except requests.exceptions.Timeout:
        logger.warning("[Bing] Timeout")
        return [], True, "Timeout"
    except Exception as e:
        logger.error(f"[Bing] Error: {e}")
        return [], True, str(e)


# =============================================================================
# Brave Search (Fallback)
# =============================================================================

def search_brave(query: str, max_results: int = 40) -> Tuple[List[Dict[str, Any]], bool, str]:
    """Search Brave HTML version (fallback engine)."""
    results = []
    
    try:
        session = create_session("brave")
        encoded_query = quote_plus(query)
        url = f"https://search.brave.com/search?q={encoded_query}"
        
        logger.info(f"[Brave] Searching: {query[:50]}...")
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        
        blocked, reason = is_blocked_response(response.text, response.status_code)
        if blocked:
            logger.warning(f"[Brave] Blocked: {reason}")
            return [], True, reason
        
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Brave result selectors
        result_items = soup.select("div.snippet")
        if not result_items:
            result_items = soup.select("div[data-type='web']")
        
        for item in result_items[:max_results * 2]:
            try:
                link_elem = item.select_one("a.result-header") or item.select_one("a[href^='http']")
                if not link_elem:
                    continue
                
                href = link_elem.get("href", "")
                clean_url = extract_clean_url(href, "brave")
                
                if not clean_url:
                    continue
                
                title_elem = item.select_one(".title") or link_elem
                title = title_elem.get_text(strip=True) if title_elem else ""
                
                snippet = ""
                snippet_elem = item.select_one(".snippet-description") or item.select_one("p")
                if snippet_elem:
                    snippet = snippet_elem.get_text(strip=True)
                
                results.append({
                    "url": clean_url,
                    "title": title,
                    "snippet": snippet,
                    "engine": "Brave",
                })
                
                if len(results) >= max_results:
                    break
                    
            except Exception:
                continue
        
        logger.info(f"[Brave] Found {len(results)} results")
        return results, False, ""
        
    except requests.exceptions.Timeout:
        logger.warning("[Brave] Timeout")
        return [], True, "Timeout"
    except Exception as e:
        logger.error(f"[Brave] Error: {e}")
        return [], True, str(e)


# =============================================================================
# Search Engine Manager
# =============================================================================

class SearchEngine:
    """Search engine manager with automatic fallback and backoff."""
    
    def __init__(self):
        self.blocked_engines = set()
        self.blocked_queries = {}  # {(engine, query): timestamp}
        self.total_results = 0
        self.request_count = 0
    
    def is_engine_blocked(self, engine: str) -> bool:
        return engine.lower() in self.blocked_engines
    
    def mark_engine_blocked(self, engine: str):
        self.blocked_engines.add(engine.lower())
        logger.warning(f"Engine {engine} marked as blocked for this session")
    
    def reset_blocked_engines(self):
        self.blocked_engines.clear()
        self.blocked_queries.clear()
        self.total_results = 0
        self.request_count = 0
    
    def is_query_blocked(self, query: str, engine: str) -> bool:
        """Check if this specific query failed recently."""
        key = (engine.lower(), query)
        return key in self.blocked_queries
    
    def mark_query_blocked(self, query: str, engine: str):
        """Mark a query as blocked for an engine."""
        key = (engine.lower(), query)
        self.blocked_queries[key] = time.time()
    
    def search(self, query: str, engine: str, max_results: int = 40) -> Tuple[List[Dict[str, Any]], bool, str]:
        """Execute search with proper delays and fallback."""
        engine_lower = engine.lower()
        
        # Check if blocked
        if self.is_engine_blocked(engine):
            return [], True, "Engine blocked"
        
        if self.is_query_blocked(query, engine):
            return [], True, "Query blocked"
        
        # Apply delay between requests
        if self.request_count > 0:
            apply_delay()
        
        self.request_count += 1
        
        # Execute search
        if engine_lower == "duckduckgo":
            results, blocked, error = search_duckduckgo(query, max_results)
        elif engine_lower == "bing":
            results, blocked, error = search_bing(query, max_results)
        elif engine_lower == "brave":
            results, blocked, error = search_brave(query, max_results)
        else:
            return [], True, f"Unknown engine: {engine}"
        
        # Handle blocking
        if blocked:
            self.mark_query_blocked(query, engine)
            # If blocked multiple times, mark engine as blocked
            blocked_count = sum(1 for k in self.blocked_queries if k[0] == engine_lower)
            if blocked_count >= 3:
                self.mark_engine_blocked(engine)
            return [], True, error
        
        self.total_results += len(results)
        return results, False, ""
    
    def search_with_fallback(self, query: str, engines: List[str], max_results: int = 40) -> Tuple[List[Dict[str, Any]], str]:
        """Search with automatic fallback to other engines."""
        all_results = []
        used_engine = ""
        
        # Add Brave as fallback if not in list
        fallback_engines = list(engines)
        if "brave" not in [e.lower() for e in fallback_engines]:
            fallback_engines.append("brave")
        
        for engine in fallback_engines:
            if self.is_engine_blocked(engine):
                continue
            
            results, blocked, error = self.search(query, engine, max_results)
            
            if results:
                all_results.extend(results)
                used_engine = engine
                if len(all_results) >= max_results:
                    break
            
            if blocked and engine != fallback_engines[-1]:
                logger.info(f"[{engine}] blocked, trying fallback...")
        
        return all_results[:max_results], used_engine
