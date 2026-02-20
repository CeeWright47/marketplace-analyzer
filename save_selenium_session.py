"""
One-time script to login to Facebook and save session cookies for Selenium scraper.

Usage:
    python save_selenium_session.py

This will:
1. Open a visible Chrome browser
2. Auto-fill your Facebook credentials from .env
3. Wait for you to complete 2FA/security checks manually
4. Save cookies to fb_selenium_cookies.pkl
5. Close the browser

After running this once, your scraper can reuse the session without logging in again.
"""

import os
import time
import pickle
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Load environment variables
load_dotenv()

COOKIE_FILE = "fb_selenium_cookies.pkl"


def save_facebook_session():
    """Launch headful browser, login, and save cookies"""
    
    # Get credentials from environment
    email = os.getenv('FB_EMAIL')
    password = os.getenv('FB_PASSWORD')
    
    if not email or not password:
        print("❌ ERROR: FB_EMAIL and FB_PASSWORD must be set in .env file")
        print("\nAdd these lines to your .env file:")
        print("FB_EMAIL=your_email@example.com")
        print("FB_PASSWORD=your_password")
        return
    
    print("=" * 60)
    print("Facebook Session Saver for Selenium")
    print("=" * 60)
    print(f"\n📧 Using email: {email}")
    print(f"🔐 Password: {'*' * len(password)}")
    print("\n🌐 Launching browser (HEADFUL mode)...\n")
    
    # Configure browser (NOT headless - we need to see it)
    options = Options()
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    driver = webdriver.Chrome(options=options)
    driver.set_window_size(1200, 900)
    
    try:
        # Navigate to Facebook
        print("1️⃣ Navigating to Facebook...")
        driver.get("https://www.facebook.com")
        time.sleep(3)
        
        # Check if already logged in
        if "login" not in driver.current_url.lower():
            print("✅ Already logged in from previous session!")
            print("\n💾 Saving session cookies...")
            save_cookies(driver)
            return
        
        # Fill in email
        print("2️⃣ Filling in email...")
        try:
            email_field = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "email"))
            )
            email_field.clear()
            email_field.send_keys(email)
            print("   ✅ Email entered")
        except Exception as e:
            print(f"   ⚠️ Could not auto-fill email: {e}")
            print("   Please enter your email manually in the browser window")
        
        # Fill in password
        print("3️⃣ Filling in password...")
        try:
            password_field = driver.find_element(By.ID, "pass")
            password_field.clear()
            password_field.send_keys(password)
            print("   ✅ Password entered")
        except Exception as e:
            print(f"   ⚠️ Could not auto-fill password: {e}")
            print("   Please enter your password manually in the browser window")
        
        # Click login button
        print("4️⃣ Clicking login button...")
        try:
            login_button = driver.find_element(By.NAME, "login")
            login_button.click()
            print("   ✅ Login button clicked")
        except Exception as e:
            print(f"   ⚠️ Could not click login: {e}")
            print("   Please click the login button manually")
        
        print("\n⏳ Waiting for login to process...")
        time.sleep(5)
        
        # Check for 2FA or security check
        current_url = driver.current_url.lower()
        
        if "checkpoint" in current_url or "two_factor" in current_url:
            print("\n🔐 TWO-FACTOR AUTHENTICATION REQUIRED")
            print("=" * 60)
            print("Facebook is asking for 2FA verification.")
            print("Please complete the verification in the browser window.")
            print("Press ENTER here after you've successfully logged in...")
            print("=" * 60)
            input()
        elif "login" in current_url:
            print("\n⚠️ Login may have failed or requires additional verification")
            print("Please complete login manually in the browser window.")
            print("Press ENTER here after you've successfully logged in...")
            input()
        else:
            print("✅ Login appears successful!")
            time.sleep(2)
        
        # Verify we're logged in
        driver.get("https://www.facebook.com/marketplace")
        time.sleep(3)
        
        if "login" in driver.current_url.lower():
            print("\n❌ ERROR: Still on login page. Login failed.")
            print("Please try again and complete any security checks.")
            return
        
        print("\n✅ Login verified! You are now logged into Facebook.")
        
        # Save cookies
        print("\n💾 Saving session cookies...")
        save_cookies(driver)
        
    except Exception as e:
        print(f"\n❌ Error during session save: {e}")
    
    finally:
        print("\n🔚 Closing browser...")
        driver.quit()


def save_cookies(driver):
    """Save cookies to pickle file"""
    cookies = driver.get_cookies()
    with open(COOKIE_FILE, 'wb') as f:
        pickle.dump(cookies, f)
    
    print(f"✅ Session saved to {COOKIE_FILE}")
    print(f"📦 Saved {len(cookies)} cookies")
    print("\n" + "=" * 60)
    print("SUCCESS! Your Selenium scraper can now reuse this session.")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Run your scraper normally (it will auto-load this session)")
    print("2. Session typically lasts 30-60 days")
    print("3. Re-run this script if you get logged out")
    print("\nFile created:")
    print(f"  • {COOKIE_FILE}")


if __name__ == "__main__":
    save_facebook_session()
