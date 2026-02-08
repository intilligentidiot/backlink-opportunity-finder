"""
CSV Exporter for Backlink Opportunity Finder
Exports search results to CSV format.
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
    
    # Define CSV columns
    fieldnames = [
        "URL",
        "Title", 
        "Type",
        "Engine",
        "Category",
        "Country",
        "HasSignup",
        "HasSubmission",
        "HasWriteForUs",
        "Verified",
    ]
    
    try:
        with open(export_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for result in results:
                row = {
                    "URL": result.get("url", ""),
                    "Title": result.get("title", ""),
                    "Type": result.get("type_label", "Unknown"),
                    "Engine": result.get("engine", ""),
                    "Category": result.get("category", ""),
                    "Country": result.get("country", ""),
                    "HasSignup": "Yes" if result.get("has_signup") else "No",
                    "HasSubmission": "Yes" if result.get("has_submission") else "No",
                    "HasWriteForUs": "Yes" if result.get("has_write_for_us") else "No",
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
                elif line and "." in line:
                    urls.append(f"https://{line}")
        
        logger.info(f"Imported {len(urls)} URLs from {filepath}")
        return urls
        
    except Exception as e:
        logger.error(f"Error importing URLs from file: {e}")
        return []
