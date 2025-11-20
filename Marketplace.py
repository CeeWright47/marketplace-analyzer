import time
import json
import argparse
import re
import os
from collections import OrderedDict
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Marketplace.py
#
# Simple Facebook Marketplace scraper using Selenium.
# - You must log into Facebook in the opened browser profile before running.
# - Respect Facebook's terms of service and robots policy. Use this only for public listings you are allowed to access.
#
# Requirements:
#   pip install selenium beautifulsoup4 openai
#   Download compatible ChromeDriver and set CHROMEDRIVER_PATH below or in args.
#
# Usage:
#   python Marketplace.py --url "https://www.facebook.com/marketplace/charlotte/electronics" --limit 100 --auto-login --analyze
#   python Marketplace.py --url "https://www.facebook.com/marketplace/your-location/search?query=bicycle" --limit 150 --analyze
#
# For AI analysis, set environment variable: OPENAI_API_KEY=your_key_here
# Use --auto-login flag to automatically login with stored credentials


CHROMEDRIVER_PATH = None  # set path or pass via --driver

def init_driver(driver_path=None, user_data_dir=None, headless=False):
    opts = webdriver.ChromeOptions()
    if user_data_dir:
        opts.add_argument(f"--user-data-dir={user_data_dir}")
    # do not use headless by default so you can log in interactively
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    service = Service(driver_path) if driver_path else Service()
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_window_size(1200, 900)
    return driver

def scroll_down(driver, pause=1.0):
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(pause)

def auto_login(driver, email, password):
    """Attempt to log into Facebook automatically."""
    try:
        print("Navigating to Facebook login...")
        driver.get("https://www.facebook.com/")
        time.sleep(3)
        
        # Check if already logged in
        if "login" not in driver.current_url.lower() and "checkpoint" not in driver.current_url:
            print("Already logged in!")
            return True
        
        # Find and fill email/phone
        try:
            email_field = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, "email"))
            )
            email_field.clear()
            email_field.send_keys(email)
            print("✓ Email/phone entered")
        except:
            print("⚠ Could not find email field")
            input("Please log in manually and press Enter...")
            return True
        
        # Find and fill password
        try:
            password_field = driver.find_element(By.ID, "pass")
            password_field.clear()
            password_field.send_keys(password)
            print("✓ Password entered")
        except:
            print("⚠ Could not find password field")
            input("Please complete login manually and press Enter...")
            return True
        
        # Click login button
        try:
            login_button = driver.find_element(By.NAME, "login")
            login_button.click()
            print("✓ Login button clicked")
        except:
            print("⚠ Could not find login button")
            input("Please complete login manually and press Enter...")
            return True
        
        print("\nWaiting for login to process...")
        time.sleep(5)
        
        # Wait and check for CAPTCHA or verification
        for i in range(3):
            time.sleep(3)
            current_url = driver.current_url
            
            if "checkpoint" in current_url or "captcha" in current_url.lower() or "challenge" in current_url.lower():
                print("\n" + "="*60)
                print("🤖 VERIFICATION REQUIRED!")
                print("Please complete the 'Are you human?' check in the browser")
                print("="*60)
                print("\nWaiting for you to complete verification...")
                
                # Wait for user to complete verification (max 2 minutes)
                timeout = time.time() + 120
                while time.time() < timeout:
                    time.sleep(3)
                    if "checkpoint" not in driver.current_url and "captcha" not in driver.current_url.lower():
                        print("✓ Verification completed!")
                        time.sleep(2)
                        return True
                
                print("\n⚠ Still waiting... Press Enter when verification is complete.")
                input()
                return True
            
            # Check if we're logged in
            if "login" not in current_url.lower():
                print("✓ Login successful!")
                time.sleep(2)
                return True
        
        # If still on login page after retries
        if "login" in driver.current_url.lower():
            print("\n⚠ Login may have failed. Please complete manually in the browser.")
            input("Press Enter after logging in...")
            return True
        
        print("✓ Login successful!")
        time.sleep(2)
        return True
        
    except Exception as e:
        print(f"\n⚠ Auto-login error: {e}")
        print("Please log in manually in the browser window.")
        input("Press Enter after logging in...")
        return False

def collect_listing_anchors(driver, limit, wait_seconds=300):
    """Collect anchor elements that link to marketplace items."""
    end_time = time.time() + wait_seconds
    anchors = []
    seen = set()
    last_count = 0
    no_change_count = 0
    
    print("Starting to collect listings...")
    
    while time.time() < end_time and len(anchors) < limit:
        # Scroll multiple times to trigger lazy loading
        for _ in range(3):
            driver.execute_script("window.scrollBy(0, 1000);")
            time.sleep(0.5)
        
        # Wait for new content to load
        time.sleep(8)
        
        # Collect all marketplace links
        elems = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/marketplace/item/"]')
        for e in elems:
            try:
                href = e.get_attribute("href")
            except Exception:
                continue
            if not href or href in seen:
                continue
            seen.add(href)
            anchors.append(e)
            if len(anchors) >= limit:
                break
        
        if len(anchors) >= limit:
            break
        
        # Check if we're still finding new items
        if len(anchors) == last_count:
            no_change_count += 1
            print(f"No new items ({no_change_count}/10)... Scrolling more aggressively")
            if no_change_count >= 10:  # Give it 10 tries
                print(f"\nNo new listings found after {no_change_count} attempts. Stopping at {len(anchors)} items.")
                break
        else:
            no_change_count = 0
        
        last_count = len(anchors)
        print(f"Collected {len(anchors)}/{limit} listings...", end='\r')
    
    print(f"\nFound {len(anchors)} total listings")
    return anchors[:limit]

def parse_anchor(a):
    """Extract basic info from an anchor element."""
    try:
        href = a.get_attribute("href")
        html = a.get_attribute("innerHTML")
        soup = BeautifulSoup(html, "html.parser")
        text = soup.get_text(separator=" ").strip()
        # heuristics for price (USD/other symbols)
        price_match = re.search(r'(\$\s?[\d,]+(?:\.\d+)?|£\s?[\d,]+|€\s?[\d,]+)', text)
        price = price_match.group(1) if price_match else None
        # title heuristics: the longest text chunk excluding price
        chunks = [c.strip() for c in re.split(r'\s{2,}|\n', text) if c.strip()]
        title = None
        for c in chunks:
            if price and price in c:
                continue
            if len(c) > (title and len(title) or 0):
                title = c
        # image if present
        img = None
        img_tag = soup.find("img")
        if img_tag and img_tag.get("src"):
            img = img_tag.get("src")
        return {
            "url": href,
            "title": title,
            "price": price,
            "image": img,
            "raw_text": text
        }
    except Exception as e:
        return {"url": None, "error": str(e)}

def fetch_listings(search_url, driver, limit=20):
    driver.get(search_url)
    # wait for page load
    WebDriverWait(driver, 20).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    
    # PRE-SCROLL: Load a bunch of content first
    print("Pre-loading listings by scrolling...")
    for i in range(15):  # Scroll 15 times to load content
        driver.execute_script("window.scrollBy(0, 1500);")
        time.sleep(3)  # Wait for content to load
        if (i + 1) % 5 == 0:
            print(f"  Pre-loaded scroll {i+1}/15...")
    
    print("Scrolling back to top...")
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(2)
    
    print("Now collecting all loaded listings...")
    anchors = collect_listing_anchors(driver, limit)
    listings = []
    seen_urls = set()
    for a in anchors:
        info = parse_anchor(a)
        if info.get("url") and info["url"] not in seen_urls:
            # Filter out $1 listings (placeholder/spam posts)
            price = info.get("price", "")
            if price and price.strip() in ["$1", "$ 1", "$1.00", "$ 1.00"]:
                continue
            listings.append(info)
            seen_urls.add(info["url"])
    return listings

def analyze_profitability_with_ai(listings, api_key=None):
    """Analyze listings for resale profitability using OpenAI."""
    try:
        from openai import OpenAI
    except ImportError:
        print("ERROR: openai package not installed. Run: pip install openai")
        return listings
    
    if not api_key:
        api_key = os.getenv("OPENAI_API_KEY")
    
    if not api_key:
        print("ERROR: No OpenAI API key found. Set OPENAI_API_KEY environment variable.")
        return listings
    
    client = OpenAI(api_key=api_key)
    
    print("\nAnalyzing listings with AI for profitability...\n")
    
    for idx, listing in enumerate(listings):
        # Use title if available, otherwise fall back to raw_text
        item_title = listing.get("title") or listing.get("raw_text", "")
        item_price = listing.get("price")
        
        if not item_title or not item_price:
            listing["ai_analysis"] = {"error": "Missing product information"}
            continue
        
        prompt = f"""Analyze this Facebook Marketplace listing for resale profitability:

Title/Description: {item_title}
Price: {item_price}
Full Text: {listing.get('raw_text', 'N/A')}

Provide a brief analysis (2-3 sentences) covering:
1. Estimated market value / typical resale price (be specific with numbers)
2. Profit potential: GOOD DEAL / FAIR / OVERPRICED
3. Key factors (condition concerns, demand, flip difficulty)

Format: Start with verdict (GOOD DEAL/FAIR/OVERPRICED), then explain."""

        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",  # Cost-effective model
                messages=[
                    {"role": "system", "content": "You are an expert at evaluating marketplace listings for resale profit potential. Be practical and concise."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=150,
                temperature=0.7
            )
            
            analysis = response.choices[0].message.content.strip()
            listing["ai_analysis"] = {
                "profitability_assessment": analysis,
                "model": "gpt-4o-mini"
            }
            # Safe display of title
            display_title = (listing.get('title') or item_title or 'Unknown')[:50]
            print(f"[{idx+1}/{len(listings)}] Analyzed: {display_title}...")
            
        except Exception as e:
            listing["ai_analysis"] = {"error": str(e)}
            display_title = (listing.get('title') or item_title or 'Unknown')[:50]
            print(f"[{idx+1}/{len(listings)}] Error analyzing: {display_title} - {str(e)}")
        
        # Small delay to avoid rate limits
        time.sleep(0.5)
    
    return listings

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True, help="Facebook Marketplace search or category URL")
    parser.add_argument("--limit", type=int, default=100, help="Maximum number of listings to collect (default: 100)")
    parser.add_argument("--driver", default=CHROMEDRIVER_PATH, help="Path to chromedriver (optional, will auto-download if not provided)")
    parser.add_argument("--profile", default=None, help="Chrome user-data-dir path to reuse logged-in session")
    parser.add_argument("--analyze", action="store_true", help="Enable AI analysis for profitability assessment")
    parser.add_argument("--api-key", default=None, help="OpenAI API key (or set OPENAI_API_KEY env var)")
    parser.add_argument("--email", default=None, help="Facebook email/phone for auto-login")
    parser.add_argument("--password", default=None, help="Facebook password for auto-login")
    parser.add_argument("--auto-login", action="store_true", help="Use stored credentials for automatic login")
    args = parser.parse_args()

    driver = init_driver(driver_path=args.driver, user_data_dir=args.profile, headless=False)
    try:
        # Auto-login with credentials
        if args.auto_login or (args.email and args.password):
            # Load credentials from environment if not provided as arguments
            import os
            from dotenv import load_dotenv
            load_dotenv()
            email = args.email or os.getenv('FB_EMAIL')
            password = args.password or os.getenv('FB_PASSWORD')
            if email and password:
                auto_login(driver, email, password)
            else:
                print("No credentials provided. Please log in manually.")
                input("Press Enter after logging in: ")
        else:
            print("Open browser window. If not logged in to Facebook, log in now, then press Enter here to continue.")
            input("Press Enter after logging in (or if already logged in): ")
        
        print(f"\nScraping up to {args.limit} listings...")
        listings = fetch_listings(args.url, driver, limit=args.limit)
        
        # AI Analysis
        if args.analyze:
            listings = analyze_profitability_with_ai(listings, api_key=args.api_key)
            out_file = "marketplace_listings_analyzed.json"
        else:
            out_file = "marketplace_listings.json"
        
        with open(out_file, "w", encoding="utf-8") as f:
            json.dump(listings, f, ensure_ascii=False, indent=2)
        
        print(f"\n{'='*60}")
        print(f"✓ Collected {len(listings)} listings -> {out_file}")
        if args.analyze:
            print(f"✓ AI profitability analysis included")
        print(f"{'='*60}")
        
    finally:
        driver.quit()

if __name__ == "__main__":
    main()