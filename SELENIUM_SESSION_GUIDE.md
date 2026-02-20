# Selenium Session Management Guide

## Overview

The Selenium scraper uses **persistent session management** to avoid logging in on every scrape. This improves reliability, speed, and reduces the chance of triggering Facebook's bot detection.

## Quick Start

### 1. Save Your Session (One Time)

```bash
python save_selenium_session.py
```

This will:
- Open a visible Chrome browser
- Auto-fill your Facebook credentials from `.env`
- Wait for you to complete 2FA/security checks
- Save cookies to `fb_selenium_cookies.pkl`

### 2. Run Your Scraper

Your scraper will automatically load the saved session:

```python
from marketplace_scraper_selenium import MarketplaceScraper

scraper = MarketplaceScraper()
scraper.init_driver(headless=True)  # Auto-loads session
listings = scraper.scrape_marketplace(url, scrolls=50, log_callback=print)
```

## Files Created

| File | Purpose | Git Tracked? |
|------|---------|--------------|
| `fb_selenium_cookies.pkl` | Saved Facebook session cookies | ❌ No (in `.gitignore`) |
| `save_selenium_session.py` | One-time login script | ✅ Yes |

## Session Lifespan

- **Typical duration**: 30-60 days
- **Signs of expiration**: Scraper returns "session invalid" error
- **How to refresh**: Re-run `python save_selenium_session.py`

## Environment Variables Required

Add these to your `.env` file:

```env
FB_EMAIL=your_email@example.com
FB_PASSWORD=your_password_here
```

## Backward Compatibility

The scraper can also load Playwright's `fb_state.json` format automatically. It will try:

1. Playwright format (`fb_state.json`) if provided via `storage_state` parameter
2. Selenium pickle format (`fb_selenium_cookies.pkl`) as fallback
3. Fail with helpful error if neither exists

## Production Deployment (Docker/Render)

### Option 1: Commit Session File (Not Recommended)

⚠️ **Security Risk**: Cookies contain auth tokens

```bash
# NOT RECOMMENDED - exposes your Facebook session
git add fb_selenium_cookies.pkl
git commit -m "Add session"
git push
```

### Option 2: Base64 Encode (Recommended)

1. **Encode locally:**
   ```bash
   python -c "import base64; print(base64.b64encode(open('fb_selenium_cookies.pkl', 'rb').read()).decode())" > fb_session_base64.txt
   ```

2. **Set environment variable on Render:**
   ```
   FB_SESSION_BASE64=<paste contents of fb_session_base64.txt>
   ```

3. **Decode on server startup:**
   ```python
   import os
   import base64
   
   if os.getenv('FB_SESSION_BASE64'):
       with open('fb_selenium_cookies.pkl', 'wb') as f:
           f.write(base64.b64decode(os.getenv('FB_SESSION_BASE64')))
   ```

### Option 3: Run Headful on Server Once

Some VPS providers allow VNC/GUI access. Login once via VNC, save session, then run headless.

## Troubleshooting

### "No saved session found"

**Solution**: Run `python save_selenium_session.py` first

### "Session invalid or blocked"

**Cause**: Cookies expired or Facebook flagged the session

**Solution**: 
1. Delete `fb_selenium_cookies.pkl`
2. Run `python save_selenium_session.py` again
3. Complete any security checks Facebook shows

### "Could not auto-fill email/password"

**Cause**: Facebook changed login form structure

**Solution**: Manually enter credentials in the browser window when it opens

### Scraper returns 0 results but page loads

**Cause**: Session might be valid but Facebook is showing limited content

**Solution**:
1. Check debug log to see if `is_blocked_or_logged_out()` triggered
2. Try running in headful mode to see what Facebook is showing:
   ```python
   scraper.init_driver(headless=False)
   ```

## Security Best Practices

1. **Never commit session files to Git**
   - Already in `.gitignore`
   - Contains auth tokens that give full account access

2. **Use environment variables for credentials**
   - Never hardcode `FB_EMAIL` or `FB_PASSWORD`

3. **Rotate sessions regularly**
   - Re-save session every 30 days
   - Prevents stale session issues

4. **Use dedicated Facebook account for scraping**
   - Don't use your personal account
   - Reduces risk if account gets flagged

## Advanced: Custom Session Management

### Save to custom location:

```python
from marketplace_scraper_selenium import save_session

scraper.init_driver()
# ... login manually ...
save_session(scraper.driver, cookie_file="custom_session.pkl")
```

### Load from custom location:

```python
from marketplace_scraper_selenium import load_session

scraper.init_driver()
load_session(scraper.driver, cookie_file="custom_session.pkl")
```

## Comparison: Selenium vs Playwright Sessions

| Feature | Selenium | Playwright |
|---------|----------|------------|
| **Format** | Pickle (`.pkl`) | JSON (`.json`) |
| **What's Saved** | Cookies only | Cookies + localStorage + sessionStorage |
| **File Size** | ~5-10 KB | ~50-100 KB |
| **Cross-compatible** | ✅ Yes (via conversion) | ✅ Yes (via conversion) |
| **Human-readable** | ❌ No (binary) | ✅ Yes (JSON) |

Both formats work with both scrapers due to built-in conversion logic.
