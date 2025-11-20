"""
Facebook Marketplace Charlotte Electronics Scraper with AI Profitability Analysis
Scrapes Charlotte electronics listings and analyzes resale potential using OpenAI
"""

import time
import json
import re
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
import pandas as pd
from openai import OpenAI

# Configuration
import os
from dotenv import load_dotenv

load_dotenv()

FACEBOOK_EMAIL = os.getenv('FB_EMAIL')
FACEBOOK_PASSWORD = os.getenv('FB_PASSWORD')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
MARKETPLACE_URL = "https://www.facebook.com/marketplace/charlotte/electronics?exact=false"

# Initialize OpenAI client
client = OpenAI(api_key=OPENAI_API_KEY)


def init_driver():
    """Initialize Chrome WebDriver with options"""
    options = webdriver.ChromeOptions()
    options.add_argument('--start-maximized')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    driver = webdriver.Chrome(options=options)
    driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
    return driver


def login_to_facebook(driver):
    """Login to Facebook"""
    print("Logging into Facebook...")
    driver.get("https://www.facebook.com")
    time.sleep(3)
    
    try:
        # Accept cookies if present
        try:
            cookie_button = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@data-cookiebanner='accept_button']"))
            )
            cookie_button.click()
            time.sleep(2)
        except:
            pass
        
        # Enter email
        email_field = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "email"))
        )
        email_field.send_keys(FACEBOOK_EMAIL)
        time.sleep(1)
        
        # Enter password
        password_field = driver.find_element(By.ID, "pass")
        password_field.send_keys(FACEBOOK_PASSWORD)
        time.sleep(1)
        
        # Click login
        login_button = driver.find_element(By.NAME, "login")
        login_button.click()
        
        print("Waiting for login to complete...")
        time.sleep(8)
        
        # Check if login was successful
        if "login" in driver.current_url.lower():
            print("Login might have failed. Please check credentials.")
            return False
        
        print("Login successful!")
        return True
        
    except Exception as e:
        print(f"Error during login: {e}")
        return False


def scroll_page(driver, scrolls=10):
    """Scroll the page to load more listings"""
    print(f"Scrolling page {scrolls} times to load more listings...")
    last_height = driver.execute_script("return document.body.scrollHeight")
    
    for i in range(scrolls):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(3)
        
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            print("Reached end of page")
            break
        last_height = new_height
        print(f"Scroll {i+1}/{scrolls} completed")


def extract_price(price_text):
    """Extract numeric price from text"""
    if not price_text or price_text.lower() == 'free':
        return 0
    
    # Remove currency symbols and commas
    price_text = re.sub(r'[$,]', '', price_text)
    
    # Extract numbers
    match = re.search(r'(\d+(?:\.\d{2})?)', price_text)
    if match:
        return float(match.group(1))
    return 0


def scrape_charlotte_electronics(driver):
    """Scrape Charlotte electronics listings from Facebook Marketplace"""
    print(f"\nNavigating to: {MARKETPLACE_URL}")
    driver.get(MARKETPLACE_URL)
    time.sleep(5)
    
    # Scroll to load more items
    scroll_page(driver, scrolls=15)
    
    print("\nExtracting listings...")
    listings = []
    
    try:
        # Find all listing elements
        listing_elements = []
        
        try:
            listing_elements = driver.find_elements(By.XPATH, "//a[contains(@href, '/marketplace/item/')]")
        except:
            pass
        
        print(f"Found {len(listing_elements)} potential listing elements")
        
        seen_urls = set()
        
        for element in listing_elements:
            try:
                # Get the link
                link = element.get_attribute('href')
                if not link or link in seen_urls:
                    continue
                seen_urls.add(link)
                
                # Extract title
                title = ""
                try:
                    title_element = element.find_element(By.XPATH, ".//span[contains(@class, 'x1lliihq')]")
                    title = title_element.text.strip()
                except:
                    try:
                        title = element.text.split('\n')[0].strip()
                    except:
                        title = "Unknown"
                
                # Extract price
                price_text = ""
                try:
                    price_element = element.find_element(By.XPATH, ".//span[contains(text(), '$')]")
                    price_text = price_element.text.strip()
                except:
                    try:
                        parent = element.find_element(By.XPATH, "./ancestor::div[contains(@class, 'x9f619')]")
                        price_text = parent.text
                        for line in price_text.split('\n'):
                            if '$' in line:
                                price_text = line.strip()
                                break
                    except:
                        price_text = "$0"
                
                price = extract_price(price_text)
                
                # Only add if we have meaningful data
                if title and title != "Unknown" and price >= 0:
                    listing = {
                        'title': title,
                        'price': price,
                        'price_text': price_text,
                        'url': link,
                        'location': 'Charlotte, NC',
                        'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                    }
                    listings.append(listing)
                    print(f"Found: {title} - ${price}")
                
            except Exception as e:
                continue
        
    except Exception as e:
        print(f"Error extracting listings: {e}")
    
    print(f"\nTotal listings scraped: {len(listings)}")
    return listings


def analyze_with_ai(listing):
    """Analyze a single listing for profitability using OpenAI"""
    try:
        prompt = f"""You are an expert in electronics resale. Analyze this electronics listing for resale profitability.

Item: {listing['title']}
Asking Price: ${listing['price']}
Location: {listing.get('location', 'Charlotte, NC')}

Provide a JSON response with:
1. estimated_resale_value: Estimated resale value on platforms like eBay/Mercari (number)
2. potential_profit: Potential profit after fees and shipping (number)
3. profit_percentage: Profit percentage (number)
4. offer_low: Low offer amount to submit (number)
5. offer_high: High offer amount to submit (number)
6. recommended_offer: Recommended offer amount (number)
7. profitability_score: Score from 1-10 (10 being best investment) (number)
8. analysis: Brief analysis of the deal (string)
9. risk_level: LOW, MEDIUM, or HIGH (string)
10. recommendation: BUY, MAYBE, or PASS (string)

Consider:
- Typical market prices for this electronic item
- Condition (assume used/good if not specified)
- Resale demand and market saturation
- Platform fees (eBay ~13%, shipping costs ~$10-20 for electronics)
- Time to sell
- Risk of defects/returns for electronics
- Local pickup advantage (saves shipping costs)

Return ONLY valid JSON, no other text."""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You are an electronics resale expert. Always respond with valid JSON only."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=500
        )
        
        result_text = response.choices[0].message.content.strip()
        
        # Remove markdown code blocks if present
        if result_text.startswith('```'):
            result_text = re.sub(r'^```json?\s*|\s*```$', '', result_text, flags=re.MULTILINE)
        
        analysis = json.loads(result_text)
        return analysis
        
    except Exception as e:
        print(f"Error analyzing {listing['title']}: {e}")
        return {
            'estimated_resale_value': 0,
            'potential_profit': 0,
            'profit_percentage': 0,
            'offer_low': listing['price'] * 0.7,
            'offer_high': listing['price'] * 0.85,
            'recommended_offer': listing['price'] * 0.75,
            'profitability_score': 0,
            'analysis': 'Error during analysis',
            'risk_level': 'UNKNOWN',
            'recommendation': 'PASS'
        }


def analyze_all_listings(listings):
    """Analyze all listings with AI"""
    print("\n" + "="*60)
    print("Starting AI Profitability Analysis")
    print("="*60)
    
    analyzed_listings = []
    
    for idx, listing in enumerate(listings, 1):
        print(f"\n[{idx}/{len(listings)}] Analyzing: {listing['title'][:50]}...")
        
        analysis = analyze_with_ai(listing)
        
        # Combine listing with analysis
        combined = {**listing, **analysis}
        analyzed_listings.append(combined)
        
        print(f"  Recommendation: {analysis.get('recommendation', 'N/A')}")
        print(f"  Profitability Score: {analysis.get('profitability_score', 0)}/10")
        print(f"  Recommended Offer: ${analysis.get('recommended_offer', 0):.2f}")
        
        # Rate limit - pause between API calls
        time.sleep(1)
    
    return analyzed_listings


def export_to_excel(analyzed_listings, filename=None):
    """Export analyzed listings to Excel"""
    if not filename:
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'charlotte_electronics_analysis_{timestamp}.xlsx'
    
    # Create DataFrame
    df = pd.DataFrame(analyzed_listings)
    
    # Reorder columns for better readability
    column_order = [
        'title',
        'price',
        'recommendation',
        'profitability_score',
        'estimated_resale_value',
        'potential_profit',
        'profit_percentage',
        'recommended_offer',
        'offer_low',
        'offer_high',
        'risk_level',
        'analysis',
        'location',
        'url',
        'price_text',
        'scraped_at'
    ]
    
    # Only include columns that exist
    column_order = [col for col in column_order if col in df.columns]
    df = df[column_order]
    
    # Sort by profitability score (highest first)
    df = df.sort_values('profitability_score', ascending=False)
    
    # Create Excel writer with formatting
    with pd.ExcelWriter(filename, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Charlotte Electronics', index=False)
        
        # Get the worksheet
        worksheet = writer.sheets['Charlotte Electronics']
        
        # Auto-adjust column widths
        for idx, col in enumerate(df.columns, 1):
            max_length = max(
                df[col].astype(str).apply(len).max(),
                len(col)
            )
            worksheet.column_dimensions[chr(64 + idx)].width = min(max_length + 2, 50)
    
    print(f"\n{'='*60}")
    print(f"Excel file created: {filename}")
    print(f"{'='*60}")
    return filename


def main():
    """Main execution function"""
    driver = None
    
    try:
        print("="*60)
        print("Charlotte Electronics Marketplace Scraper with AI Analysis")
        print("="*60)
        
        # Initialize driver
        driver = init_driver()
        
        # Login to Facebook
        if not login_to_facebook(driver):
            print("Failed to login. Exiting...")
            return
        
        # Scrape listings
        listings = scrape_charlotte_electronics(driver)
        
        if not listings:
            print("No listings found. Exiting...")
            return
        
        # Save raw listings
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        raw_filename = f'charlotte_electronics_raw_{timestamp}.json'
        with open(raw_filename, 'w', encoding='utf-8') as f:
            json.dump(listings, f, indent=2, ensure_ascii=False)
        print(f"\nRaw listings saved to: {raw_filename}")
        
        # Analyze with AI
        analyzed_listings = analyze_all_listings(listings)
        
        # Save analyzed listings
        analyzed_filename = f'charlotte_electronics_analyzed_{timestamp}.json'
        with open(analyzed_filename, 'w', encoding='utf-8') as f:
            json.dump(analyzed_listings, f, indent=2, ensure_ascii=False)
        print(f"\nAnalyzed listings saved to: {analyzed_filename}")
        
        # Export to Excel
        excel_file = export_to_excel(analyzed_listings)
        
        # Print summary
        print("\n" + "="*60)
        print("SUMMARY")
        print("="*60)
        print(f"Total listings analyzed: {len(analyzed_listings)}")
        
        buy_recommendations = [l for l in analyzed_listings if l.get('recommendation') == 'BUY']
        maybe_recommendations = [l for l in analyzed_listings if l.get('recommendation') == 'MAYBE']
        
        print(f"BUY recommendations: {len(buy_recommendations)}")
        print(f"MAYBE recommendations: {len(maybe_recommendations)}")
        
        if buy_recommendations:
            print("\nTop 5 BUY Recommendations:")
            sorted_buys = sorted(buy_recommendations, key=lambda x: x.get('profitability_score', 0), reverse=True)[:5]
            for i, listing in enumerate(sorted_buys, 1):
                print(f"\n{i}. {listing['title'][:60]}")
                print(f"   Price: ${listing['price']} | Recommended Offer: ${listing.get('recommended_offer', 0):.2f}")
                print(f"   Score: {listing.get('profitability_score', 0)}/10 | Profit: ${listing.get('potential_profit', 0):.2f}")
        
        print("\n" + "="*60)
        print(f"✓ All data exported to: {excel_file}")
        print("="*60)
        
    except Exception as e:
        print(f"\nError in main execution: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        if driver:
            print("\nClosing browser...")
            time.sleep(2)
            driver.quit()
        print("Script completed!")


if __name__ == "__main__":
    main()
