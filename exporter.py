"""
CSV Exporter for Backlink Opportunity Finder
Exports search results with Opportunity detection fields.
"""

import os
import csv
import logging
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

# Default export directory
EXPORT_DIR = Path(__file__).parent / "data"


def ensure_export_dir():
    """Ensure the export directory exists."""
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def generate_filename(prefix: str = "backlink_results") -> str:
    """Generate a timestamped filename for export."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{timestamp}.csv"


def export_to_csv(
    results: List[Dict[str, Any]],
    filename: Optional[str] = None,
    directory: Optional[str] = None
) -> str:
    """
    Export results to a CSV file.
    
    Args:
        results: List of result dicts
        filename: Optional filename (auto-generated if not provided)
        directory: Optional directory path (uses default if not provided)
        
    Returns:
        Full path to the exported CSV file
    """
    if not filename:
        filename = generate_filename()
    
    if directory:
        export_path = Path(directory) / filename
    else:
        ensure_export_dir()
        export_path = EXPORT_DIR / filename
    
    # Define CSV columns (new structure with Opportunity)
    fieldnames = [
        "URL",
        "FinalURL",
        "Domain",
        "Title",
        "Snippet",
        "Engine",
        "Category",
        "Country",
        "Opportunity",
        "HasSignup",
        "HasSubmission",
        "HasWriteForUs",
        "HTTPStatus",
        "Notes",
        "Verified",
    ]
    
    try:
        with open(export_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for result in results:
                row = {
                    "URL": result.get("url", ""),
                    "FinalURL": result.get("final_url", result.get("url", "")),
                    "Domain": result.get("domain", ""),
                    "Title": result.get("title", ""),
                    "Snippet": result.get("snippet", ""),
                    "Engine": result.get("engine", ""),
                    "Category": result.get("category", ""),
                    "Country": result.get("country", ""),
                    "Opportunity": result.get("opportunity", "Unknown"),
                    "HasSignup": "Yes" if result.get("has_signup") else "No",
                    "HasSubmission": "Yes" if result.get("has_submission") else "No",
                    "HasWriteForUs": "Yes" if result.get("has_write_for_us") else "No",
                    "HTTPStatus": result.get("http_status", ""),
                    "Notes": result.get("notes", ""),
                    "Verified": "Yes" if result.get("verified") else "No",
                }
                writer.writerow(row)
        
        logger.info(f"Exported {len(results)} results to {export_path}")
        return str(export_path)
        
    except Exception as e:
        logger.error(f"Error exporting to CSV: {e}")
        raise


def import_urls_from_file(filepath: str) -> List[str]:
    """
    Import URLs from a text file (one URL per line).
    
    Args:
        filepath: Path to the text file
        
    Returns:
        List of URLs
    """
    urls = []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and line.startswith(("http://", "https://")):
                    urls.append(line)
                elif line and "." in line and not line.startswith("#"):
                    urls.append(f"https://{line}")
        
        logger.info(f"Imported {len(urls)} URLs from {filepath}")
        return urls
        
    except Exception as e:
        logger.error(f"Error importing URLs from file: {e}")
        return []
