# Playwright Migration Guide

## Overview
Successfully migrated from Selenium to Playwright for production-ready, headless browser automation.

## Changes Made

### 1. New Scraper Implementation
- **File**: `marketplace_scraper_playwright.py`
- **Key Features**:
  - Headless Chromium with stealth configurations
  - Auto-wait logic (no manual `time.sleep`)
  - Production-ready browser args: `--no-sandbox`, `--disable-dev-shm-usage`
  - Centralized browser management via `PlaywrightBrowserManager`
  - Same data structures as Selenium version (backward compatible)
  - Docker/Render compatible

### 2. Updated Dependencies
- **Removed**: `selenium==4.15.0`
- **Added**: `playwright==1.40.0`

### 3. Updated Files
- `web_app_simple.py` - Import changed to use Playwright scraper
- `requirements.txt` - Selenium → Playwright
- `Dockerfile` - Optimized for Playwright with system dependencies
- `render.yaml` - Deployment config for Render platform

## Installation Steps

### Local Development

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Install Playwright browsers**:
   ```bash
   playwright install chromium
   ```

3. **Install system dependencies** (Linux/macOS):
   ```bash
   playwright install-deps chromium
   ```

4. **Run the application**:
   ```bash
   python web_app_simple.py
   ```

### Docker Deployment

1. **Build the image**:
   ```bash
   docker build -t marketplace-analyzer-pro .
   ```

2. **Run the container**:
   ```bash
   docker run -p 5000:5000 \
     -e DATABASE_URL="your_database_url" \
     -e STRIPE_SECRET_KEY="your_stripe_key" \
     -e FB_EMAIL="your_fb_email" \
     -e FB_PASSWORD="your_fb_password" \
     -e OPENAI_API_KEY="your_openai_key" \
     marketplace-analyzer-pro
   ```

### Render Deployment

1. **Push code to GitHub**:
   ```bash
   git add .
   git commit -m "Migrate to Playwright"
   git push origin main
   ```

2. **Create new Web Service on Render**:
   - Environment: Docker
   - Use `render.yaml` configuration
   - Add environment variables in Render dashboard

3. **Deploy**:
   - Render will automatically install Playwright browsers
   - Build command includes `playwright install chromium`

## Key Differences from Selenium

### Browser Initialization
**Before (Selenium)**:
```python
options = webdriver.ChromeOptions()
options.add_argument('--start-maximized')
driver = webdriver.Chrome(options=options)
```

**After (Playwright)**:
```python
playwright = sync_playwright().start()
browser, context = PlaywrightBrowserManager.get_browser_context(playwright, headless=True)
page = context.new_page()
```

### Element Selection
**Before (Selenium)**:
```python
element = driver.find_element(By.XPATH, "//input[@id='email']")
element.send_keys("text")
```

**After (Playwright)**:
```python
element = page.locator("#email")
element.fill("text")
```

### Waiting
**Before (Selenium)**:
```python
time.sleep(5)  # Manual waiting
WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.ID, "email")))
```

**After (Playwright)**:
```python
# Auto-wait built-in - no manual sleeps needed
page.locator("#email").wait_for(state="visible", timeout=10000)
# Or use page.wait_for_timeout() sparingly for specific delays
page.wait_for_timeout(2000)
```

### Navigation
**Before (Selenium)**:
```python
driver.get("https://example.com")
time.sleep(3)
```

**After (Playwright)**:
```python
page.goto("https://example.com", wait_until="domcontentloaded")
```

### Cleanup
**Before (Selenium)**:
```python
driver.quit()
```

**After (Playwright)**:
```python
page.close()
context.close()
browser.close()
playwright.stop()
```

## Production Configuration

### Browser Arguments
The following production-ready arguments are configured:
- `--no-sandbox` - Required for Docker/containerized environments
- `--disable-setuid-sandbox` - Security sandbox disabled for containers
- `--disable-dev-shm-usage` - Use /tmp instead of /dev/shm for shared memory
- `--disable-blink-features=AutomationControlled` - Hide automation detection
- `--window-size=1920,1080` - Standard desktop viewport
- `--disable-notifications` - Block notification popups
- `--disable-save-password-bubble` - Disable password save prompts

### Stealth Techniques
Anti-detection measures implemented:
```javascript
Object.defineProperty(navigator, 'webdriver', {
    get: () => undefined
});
```

### Context Configuration
- Realistic User-Agent
- Standard viewport (1920x1080)
- Locale: en-US
- Timezone: America/New_York

## Troubleshooting

### "playwright: command not found"
```bash
pip install playwright
playwright install chromium
```

### "Browser not found" error
```bash
# Install browsers explicitly
playwright install chromium

# On Linux, also install system dependencies
playwright install-deps chromium
```

### Docker build fails
Ensure Dockerfile includes all system dependencies:
```dockerfile
RUN apt-get update && apt-get install -y \
    libnss3 libatk-bridge2.0-0 libdrm2 libxkbcommon0 \
    libgbm1 libasound2 libatspi2.0-0 libxdamage1 libxrandr2
```

### Render deployment issues
- Verify `PLAYWRIGHT_BROWSERS_PATH` is set in environment variables
- Check build logs for Playwright installation success
- Ensure sufficient RAM (minimum 1GB for Playwright)

## Performance Improvements

### Faster Execution
- Playwright's auto-wait reduces flaky tests
- No need for explicit `time.sleep()` calls
- Better handling of dynamic content

### Resource Efficiency
- Headless mode uses less memory
- Context isolation improves security
- Browser reuse across requests (if implementing connection pooling)

### Better Error Handling
- Clearer error messages from Playwright
- Built-in retry logic for network requests
- Timeout errors are more descriptive

## Backward Compatibility

The new `MarketplaceScraper` class maintains the same interface:
- `init_driver()` - Initialize browser
- `login_to_facebook()` - Login flow
- `scrape_marketplace()` - Main scraping function
- `download_all_images()` - Image downloads
- `analyze_all_listings()` - AI analysis
- `export_to_excel()` - Excel export
- `cleanup()` - Resource cleanup

**No changes required to Flask routes or billing logic.**

## Testing Checklist

- [ ] Local development works with Playwright
- [ ] Facebook login successful
- [ ] Marketplace scraping returns listings
- [ ] Images download correctly
- [ ] AI analysis completes
- [ ] Excel export works with images
- [ ] Docker image builds successfully
- [ ] Docker container runs and scrapes
- [ ] Render deployment successful
- [ ] All environment variables set correctly

## Rollback Plan

If issues arise, rollback is simple:

1. Restore old files:
   ```bash
   git checkout HEAD~1 marketplace_scraper_gui.py
   git checkout HEAD~1 web_app_simple.py
   git checkout HEAD~1 requirements.txt
   ```

2. Reinstall Selenium:
   ```bash
   pip uninstall playwright
   pip install selenium==4.15.0
   ```

3. Redeploy

## Next Steps

1. **Test thoroughly** in development environment
2. **Deploy to staging** (if available)
3. **Monitor performance** and error rates
4. **Optimize scroll counts** based on real-world performance
5. **Consider connection pooling** for multiple concurrent requests
6. **Add request queuing** if scaling to multiple users

## Support

For issues specific to:
- **Playwright**: https://playwright.dev/python/docs/intro
- **Docker**: Check container logs with `docker logs <container_id>`
- **Render**: Check build and runtime logs in Render dashboard

## Notes

- Playwright is significantly more stable than Selenium for Facebook scraping
- Headless mode is production-ready and required for Docker/Render
- The new implementation is drop-in compatible with existing Flask app
- No changes to database schema, billing, or AI analysis logic
