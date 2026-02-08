"""
URL Verification Module for Backlink Opportunity Finder
Optimized website type detection and verification.
"""

import logging
from typing import List, Dict, Any, Optional, Callable
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

TIMEOUT = 12
MAX_WORKERS = 10
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"

# Keywords for feature detection
SIGNUP_KEYWORDS = ["sign up", "signup", "register", "create account", "join now", "get started"]
SUBMISSION_KEYWORDS = ["submit", "add listing", "post ad", "add your business", "free listing", "add url"]
WRITE_FOR_US_KEYWORDS = ["write for us", "guest post", "contributor", "submit article", "guest author"]

# Known platforms by domain (expanded list)
KNOWN_PLATFORMS = {
    # Guest Blog / Publishing
    "medium.com": "Guest Blog", "ghost.org": "Guest Blog", "wordpress.com": "Guest Blog",
    "blogger.com": "Guest Blog", "substack.com": "Guest Blog", "hashnode.dev": "Guest Blog",
    "dev.to": "Guest Blog", "hackernoon.com": "Guest Blog", "hubpages.com": "Guest Blog",
    "vocal.media": "Guest Blog", "write.as": "Guest Blog", "telegraph.ph": "Guest Blog",
    "notion.so": "Guest Blog", "triberr.com": "Guest Blog", "dzone.com": "Guest Blog",
    "edublogs.org": "Guest Blog", "bloglovin.com": "Guest Blog", "livejournal.com": "Social",
    "over-blog.com": "Guest Blog", "penzu.com": "Guest Blog", "tumblr.com": "Guest Blog",
    
    # Website Builders
    "wix.com": "Website Builder", "weebly.com": "Website Builder", "squarespace.com": "Website Builder",
    "jimdo.com": "Website Builder", "site123.com": "Website Builder", "webflow.com": "Website Builder",
    "carrd.co": "Website Builder", "strikingly.com": "Website Builder", "simdif.com": "Website Builder",
    "tilda.cc": "Website Builder", "webnode.com": "Website Builder", "sites.google.com": "Website Builder",
    "neocities.org": "Website Builder", "glitch.com": "Website Builder", "vercel.com": "Website Builder",
    "netlify.com": "Website Builder", "github.io": "Website Builder", "replit.com": "Website Builder",
    
    # Note/Doc Sharing
    "evernote.com": "Note Sharing", "notion.com": "Note Sharing", "stck.me": "Note Sharing",
    "pastebin.com": "Paste Site", "justpaste.it": "Paste Site", "rentry.co": "Paste Site",
    
    # PPT/PDF
    "slideshare.net": "PPT/PDF", "scribd.com": "PPT/PDF", "issuu.com": "PPT/PDF",
    "prezi.com": "PPT/PDF", "speakerdeck.com": "PPT/PDF", "canva.com": "Design Tool",
    
    # Video
    "youtube.com": "Video", "vimeo.com": "Video", "dailymotion.com": "Video",
    "twitch.tv": "Video", "loom.com": "Video",
    
    # Forums
    "reddit.com": "Forum", "quora.com": "Forum", "stackoverflow.com": "Forum",
    "stackexchange.com": "Forum", "discourse.org": "Forum",
    
    # Social
    "linkedin.com": "Social", "facebook.com": "Social", "twitter.com": "Social",
    "x.com": "Social", "instagram.com": "Social", "pinterest.com": "Social",
    "tiktok.com": "Social", "threads.net": "Social", "mastodon.social": "Social",
    
    # Social Bookmarking
    "mix.com": "Social Bookmarking", "digg.com": "Social Bookmarking",
    "scoop.it": "Social Bookmarking", "flipboard.com": "Social Bookmarking",
    
    # Business Listings
    "yelp.com": "Business Listing", "yellowpages.com": "Business Listing",
    "manta.com": "Business Listing", "foursquare.com": "Business Listing",
    "trustpilot.com": "Business Listing",
    
    # Article Directories
    "ezinearticles.com": "Article Directory", "selfgrowth.com": "Article Directory",
    
    # Classifieds
    "craigslist.org": "Classifieds", "gumtree.com": "Classifieds", "olx.com": "Classifieds",
    
    # Press Release
    "prnewswire.com": "Press Release", "prweb.com": "Press Release",
    
    # Profile/Bio
    "about.me": "Profile", "linktr.ee": "Profile", "bio.link": "Profile",
    
    # Portfolio
    "behance.net": "Portfolio", "dribbble.com": "Portfolio", "deviantart.com": "Portfolio",
    
    # Review Sites
    "g2.com": "Review Site", "capterra.com": "Review Site", "producthunt.com": "Review Site",
    
    # Wiki/Q&A
    "wikipedia.org": "Wiki", "wikihow.com": "Wiki", "answers.com": "Q&A",
}

# Country detection by TLD
TLD_COUNTRY = {
    ".in": "India", ".co.in": "India",
    ".us": "USA", ".com": "Global", ".org": "Global", ".net": "Global", ".io": "Global",
    ".co.uk": "UK", ".uk": "UK",
    ".au": "Australia", ".com.au": "Australia",
    ".ca": "Canada", ".de": "Germany", ".fr": "France",
    ".jp": "Japan", ".br": "Brazil",
    ".edu": "Education", ".gov": "Government",
}


def get_domain(url: str) -> str:
    """Extract clean domain from URL."""
    try:
        domain = urlparse(url).netloc.lower()
        return domain[4:] if domain.startswith("www.") else domain
    except:
        return ""


def detect_type_by_domain(url: str) -> Optional[str]:
    """Detect type from known domains."""
    domain = get_domain(url)
    
    if domain in KNOWN_PLATFORMS:
        return KNOWN_PLATFORMS[domain]
    
    for known, ptype in KNOWN_PLATFORMS.items():
        if domain.endswith("." + known):
            return ptype
    
    return None


def detect_country(url: str) -> str:
    """Detect country from domain TLD."""
    domain = get_domain(url)
    
    for tld, country in sorted(TLD_COUNTRY.items(), key=lambda x: -len(x[0])):
        if domain.endswith(tld):
            return country
    
    return "Global"


def check_keywords(text: str, keywords: List[str]) -> bool:
    """Check if any keywords exist in text."""
    text_lower = text.lower()
    return any(kw in text_lower for kw in keywords)


def fetch_page(url: str) -> Optional[str]:
    """Fetch page content."""
    try:
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html"},
            timeout=TIMEOUT,
            allow_redirects=True
        )
        return response.text if response.status_code == 200 else None
    except:
        return None


def verify_url(url: str) -> Dict[str, Any]:
    """Verify URL and detect features."""
    result = {
        "url": url,
        "title": "",
        "has_signup": False,
        "has_submission": False,
        "has_write_for_us": False,
        "type_label": "Unknown",
        "country": detect_country(url),
        "verified": False,
        "error": None,
    }
    
    # Check known platforms first
    known_type = detect_type_by_domain(url)
    if known_type:
        result["type_label"] = known_type
    
    # Fetch and analyze page
    html = fetch_page(url)
    
    if html:
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            # Get title
            if soup.title and soup.title.string:
                result["title"] = soup.title.string.strip()[:100]
            
            # Remove scripts/styles and get text
            for tag in soup(["script", "style"]):
                tag.decompose()
            text = soup.get_text(separator=" ", strip=True)[:5000]
            
            # Check features
            result["has_signup"] = check_keywords(text, SIGNUP_KEYWORDS)
            result["has_submission"] = check_keywords(text, SUBMISSION_KEYWORDS)
            result["has_write_for_us"] = check_keywords(text, WRITE_FOR_US_KEYWORDS)
            
            # Infer type from features if unknown
            if result["type_label"] == "Unknown":
                if result["has_write_for_us"]:
                    result["type_label"] = "Guest Blog"
                elif result["has_submission"]:
                    result["type_label"] = "Submission Site"
            
            result["verified"] = True
            
        except Exception as e:
            result["error"] = str(e)
    else:
        result["error"] = "Could not fetch page"
        # Still use known type if available
        if known_type:
            result["verified"] = True
    
    return result


def verify_urls_batch(urls: List[str], progress_callback: Optional[Callable] = None, max_workers: int = MAX_WORKERS) -> List[Dict[str, Any]]:
    """Verify multiple URLs in parallel."""
    results = []
    total = len(urls)
    
    if total == 0:
        return results
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {executor.submit(verify_url, url): url for url in urls}
        completed = 0
        
        for future in as_completed(future_to_url):
            completed += 1
            try:
                result = future.result()
                results.append(result)
            except:
                results.append({
                    "url": future_to_url[future],
                    "title": "", "has_signup": False, "has_submission": False,
                    "has_write_for_us": False, "type_label": "Error",
                    "country": "Unknown", "verified": False, "error": "Failed"
                })
            
            if progress_callback:
                progress_callback(completed, total, future_to_url[future])
    
    return results


def merge_verification_results(results: List[Dict], verifications: List[Dict]) -> List[Dict]:
    """Merge verification data into results."""
    lookup = {v["url"]: v for v in verifications}
    
    for r in results:
        if r.get("url") in lookup:
            v = lookup[r["url"]]
            r.update({
                "has_signup": v.get("has_signup", False),
                "has_submission": v.get("has_submission", False),
                "has_write_for_us": v.get("has_write_for_us", False),
                "type_label": v.get("type_label", "Unknown"),
                "country": v.get("country", "Unknown"),
                "title": v.get("title") or r.get("title", ""),
                "verified": v.get("verified", False),
            })
    
    return results
