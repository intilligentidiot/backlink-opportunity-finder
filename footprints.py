"""
Footprints Engine for Backlink Opportunity Finder
Optimized search patterns for better results.
"""

from typing import List, Dict, Optional
import urllib.parse

# Category footprints - using flexible patterns (minimal quotes for more results)
FOOTPRINTS: Dict[str, List[str]] = {
    "guest_blogs": [
        '{kw} write for us',
        '{kw} guest post',
        '{kw} submit article',
        '{kw} contribute',
        '{kw} become contributor',
        '{kw} guest author guidelines',
        '{kw} accepting guest posts',
    ],
    "business_listings": [
        '{kw} add business free',
        '{kw} submit business',
        '{kw} business directory',
        '{kw} add listing',
        '{kw} free business listing',
        '{kw} company directory submit',
    ],
    "classifieds": [
        '{kw} post free ad',
        '{kw} classified ads',
        '{kw} free classifieds',
        '{kw} post advertisement',
        '{kw} free ads posting',
    ],
    "ppt_pdf_sharing": [
        '{kw} slideshare',
        '{kw} upload presentation',
        '{kw} share slides',
        '{kw} scribd',
        '{kw} document sharing',
    ],
    "social_community": [
        '{kw} forum',
        '{kw} community',
        '{kw} discussion board',
        '{kw} join discussion',
        '{kw} reddit',
    ],
}

# Country site filters
COUNTRY_FILTERS: Dict[str, str] = {
    "india": "site:.in",
    "usa": "",
    "uk": "site:.co.uk OR site:.uk",
    "australia": "site:.au",
    "canada": "site:.ca",
    "germany": "site:.de",
    "global": "",
    "none": "",
}

# Display names
CATEGORY_NAMES: Dict[str, str] = {
    "guest_blogs": "Guest Blogs / Articles",
    "business_listings": "Business Listings",
    "classifieds": "Classifieds",
    "ppt_pdf_sharing": "PPT / PDF Sharing",
    "social_community": "Social / Community",
}

COUNTRY_NAMES: Dict[str, str] = {
    "india": "India",
    "usa": "USA",
    "uk": "UK",
    "australia": "Australia",
    "canada": "Canada",
    "germany": "Germany",
    "global": "Global",
    "none": "No Country Filter",
}


def get_footprints(category: str) -> List[str]:
    """Get footprint templates for a category."""
    return FOOTPRINTS.get(category, FOOTPRINTS["guest_blogs"])


def get_category_keys() -> List[str]:
    """Get all category keys."""
    return list(FOOTPRINTS.keys())


def get_country_keys() -> List[str]:
    """Get all country keys."""
    return list(COUNTRY_FILTERS.keys())


def generate_queries(
    keyword: str,
    industry: Optional[str],
    category: str,
    country: str,
    max_queries: int = 8
) -> List[Dict[str, str]]:
    """Generate search queries from keyword, category, and country."""
    footprints = get_footprints(category)
    country_filter = COUNTRY_FILTERS.get(country, "")
    
    # Combine keyword with industry
    kw = keyword.strip()
    if industry and industry.strip():
        kw = f"{kw} {industry.strip()}"
    
    queries = []
    for footprint in footprints[:max_queries]:
        query = footprint.replace("{kw}", kw)
        if country_filter:
            query = f"{query} {country_filter}"
        
        queries.append({
            "query": query,
            "footprint": footprint,
            "country_filter": country_filter,
        })
    
    return queries


def get_google_search_url(query: str) -> str:
    """Generate Google search URL for manual searching."""
    return f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
