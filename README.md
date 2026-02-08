# Backlink Opportunity Finder

A **100% FREE** Python desktop application for discovering SEO backlink opportunities. No paid APIs, no API keys required!

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![License](https://img.shields.io/badge/License-MIT-green.svg)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey.svg)

## Features

- **Free Search Engines**: DuckDuckGo and Bing HTML scraping (no API keys)
- **Safe Google Import**: Manual URL import for Google results (no automation)
- **5 Backlink Categories**:
  - Guest Blogs / Articles
  - Business Listings
  - Classifieds
  - PPT/PDF Sharing
  - Social/Community Posting
- **Country Filtering**: India, USA, UK, Australia, Canada
- **URL Verification**: Detects signup, submission, and "write for us" pages
- **Smart Rate Limiting**: Random delays, automatic backoff, 7-day caching
- **Modern GUI**: Dark theme with CustomTkinter
- **CSV Export**: Export all results with verification flags

## Quick Start

### Windows (Recommended)

1. **Double-click `run.bat`** - This will:
   - Create a virtual environment
   - Install all dependencies
   - Launch the application

### Manual Installation

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run
python app.py
```

## Usage

### Basic Search

1. Enter a **Primary Keyword** (e.g., "dental", "real estate")
2. Optionally add an **Industry** keyword
3. Select a **Category** (Guest Blogs, Business Listings, etc.)
4. Choose a **Country Filter** or leave as "No Filter"
5. Select search engines (DuckDuckGo/Bing)
6. Click **Start Search**

### Google Manual Import

For safe Google searching without automation:

1. Click **"Open Google Search"** - opens your browser
2. Copy result URLs from Google
3. Paste into the textbox (one per line)
4. Click **"Process URLs"**

### Export Results

Click **"Export to CSV"** to save results with all columns:
- URL, Title, Snippet, Engine, Category, Country
- HasSignup, HasSubmission, HasWriteForUs, Verified

## Safety Features

| Feature | Description |
|---------|-------------|
| **Random Delays** | 3-8 seconds between requests |
| **Single-Threaded** | One request at a time (search) |
| **Query Limits** | Max 10 queries per run |
| **Result Limits** | Max 40 per query, 200 total |
| **Domain Limits** | Max 3 URLs per domain |
| **Auto-Backoff** | Stops engine on 403/429/captcha |
| **7-Day Cache** | Reuses cached results |

## Project Structure

```
backlink_finder/
├── app.py               # Main GUI application
├── footprints.py        # Search footprints engine
├── search_providers.py  # DuckDuckGo & Bing scrapers
├── verifier.py          # URL verification module
├── cache.py             # SQLite caching
├── exporter.py          # CSV export
├── utils.py             # URL utilities
├── requirements.txt     # Dependencies
├── run.bat              # Windows launcher
├── data/                # Cache database
└── logs/                # Application logs
```

## Categories & Footprints

### Guest Blogs / Articles
- `"write for us"`, `"guest post"`, `"submit an article"`, `"contribute"`

### Business Listings
- `"add listing"`, `"submit business"`, `"business directory"`

### Classifieds
- `"post free ad"`, `"free classified"`, `"submit ad"`

### PPT/PDF Sharing
- `"upload presentation"`, `"share presentation"`, `"document sharing"`

### Social/Community
- `forum "create post"`, `"community" "post"`, `inurl:forum`

## Requirements

- Python 3.9+
- Windows 10/11
- Internet connection

## Troubleshooting

**"No results found"**
- Try a different keyword or category
- Check if search engines are blocked (wait and retry)
- Clear cache: Delete `data/cache.db`

**"Blocked by search engine"**
- Wait a few hours before retrying
- Use Google Manual Import instead

**GUI not loading**
- Run `pip install customtkinter` manually
- Check Python version (3.9+ required)

## License

MIT License - Free for personal and commercial use.

---

*Built with ❤️ for SEO professionals*
