"""
One-time script to log into Facebook and save session state.
Run this HEADFUL (with browser visible) to create fb_state.json.

Usage:
    python save_fb_state.py

Requirements:
    - FB_EMAIL and FB_PASSWORD in .env file
    - Playwright installed (playwright install chromium)
"""

import os
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

load_dotenv()

FB_EMAIL = os.getenv('FB_EMAIL')
FB_PASSWORD = os.getenv('FB_PASSWORD')

if not FB_EMAIL or not FB_PASSWORD:
    print("❌ Missing FB_EMAIL or FB_PASSWORD in .env file")
    exit(1)

def save_facebook_session():
    """Login to Facebook headful and save session state"""
    with sync_playwright() as p:
        print("🌐 Launching browser (HEADFUL)...")
        browser = p.chromium.launch(headless=False)  # Visible browser
        context = browser.new_context(
            viewport={'width': 1280, 'height': 720},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        )
        page = context.new_page()
        
        print("🔐 Logging into Facebook...")
        page.goto("https://www.facebook.com", wait_until="domcontentloaded")
        page.wait_for_timeout(2000)
        
        # Fill login form
        try:
            email_input = page.locator("input[name='email'], input[type='email']").first
            email_input.fill(FB_EMAIL)
            
            pass_input = page.locator("input[name='pass'], input[type='password']").first
            pass_input.fill(FB_PASSWORD)
            
            login_button = page.locator("button[name='login'], button[type='submit']").first
            login_button.click()
            
            print("⏳ Waiting for login to complete...")
            print("   👉 Complete any 2FA/verification in the browser window")
            print("   👉 Once you see your Facebook feed, press ENTER here...")
            
            # Wait for user to confirm they're logged in
            input()
            
            print("💾 Saving session state to fb_state.json...")
            context.storage_state(path="fb_state.json")
            
            print("✅ Session saved successfully!")
            print("   You can now run scraper in headless mode with this session.")
            
        except Exception as e:
            print(f"❌ Login failed: {e}")
            print("   Make sure Facebook credentials are correct in .env")
        
        finally:
            browser.close()

if __name__ == "__main__":
    save_facebook_session()
