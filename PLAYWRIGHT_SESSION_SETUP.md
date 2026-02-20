# Playwright Session-Based Scraping Setup

## Problem Fixed
- ❌ **Before**: Logging in headless on every scrape → Facebook returns neutered "bot shell" page
- ✅ **After**: One-time headful login saves session → Headless scrapes reuse authentic session

## Setup Steps

### 1. Create Facebook Session (One-Time)
```bash
python save_fb_state.py
```

**What happens:**
- Opens a visible Chrome window
- Navigates to Facebook
- Auto-fills your credentials from `.env`
- **WAIT** for you to complete any 2FA/verification
- Press ENTER when you see your Facebook feed
- Saves session to `fb_state.json`

**Important:**
- Do this on your local machine first
- Session expires after ~30-60 days
- Re-run when you see "session invalid" errors

### 2. Session File for Production (Render/Docker)

**Option A: Environment Variable (Recommended)**
```bash
# On your local machine after running save_fb_state.py
cat fb_state.json | base64 > fb_state_base64.txt

# Add to Render environment variables:
FB_SESSION_STATE=<paste base64 content>
```

**Option B: Git (Not Recommended - Security Risk)**
- Add `fb_state.json` to git (⚠️ contains auth tokens)
- Deploy with your code

**Decode in production** (if using Option A):
```python
# Add to web_app_simple.py startup
import base64
import os

fb_session_base64 = os.getenv('FB_SESSION_STATE')
if fb_session_base64 and not os.path.exists('fb_state.json'):
    with open('fb_state.json', 'w') as f:
        f.write(base64.b64decode(fb_session_base64).decode())
```

### 3. Run Scraper
```bash
python web_app_simple.py
```

Now all scrapes will:
1. ✅ Load `fb_state.json` (no login required)
2. ✅ Run headless at full speed
3. ✅ Get real Marketplace results (not bot shell)

## Files Changed

### New Files
- `save_fb_state.py` - Session creation script
- `fb_state.json` - Saved Facebook session (⚠️ keep secret)

### Modified Files
- `marketplace_scraper_playwright.py`:
  - Added `storage_state` parameter to `init_driver()`
  - Added `is_blocked_or_logged_out()` detector
  - Fixed extraction to use scoped selectors
  - Removed per-request login logic

- `web_app_simple.py`:
  - Changed `scraper.init_driver()` to `scraper.init_driver(headless=True, storage_state="fb_state.json")`
  - Removed `scraper.login_to_facebook()` call
  - Added check for `fb_state.json` existence

## Troubleshooting

### "Session invalid" error
```bash
# Recreate session
python save_fb_state.py
```

### "fb_state.json not found"
```bash
# You forgot step 1
python save_fb_state.py
```

### Still getting $0 prices
- Check debug logs for "aria-label" output
- Facebook may have changed HTML structure
- Session might be invalid (recreate it)

### Production deployment issues
- Make sure `fb_state.json` exists in production filesystem
- OR decode from `FB_SESSION_STATE` env var on startup
- Check Playwright is installed: `playwright install chromium`

## Migration Path (If Reverting to Selenium)

If Playwright still doesn't work:
1. Keep `save_fb_state.py` concept (works with Selenium too)
2. Load cookies instead of storage_state:
   ```python
   # Selenium equivalent
   driver.get("https://facebook.com")
   with open("fb_cookies.json") as f:
       cookies = json.load(f)
       for cookie in cookies:
           driver.add_cookie(cookie)
   ```

## Security Notes

⚠️ **`fb_state.json` contains authentication tokens!**
- Don't commit to public repos
- Add to `.gitignore`
- Use environment variables in production
- Rotate session every 30 days
