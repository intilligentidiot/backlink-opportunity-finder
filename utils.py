"""
Utility Functions for Backlink Opportunity Finder
Optimized URL handling and domain filtering.
"""

import re
import logging
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode, unquote
from typing import List, Dict, Any, Optional
from collections import defaultdict

logger = logging.getLogger(__name__)


def decode_bing_url(url: str) -> Optional[str]:
    """
    Decode Bing redirect URLs to extract the actual destination URL.
    Bing uses URLs like: https://www.bing.com/ck/a?...&u=a1<base64>&...
    Or: https://www.bing.com/aclick?...&ru=<encoded_url>&...
    """
    if not url:
        return None
    
    url_lower = url.lower()
    
    # Check if it's a Bing redirect URL
    if not any(x in url_lower for x in ['bing.com/ck/', 'bing.com/aclick', 'r.bing.com']):
        return url  # Not a Bing redirect, return as-is
    
    try:
        parsed = urlparse(url)
        params = parse_qs(parsed.query)
        
        # Try 'ru' parameter first (URL encoded)
        if 'ru' in params:
            decoded = unquote(params['ru'][0])
            if decoded.startswith('http'):
                return decoded
        
        # Try 'u' parameter (base64-like encoding: a1<base64>)
        if 'u' in params:
            u_value = params['u'][0]
            if u_value.startswith('a1'):
                import base64
                try:
                    encoded = u_value[2:]  # Remove 'a1' prefix
                    # Add padding if needed
                    padding = 4 - len(encoded) % 4
                    if padding != 4:
                        encoded += '=' * padding
                    decoded = base64.urlsafe_b64decode(encoded).decode('utf-8')
                    if decoded.startswith('http'):
                        return decoded
                except Exception:
                    pass
        
        # Could not decode, return None to skip this URL
        return None
    except Exception as e:
        logger.debug(f"Error decoding Bing URL: {e}")
        return None


def ensure_scheme(url: str) -> str:
    """Ensure URL has a scheme (https:// by default)."""
    if not url:
        return ""
    url = url.strip()
    if not url.startswith(('http://', 'https://')):
        if '.' in url and not url.startswith('/'):
            return 'https://' + url
    return url

# Blocked domains (Chinese, Russian, search engines, social media main pages)
BLOCKED_DOMAINS = {
    # Chinese sites (inaccessible outside China)
    "baidu.com", "zhidao.baidu.com", "tieba.baidu.com", "weibo.com",
    "qq.com", "163.com", "sina.com.cn", "sohu.com", "taobao.com",
    "tmall.com", "jd.com", "alibaba.com", "1688.com", "douban.com",
    "zhihu.com", "bilibili.com", "youku.com", "iqiyi.com", "csdn.net",
    "cnblogs.com", "jianshu.com", "toutiao.com", "douyin.com",
    # Russian sites
    "yandex.ru", "mail.ru", "rambler.ru",
    # Search engines
    "google.com", "google.co.in", "google.co.uk", "google.com.au",
    "bing.com", "yahoo.com", "duckduckgo.com", "ask.com", "aol.com",
    # File sharing
    "mega.nz", "mediafire.com", "rapidshare.com", "4shared.com",
    # Archive
    "archive.org", "web.archive.org",
}

BLOCKED_TLDS = {".cn", ".ru", ".su", ".by", ".kz", ".ir"}


def is_blocked_domain(url: str) -> bool:
    """Check if URL should be filtered out."""
    try:
        domain = urlparse(url).netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        
        # Check exact match or subdomain match
        if domain in BLOCKED_DOMAINS:
            return True
        for blocked in BLOCKED_DOMAINS:
            if domain.endswith("." + blocked):
                return True
        
        # Check TLD
        for tld in BLOCKED_TLDS:
            if domain.endswith(tld):
                return True
        
        return False
    except:
        return False


def normalize_url(url: str) -> str:
    """Normalize URL for consistent comparison."""
    if not url:
        return ""
    try:
        parsed = urlparse(url.strip())
        scheme = parsed.scheme.lower() or "https"
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        path = parsed.path.rstrip("/") if parsed.path != "/" else "/"
        
        # Remove tracking params
        if parsed.query:
            params = parse_qs(parsed.query, keep_blank_values=True)
            tracking = {'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'fbclid', 'gclid'}
            filtered = {k: v for k, v in params.items() if k.lower() not in tracking}
            query = urlencode(sorted(filtered.items()), doseq=True)
        else:
            query = ""
        
        return urlunparse((scheme, netloc, path, "", query, ""))
    except:
        return url.strip()


def extract_domain(url: str) -> str:
    """Extract domain from URL."""
    try:
        domain = urlparse(url).netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        if ":" in domain:
            domain = domain.split(":")[0]
        return domain
    except:
        return ""


def is_valid_url(url: str) -> bool:
    """Check if URL is valid."""
    if not url:
        return False
    try:
        parsed = urlparse(url)
        return all([
            parsed.scheme in ("http", "https"),
            parsed.netloc,
            len(parsed.netloc) > 3,
            "." in parsed.netloc,
        ])
    except:
        return False


def deduplicate_urls(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove duplicate URLs."""
    seen = set()
    unique = []
    for r in results:
        normalized = normalize_url(r.get("url", ""))
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique.append(r)
    return unique


def limit_urls_per_domain(results: List[Dict[str, Any]], max_per_domain: int = 3) -> List[Dict[str, Any]]:
    """Limit URLs per domain."""
    counts = defaultdict(int)
    filtered = []
    for r in results:
        domain = extract_domain(r.get("url", ""))
        if domain and counts[domain] < max_per_domain:
            counts[domain] += 1
            filtered.append(r)
    return filtered


def apply_url_limits(results: List[Dict[str, Any]], max_total: int = 200, max_per_domain: int = 3) -> List[Dict[str, Any]]:
    """Apply all URL limits."""
    results = deduplicate_urls(results)
    results = limit_urls_per_domain(results, max_per_domain)
    return results[:max_total]


def parse_urls_from_text(text: str) -> List[str]:
    """Extract valid URLs from text."""
    urls = []
    for line in re.split(r'[\n\r\s]+', text.strip()):
        line = line.strip()
        if not line:
            continue
        if not line.startswith(('http://', 'https://')):
            if '.' in line and not line.startswith('/'):
                line = 'https://' + line
        if is_valid_url(line):
            urls.append(line)
    return urls


def create_result_entry(url: str, title: str = "", snippet: str = "", engine: str = "", category: str = "", country: str = "") -> Dict[str, Any]:
    """Create standardized result entry."""
    return {
        "url": normalize_url(url),
        "title": title.strip() if title else "",
        "snippet": snippet.strip() if snippet else "",
        "engine": engine,
        "category": category,
        "country": country,
        "has_signup": False,
        "has_submission": False,
        "has_write_for_us": False,
        "verified": False,
    }
