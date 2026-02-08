"""
URL Verification & Opportunity Detection for Backlink Opportunity Finder
Accurately detects actionable SEO opportunities from websites.
"""

import logging
import re
from typing import List, Dict, Any, Optional, Callable
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

from utils import extract_domain, normalize_url

logger = logging.getLogger(__name__)

VERIFY_TIMEOUT = 10
MAX_WORKERS = 5
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36"

# Country detection by TLD
TLD_TO_COUNTRY = {
    ".co.in": "India", ".in": "India",
    ".co.uk": "UK", ".org.uk": "UK", ".uk": "UK",
    ".com.au": "Australia", ".au": "Australia",
    ".us": "USA", ".ca": "Canada", ".de": "Germany", 
    ".fr": "France", ".es": "Spain", ".it": "Italy",
    ".nl": "Netherlands", ".br": "Brazil", ".jp": "Japan",
    ".com": "Global", ".org": "Global", ".net": "Global", 
    ".io": "Global", ".co": "Global", ".info": "Global",
}

# =============================================================================
# Opportunity Detection Patterns
# =============================================================================

# Strong signals for each opportunity type (check in links, buttons, forms)
OPPORTUNITY_SIGNALS = {
    "Guest Post / Article Submission": {
        "link_text": [
            "write for us", "guest post", "submit article", "contribute",
            "become a contributor", "guest author", "submit your article",
            "submit a post", "guest blogging", "editorial guidelines",
            "content submission", "article submission", "write for",
        ],
        "url_patterns": [
            r"/write-for-us", r"/guest-post", r"/submit-article",
            r"/contribute", r"/guest-author", r"/submission-guidelines",
            r"/editorial", r"/become-a-contributor",
        ],
    },
    "Business Listing Submission": {
        "link_text": [
            "add listing", "add business", "submit business", "add your business",
            "free listing", "submit listing", "company listing", "add company",
            "list your business", "business directory", "submit your business",
            "claim listing", "add your company",
        ],
        "url_patterns": [
            r"/add-listing", r"/submit-listing", r"/add-business",
            r"/submit-business", r"/claim", r"/add-company",
        ],
    },
    "Classified Ad Posting": {
        "link_text": [
            "post ad", "post free ad", "submit ad", "place ad", 
            "post classified", "free classifieds", "post your ad",
            "sell now", "post for free",
        ],
        "url_patterns": [
            r"/post-ad", r"/submit-ad", r"/classifieds",
            r"/free-ads", r"/place-ad",
        ],
    },
    "Forum Posting": {
        "link_text": [
            "new topic", "create topic", "start thread", "post reply",
            "new thread", "start discussion", "join discussion",
            "reply to topic", "create post",
        ],
        "url_patterns": [
            r"/forum", r"/forums", r"/topic", r"/thread",
            r"/discussion", r"/community", r"/t/", r"/f/",
        ],
    },
    "Profile Creation": {
        "link_text": [
            "sign up", "signup", "register", "create account", 
            "join now", "join free", "create profile", "get started",
            "start free", "register now",
        ],
        "url_patterns": [
            r"/user/", r"/users/", r"/member/", r"/members/",
            r"/profile/", r"/author/", r"/u/", r"/@",
        ],
    },
    "PPT/PDF Upload": {
        "link_text": [
            "upload presentation", "upload pdf", "upload document",
            "share presentation", "upload file", "submit document",
            "upload slides", "share slides",
        ],
        "url_patterns": [
            r"/upload", r"/share", r"/submit-document",
        ],
    },
    "Social/Community Posting": {
        "link_text": [
            "share post", "create post", "submit post", "share story",
            "write update", "post update", "share link",
        ],
        "url_patterns": [
            r"/submit", r"/share", r"/post",
        ],
    },
}


def detect_country_from_url(url: str) -> str:
    """Detect country from domain TLD."""
    try:
        domain = urlparse(url).netloc.lower()
        for tld, country in sorted(TLD_TO_COUNTRY.items(), key=lambda x: -len(x[0])):
            if domain.endswith(tld):
                return country
        return "Global"
    except:
        return "Unknown"


def fetch_page(url: str) -> Dict[str, Any]:
    """Fetch page and return HTML + metadata."""
    result = {
        "html": None,
        "final_url": url,
        "status_code": 0,
        "error": None,
    }
    
    try:
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        
        response = requests.get(
            url, 
            headers=headers, 
            timeout=VERIFY_TIMEOUT,
            allow_redirects=True
        )
        
        result["html"] = response.text
        result["final_url"] = response.url
        result["status_code"] = response.status_code
        
    except requests.exceptions.Timeout:
        result["error"] = "Timeout"
    except requests.exceptions.ConnectionError:
        result["error"] = "Connection failed"
    except Exception as e:
        result["error"] = str(e)[:100]
    
    return result


def detect_opportunity(html: str, url: str) -> Dict[str, Any]:
    """
    Detect opportunity type by analyzing links, buttons, and forms.
    Returns opportunity type and supporting evidence.
    """
    result = {
        "opportunity": "Unknown / Needs Manual Check",
        "notes": "",
        "has_signup": False,
        "has_submission": False,
        "has_write_for_us": False,
    }
    
    if not html:
        return result
    
    try:
        soup = BeautifulSoup(html, "html.parser")
        
        # Collect text from actionable elements
        actionable_texts = []
        
        # Links
        for link in soup.find_all("a", href=True):
            text = link.get_text(strip=True).lower()
            href = link.get("href", "").lower()
            if text:
                actionable_texts.append(text)
            actionable_texts.append(href)
        
        # Buttons
        for btn in soup.find_all(["button", "input"]):
            text = btn.get_text(strip=True).lower()
            value = btn.get("value", "").lower()
            if text:
                actionable_texts.append(text)
            if value:
                actionable_texts.append(value)
        
        # Forms
        for form in soup.find_all("form"):
            action = form.get("action", "").lower()
            actionable_texts.append(action)
        
        # Combine all actionable text
        combined_text = " ".join(actionable_texts)
        url_lower = url.lower()
        
        # Check each opportunity type
        detected_opportunities = []
        evidence = []
        
        for opp_type, signals in OPPORTUNITY_SIGNALS.items():
            # Check link/button text
            for pattern in signals.get("link_text", []):
                if pattern in combined_text:
                    detected_opportunities.append(opp_type)
                    evidence.append(f"Found: '{pattern}'")
                    break
            
            # Check URL patterns
            for pattern in signals.get("url_patterns", []):
                if re.search(pattern, url_lower):
                    if opp_type not in detected_opportunities:
                        detected_opportunities.append(opp_type)
                        evidence.append(f"URL: {pattern}")
                    break
        
        # Set flags
        signup_keywords = ["sign up", "signup", "register", "create account", "join now"]
        submission_keywords = ["submit", "add listing", "post ad", "add business"]
        write_keywords = ["write for us", "guest post", "contribute", "submit article"]
        
        result["has_signup"] = any(kw in combined_text for kw in signup_keywords)
        result["has_submission"] = any(kw in combined_text for kw in submission_keywords)
        result["has_write_for_us"] = any(kw in combined_text for kw in write_keywords)
        
        # Set opportunity (prioritize more specific types)
        if detected_opportunities:
            # Prioritization order
            priority = [
                "Guest Post / Article Submission",
                "Business Listing Submission", 
                "Classified Ad Posting",
                "PPT/PDF Upload",
                "Forum Posting",
                "Profile Creation",
                "Social/Community Posting",
            ]
            
            for p in priority:
                if p in detected_opportunities:
                    result["opportunity"] = p
                    break
            
            result["notes"] = "; ".join(evidence[:3])  # Max 3 evidence items
        elif result["has_write_for_us"]:
            result["opportunity"] = "Guest Post / Article Submission"
            result["notes"] = "Found write-for-us keywords"
        elif result["has_submission"]:
            result["opportunity"] = "Submission Site"
            result["notes"] = "Found submission keywords"
        elif result["has_signup"]:
            # Check URL for profile indicators
            if any(p in url_lower for p in ["/user", "/member", "/profile", "/author", "/@"]):
                result["opportunity"] = "Profile Creation"
                result["notes"] = "Signup + profile URL pattern"
        
    except Exception as e:
        logger.debug(f"Error detecting opportunity: {e}")
        result["notes"] = f"Parse error: {str(e)[:50]}"
    
    return result


def extract_title(html: str) -> str:
    """Extract page title from HTML."""
    if not html:
        return ""
    try:
        soup = BeautifulSoup(html, "html.parser")
        if soup.title and soup.title.string:
            return soup.title.string.strip()[:100]
    except:
        pass
    return ""


def verify_url(url: str) -> Dict[str, Any]:
    """Verify a URL and detect opportunity type."""
    result = {
        "url": url,
        "final_url": url,
        "domain": extract_domain(url),
        "title": "",
        "opportunity": "Unknown / Needs Manual Check",
        "has_signup": False,
        "has_submission": False,
        "has_write_for_us": False,
        "country": detect_country_from_url(url),
        "http_status": 0,
        "notes": "",
        "verified": False,
        "error": None,
    }
    
    try:
        # Fetch page
        page_data = fetch_page(url)
        
        result["final_url"] = page_data["final_url"]
        result["http_status"] = page_data["status_code"]
        result["error"] = page_data["error"]
        
        if page_data["html"]:
            result["title"] = extract_title(page_data["html"])
            
            # Detect opportunity
            opp_result = detect_opportunity(page_data["html"], page_data["final_url"])
            result["opportunity"] = opp_result["opportunity"]
            result["has_signup"] = opp_result["has_signup"]
            result["has_submission"] = opp_result["has_submission"]
            result["has_write_for_us"] = opp_result["has_write_for_us"]
            result["notes"] = opp_result["notes"]
            result["verified"] = True
        else:
            result["notes"] = page_data.get("error", "Could not fetch page")
            
    except Exception as e:
        result["error"] = str(e)[:100]
        result["notes"] = f"Error: {str(e)[:50]}"
    
    return result


def verify_urls_batch(
    urls: List[str], 
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
    max_workers: int = MAX_WORKERS
) -> List[Dict[str, Any]]:
    """Verify multiple URLs in parallel."""
    results = []
    total = len(urls)
    
    if total == 0:
        return results
    
    logger.info(f"Verifying {total} URLs with {max_workers} workers...")
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {executor.submit(verify_url, url): url for url in urls}
        completed = 0
        
        for future in as_completed(future_to_url):
            url = future_to_url[future]
            completed += 1
            
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                results.append({
                    "url": url,
                    "final_url": url,
                    "domain": extract_domain(url),
                    "title": "",
                    "opportunity": "Error",
                    "has_signup": False,
                    "has_submission": False,
                    "has_write_for_us": False,
                    "country": detect_country_from_url(url),
                    "http_status": 0,
                    "notes": str(e)[:50],
                    "verified": False,
                    "error": str(e),
                })
            
            if progress_callback:
                progress_callback(completed, total, url)
    
    # Sort by original URL order
    url_order = {url: i for i, url in enumerate(urls)}
    results.sort(key=lambda x: url_order.get(x["url"], 999999))
    
    return results


def merge_verification_results(
    results: List[Dict[str, Any]], 
    verifications: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Merge verification results with original search results."""
    verification_lookup = {v["url"]: v for v in verifications}
    
    for result in results:
        url = result.get("url", "")
        if url in verification_lookup:
            v = verification_lookup[url]
            result.update({
                "final_url": v.get("final_url", url),
                "domain": v.get("domain", ""),
                "title": v.get("title", result.get("title", "")),
                "opportunity": v.get("opportunity", "Unknown"),
                "has_signup": v.get("has_signup", False),
                "has_submission": v.get("has_submission", False),
                "has_write_for_us": v.get("has_write_for_us", False),
                "country": v.get("country", result.get("country", "")),
                "http_status": v.get("http_status", 0),
                "notes": v.get("notes", ""),
                "verified": v.get("verified", False),
            })
    
    return results
