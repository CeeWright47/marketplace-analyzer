from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.edge.options import Options
from selenium.webdriver.edge.service import Service
from webdriver_manager.microsoft import EdgeChromiumDriverManager
from bs4 import BeautifulSoup
import pandas as pd
import json
from datetime import datetime
import time
import re
import base64
from pathlib import Path
import os

# For AI vision analysis - you'll need to install: pip install openai pillow
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    print("Warning: OpenAI not installed. Install with: pip install openai")

from PIL import Image
import io

def scrape_offerup_with_screenshots(url, num_screenshots=3):
    """Scrape OfferUp by taking screenshots and using AI vision to analyze"""
    edge_options = Options()
    edge_options.add_argument('--headless')  # Run in background
    edge_options.add_argument('--disable-blink-features=AutomationControlled')
    edge_options.add_argument('--disable-gpu')
    edge_options.add_argument('--window-size=1920,1080')
    edge_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0')
    edge_options.add_experimental_option('excludeSwitches', ['enable-logging'])
    edge_options.page_load_strategy = 'normal'
    
    driver = None
    screenshots = []
    
    try:
        # Initialize WebDriver
        print("Initializing Edge WebDriver...")
        try:
            driver = webdriver.Edge(options=edge_options)
        except Exception as e:
            print(f"Trying webdriver-manager... ({e})")
            service = Service(EdgeChromiumDriverManager().install())
            driver = webdriver.Edge(service=service, options=edge_options)
        
        print(f"Loading URL: {url}")
        driver.set_page_load_timeout(30)
        driver.get(url)
        
        # Wait for page to load
        print("Waiting for page to load...")
        time.sleep(5)
        
        # Create screenshots directory
        screenshot_dir = Path("screenshots")
        screenshot_dir.mkdir(exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Take screenshots while scrolling
        print(f"Taking {num_screenshots} screenshots...")
        for i in range(num_screenshots):
            # Take screenshot
            screenshot_path = screenshot_dir / f"offerup_page_{timestamp}_{i+1}.png"
            driver.save_screenshot(str(screenshot_path))
            screenshots.append(str(screenshot_path))
            print(f"  Screenshot {i+1}/{num_screenshots} saved: {screenshot_path.name}")
            
            # Scroll down for next screenshot
            if i < num_screenshots - 1:
                driver.execute_script("window.scrollBy(0, 800);")
                time.sleep(2)
        
        return screenshots
        
    except Exception as e:
        print(f"Screenshot error: {e}")
        return screenshots
    finally:
        if driver:
            driver.quit()


def analyze_screenshot_with_ai(screenshot_path, api_key=None):
    """Use OpenAI Vision API to analyze screenshot and extract listing data"""
    
    if not OPENAI_AVAILABLE:
        print("OpenAI library not available. Install with: pip install openai")
        return []
    
    if not api_key:
        # Try to get from environment variable
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            print("No OpenAI API key provided. Set OPENAI_API_KEY environment variable or pass api_key parameter.")
            return []
    
    try:
        # Read and encode image
        with open(screenshot_path, 'rb') as img_file:
            img_data = base64.b64encode(img_file.read()).decode('utf-8')
        
        client = OpenAI(api_key=api_key)
        
        prompt = """Analyze this OfferUp marketplace screenshot and extract ALL visible listings.
For each item, provide:
1. Title/Name of the item
2. Price (as a number, or 0 if not visible)
3. Condition (new, like new, good, fair, used, or unknown)
4. Any other relevant details

Format your response as a JSON array like this:
[
  {"title": "Item Name", "price": 50.00, "condition": "good", "details": "any notes"},
  {"title": "Another Item", "price": 25.00, "condition": "like new", "details": ""}
]

Only return the JSON array, nothing else."""

        response = client.chat.completions.create(
            model="gpt-4o",  # or "gpt-4-vision-preview"
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{img_data}"
                            }
                        }
                    ]
                }
            ],
            max_tokens=2000
        )
        
        # Parse response
        content = response.choices[0].message.content.strip()
        
        # Extract JSON from response (in case there's markdown formatting)
        if '```json' in content:
            content = content.split('```json')[1].split('```')[0].strip()
        elif '```' in content:
            content = content.split('```')[1].split('```')[0].strip()
        
        listings = json.loads(content)
        print(f"  Extracted {len(listings)} listings from screenshot")
        return listings
        
    except Exception as e:
        print(f"AI analysis error: {e}")
        return []
    """Scrape OfferUp listings using Selenium"""
    edge_options = Options()
    edge_options.add_argument('--headless')  # Run in background
    edge_options.add_argument('--disable-blink-features=AutomationControlled')
    edge_options.add_argument('--disable-gpu')
    edge_options.add_argument('--window-size=1920,1080')
    edge_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0')
    edge_options.add_experimental_option('excludeSwitches', ['enable-logging'])
    edge_options.page_load_strategy = 'normal'
    
    driver = None
    try:
        # Try to use Edge without webdriver-manager first
        print("Initializing Edge WebDriver...")
        try:
            driver = webdriver.Edge(options=edge_options)
        except Exception as e:
            print(f"Trying webdriver-manager... ({e})")
            # Fallback to webdriver-manager
            service = Service(EdgeChromiumDriverManager().install())
            driver = webdriver.Edge(service=service, options=edge_options)
        
        print(f"Loading URL: {url}")
        driver.set_page_load_timeout(30)
        driver.get(url)
        
        # Wait for listings to load
        print("Waiting for page to load...")
        time.sleep(5)  # Give time for JavaScript to load
        
        # Scroll to load more items
        last_height = driver.execute_script("return document.body.scrollHeight")
        scroll_attempts = 0
        max_scrolls = 3
        
        while scroll_attempts < max_scrolls:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(2)
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
            scroll_attempts += 1
        
        # Get page source and parse with BeautifulSoup
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        listings = []
        
        # Try multiple possible selectors for OfferUp listings
        # OfferUp structure may vary, these are common patterns
        selectors = [
            {'tag': 'a', 'attrs': {'data-testid': re.compile('.*listing.*', re.I)}},
            {'tag': 'div', 'attrs': {'class': re.compile('.*listing.*|.*item.*|.*product.*', re.I)}},
            {'tag': 'article', 'attrs': {}},
        ]
        
        items = []
        for selector in selectors:
            found = soup.find_all(selector['tag'], attrs=selector['attrs'], limit=num_listings)
            if found:
                items = found
                print(f"Found {len(items)} items using selector: {selector}")
                break
        
        if not items:
            # Try finding any links with price indicators
            items = soup.find_all('a', href=re.compile('/item/'))[:num_listings]
            print(f"Found {len(items)} items by looking for item links")
        
        for item in items[:num_listings]:
            try:
                # Extract title
                title_elem = (item.find('h2') or item.find('h3') or 
                             item.find('span', class_=re.compile('title|name', re.I)) or
                             item.find(attrs={'data-testid': re.compile('title', re.I)}))
                title = title_elem.text.strip() if title_elem else 'N/A'
                
                # Extract price
                price = extract_price(item)
                
                # Extract condition
                condition = extract_condition(item)
                
                # Extract URL
                item_url = extract_url(item, url)
                
                if title != 'N/A' or price > 0:
                    listing = {
                        'title': title,
                        'price': price,
                        'condition': condition,
                        'url': item_url,
                    }
                    listings.append(listing)
                    
            except Exception as e:
                print(f"Error parsing item: {e}")
                continue
        
        return listings
        
    except Exception as e:
        print(f"Scraping error: {e}")
        return []
    finally:
        if driver:
            driver.quit()

def extract_price(item):
    """Extract price from listing"""
    # Try multiple methods to find price
    price_patterns = [
        r'\$\s*(\d+(?:,\d{3})*(?:\.\d{2})?)',
        r'(\d+(?:,\d{3})*(?:\.\d{2})?)\s*\$',
    ]
    
    text = item.get_text()
    for pattern in price_patterns:
        match = re.search(pattern, text)
        if match:
            price_str = match.group(1).replace(',', '')
            try:
                return float(price_str)
            except ValueError:
                continue
    
    # Try finding price element by common class/attribute names
    price_elem = (item.find(attrs={'data-testid': re.compile('price', re.I)}) or
                  item.find(class_=re.compile('price', re.I)))
    if price_elem:
        price_text = price_elem.get_text()
        match = re.search(r'\d+(?:,\d{3})*(?:\.\d{2})?', price_text)
        if match:
            try:
                return float(match.group().replace(',', ''))
            except ValueError:
                pass
    
    return 0

def extract_condition(item):
    """Extract condition"""
    condition_keywords = ['new', 'like new', 'good', 'fair', 'used']
    text = item.get_text().lower()
    for cond in condition_keywords:
        if cond in text:
            return cond
    return 'unknown'

def extract_url(item, base_url):
    """Extract listing URL"""
    link = item if item.name == 'a' else item.find('a', href=True)
    if link and link.get('href'):
        href = link['href']
        if href.startswith('http'):
            return href
        elif href.startswith('/'):
            return 'https://offerup.com' + href
        else:
            return 'https://offerup.com/' + href
    return ''

def analyze_profitability(listing):
    """Use AI-like heuristics to determine profitability"""
    current_price = listing['price']
    condition = listing['condition']
    
    # Profit estimation logic
    if current_price == 0:
        return None
    
    # Condition multipliers for resale
    condition_multipliers = {
        'new': 1.5,
        'like new': 1.4,
        'good': 1.3,
        'fair': 1.2,
        'used': 1.15,
        'unknown': 1.1
    }
    
    multiplier = condition_multipliers.get(condition, 1.1)
    estimated_resale = current_price * multiplier
    
    # Suggested offer (80-85% of current price)
    suggested_offer = current_price * 0.82
    
    # Calculate profit margin
    profit = estimated_resale - current_price
    profit_margin = (profit / current_price) * 100 if current_price > 0 else 0
    
    return {
        'current_price': current_price,
        'suggested_offer': round(suggested_offer, 2),
        'estimated_resale': round(estimated_resale, 2),
        'estimated_profit': round(profit, 2),
        'profit_margin_percent': round(profit_margin, 2),
        'profitability_score': round(profit_margin * (1 if current_price < 100 else 0.8), 2)
    }

def main():
    url = "https://offerup.com/explore/k/1?DISTANCE=20"
    
    # Choose method: 'screenshot' or 'traditional'
    use_ai_vision = True  # Set to True to use AI screenshot analysis
    
    if use_ai_vision:
        print("=== Using AI Vision Screenshot Method ===")
        print("Scraping OfferUp listings with screenshots...")
        
        # Take screenshots
        screenshots = scrape_offerup_with_screenshots(url, num_screenshots=3)
        
        if not screenshots:
            print("No screenshots captured.")
            use_ai_vision = False
        else:
            # Ask for API key if needed
            api_key = os.getenv('OPENAI_API_KEY')
            if not api_key:
                print("\n⚠️  OpenAI API key not found in environment variables.")
                print("You can:")
                print("  1. Set OPENAI_API_KEY environment variable")
                print("  2. Edit the script and add your API key directly")
                print("\nFor now, screenshots are saved but not analyzed.")
                print(f"Screenshots saved in: screenshots/")
                use_ai_vision = False
            else:
                # Analyze screenshots with AI
                all_listings = []
                print(f"\nAnalyzing {len(screenshots)} screenshots with AI...")
                
                for i, screenshot_path in enumerate(screenshots, 1):
                    print(f"\nAnalyzing screenshot {i}/{len(screenshots)}...")
                    listings_from_screenshot = analyze_screenshot_with_ai(screenshot_path, api_key)
                    all_listings.extend(listings_from_screenshot)
                
                # Convert AI results to our listing format
                listings = []
                for item in all_listings:
                    listings.append({
                        'title': item.get('title', 'N/A'),
                        'price': item.get('price', 0),
                        'condition': item.get('condition', 'unknown'),
                        'url': ''  # Screenshots don't capture URLs
                    })
    
    if not use_ai_vision:
        # Fallback to traditional scraping (won't work well with OfferUp)
        print("Using traditional scraping method...")
        listings = []
        # Could call old scrape_offerup here if it existed
    
    if not listings:
        print("Warning: No listings found.")
        # Create empty dataframe to avoid errors
        df = pd.DataFrame(columns=['Title', 'Current Price', 'Condition', 'Suggested Offer', 
                                  'Estimated Resale', 'Estimated Profit', 'Profit Margin %', 
                                  'Profitability Score', 'URL'])
    else:
        print(f"\nAnalyzing {len(listings)} listings for profitability...")
        analyzed_data = []
        
        for listing in listings:
            analysis = analyze_profitability(listing)
            if analysis:
                analyzed_data.append({
                    'Title': listing['title'],
                    'Current Price': analysis['current_price'],
                    'Condition': listing['condition'],
                    'Suggested Offer': analysis['suggested_offer'],
                    'Estimated Resale': analysis['estimated_resale'],
                    'Estimated Profit': analysis['estimated_profit'],
                    'Profit Margin %': analysis['profit_margin_percent'],
                    'Profitability Score': analysis['profitability_score'],
                    'URL': listing.get('url', '')
                })
        
        # Sort by profitability score (descending)
        analyzed_data.sort(key=lambda x: x['Profitability Score'], reverse=True)
        
        # Create DataFrame
        df = pd.DataFrame(analyzed_data)
    
    # Export to Excel
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_filename = f"offerup_profitable_listings_{timestamp}.xlsx"
    
    df.to_excel(excel_filename, index=False, sheet_name='Profitable Items')
    
    # Also save as JSON
    json_filename = f"offerup_listings_{timestamp}.json"
    analyzed_data_for_json = df.to_dict('records') if not df.empty else []
    with open(json_filename, 'w') as f:
        json.dump(analyzed_data_for_json, f, indent=2)
    
    print(f"\n✓ Excel file saved: {excel_filename}")
    print(f"✓ JSON file saved: {json_filename}")
    
    if not df.empty:
        print(f"\nTop 5 Most Profitable Items:")
        print(df.head()[['Title', 'Current Price', 'Estimated Profit', 'Profit Margin %']])
    else:
        print("\nNo items to display.")

if __name__ == "__main__":
    main()