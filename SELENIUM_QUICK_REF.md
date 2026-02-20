# Quick Reference: Hardened Selenium Scraper

## 🚀 Quick Start

```bash
# 1. Save session (one time)
python save_selenium_session.py

# 2. Run your app
python web_app_simple.py

# 3. Search on http://localhost:5000
# Scraper auto-loads session and scrolls aggressively!
```

## 📝 Key Changes

| Feature | Before | After |
|---------|--------|-------|
| **Scroll stopping** | 3 no-growth scrolls | **10 no-growth scrolls** |
| **Scroll timing** | Fixed 1.5s | **Random 2.5-5s** (human-like) |
| **Scroll amount** | Fixed 1500px | **Random 1500-2000px** |
| **Upward scrolls** | Never | **Every 5th scroll** (triggers reflow) |
| **Container detection** | Window only | **Auto-detects scrollable divs** |
| **Session handling** | Per-request login | **Persistent cookies** |
| **Typical results** | ~24 items | **50-100+ items** |

## 🔧 Core Functions

```python
from marketplace_scraper_selenium import MarketplaceScraper, save_session, load_session

# Initialize and scrape
scraper = MarketplaceScraper()
scraper.init_driver(headless=True)  # Auto-loads fb_selenium_cookies.pkl
listings = scraper.scrape_marketplace(
    url="https://www.facebook.com/marketplace/charlotte/search?query=Camera&radius=20",
    scrolls=50,
    log_callback=print
)

# Returns list of dicts:
# [{listing_id, title, price, price_text, url, image_url, location, scraped_at}, ...]
```

## 📦 Files

| File | Purpose | Tracked? |
|------|---------|----------|
| `marketplace_scraper_selenium.py` | Hardened scraper | ✅ Git |
| `save_selenium_session.py` | One-time login | ✅ Git |
| `fb_selenium_cookies.pkl` | Saved session | ❌ `.gitignore` |
| `SELENIUM_SESSION_GUIDE.md` | Full documentation | ✅ Git |

## ⚙️ Environment Variables

```env
# Required for save_selenium_session.py
FB_EMAIL=your_email@example.com
FB_PASSWORD=your_password

# Optional for production (base64 encoded session)
FB_SESSION_BASE64=<base64 string>
```

## 🐛 Common Issues

**"Stopped at 24 items"**
→ Increase `max_stagnant` to 15+ in `scroll_page()`

**"No saved session found"**
→ Run `python save_selenium_session.py`

**"Session invalid"**
→ Delete `fb_selenium_cookies.pkl` and re-run `save_selenium_session.py`

**"Still returns 0 results"**
→ Check `is_blocked_or_logged_out()` in debug log
→ Try headful mode: `init_driver(headless=False)`

## 🔐 Production Deploy (Render)

```bash
# Local: Encode session
python -c "import base64; print(base64.b64encode(open('fb_selenium_cookies.pkl', 'rb').read()).decode())" > session_b64.txt

# Render: Add env var
FB_SESSION_BASE64=<paste from session_b64.txt>

# App: Decode on startup (add to web_app_simple.py)
import os, base64
if os.getenv('FB_SESSION_BASE64'):
    with open('fb_selenium_cookies.pkl', 'wb') as f:
        f.write(base64.b64decode(os.getenv('FB_SESSION_BASE64')))
```

## 📊 Expected Output

```
🔗 Step 1: Navigating to Marketplace URL...
   Keywords: Camera
   ✅ Page loaded successfully

⏳ Waiting for listings to appear...
✅ Main content area loaded
✅ 24 listing cards detected!

Step 3: Scrolling to load more items...
✅ Detected scrollable container: div[role='main'] > div
Scroll 3/50 | Cards: 48 | Stagnant: 0/10
Scroll 6/50 | Cards: 72 | Stagnant: 0/10
Scroll 9/50 | Cards: 96 | Stagnant: 0/10
Scroll 15/50 | Cards: 96 | Stagnant: 6/10
✅ No new cards after 10 scrolls. Results exhausted at 96 cards.
📊 Scroll complete: 96 total listing cards found

📦 Found 96 potential listing anchors in main content area
   Item 1: title='Canon EOS Rebel T7', price='$350', location='Charlotte, NC'
   Item 2: title='Sony A6000 Camera', price='$450', location='Matthews, NC'
   ...
   
📊 Extraction Summary:
   Total anchors found: 96
   Filtered out: 12 (8 duplicates, 2 $0, 2 $1, 0 no title, 0 invalid, 0 errors)
   ✅ Valid listings: 84
```

## 🎯 Key Improvements

1. ✅ **10x more aggressive scrolling** - doesn't give up at 24 items
2. ✅ **Human-like timing** - random waits avoid detection
3. ✅ **Smart container detection** - scrolls the right element
4. ✅ **Session persistence** - no login per scrape
5. ✅ **Production-ready** - Docker/Render compatible

---

**Need help?** Check `SELENIUM_SESSION_GUIDE.md` for full documentation.
