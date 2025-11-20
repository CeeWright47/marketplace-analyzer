"""
Facebook Marketplace Scraper - GUI Application
Features:
- User-friendly interface to input marketplace URLs
- Filters out trade-only postings
- Downloads product images
- AI analysis with enhanced data
- Excel export with images embedded
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
import time
import json
import re
import os
from urllib.parse import unquote
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
import pandas as pd
from openai import OpenAI
import requests
from io import BytesIO
from PIL import Image
from openpyxl import load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter

class MarketplaceScraper:
    def __init__(self):
        self.driver = None
        self.listings = []
        self.analyzed_listings = []
    
    def dismiss_popups(self):
        """Dismiss any popups that might interfere with scraping"""
        try:
            # Try to close notification popup
            self.driver.execute_script("""
                var buttons = document.querySelectorAll('div[role="dialog"] button, div[aria-label*="Not Now"], div[aria-label*="Save"] button');
                buttons.forEach(function(button) {
                    if (button.textContent.includes('Not Now') || button.textContent.includes('Not now')) {
                        button.click();
                    }
                });
            """)
        except:
            pass
        
    def init_driver(self):
        """Initialize Chrome WebDriver"""
        options = webdriver.ChromeOptions()
        options.add_argument('--start-maximized')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--disable-notifications')  # Disable notification popups
        options.add_argument('--disable-save-password-bubble')  # Disable save password prompt
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # Disable save password prompt
        prefs = {
            'credentials_enable_service': False,
            'profile.password_manager_enabled': False
        }
        options.add_experimental_option('prefs', prefs)
        
        self.driver = webdriver.Chrome(options=options)
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
    def login_to_facebook(self, email, password, log_callback):
        """Login to Facebook"""
        log_callback("Logging into Facebook...")
        self.driver.get("https://www.facebook.com")
        time.sleep(3)
        
        try:
            # Accept cookies if present
            try:
                cookie_button = WebDriverWait(self.driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[@data-cookiebanner='accept_button']"))
                )
                cookie_button.click()
                time.sleep(2)
            except:
                pass
            
            # Enter credentials
            email_field = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.ID, "email"))
            )
            email_field.send_keys(email)
            time.sleep(1)
            
            password_field = self.driver.find_element(By.ID, "pass")
            password_field.send_keys(password)
            time.sleep(1)
            
            login_button = self.driver.find_element(By.NAME, "login")
            login_button.click()
            
            log_callback("Waiting for login to complete...")
            time.sleep(8)
            
            # Dismiss save password popup
            self.dismiss_popups()
            time.sleep(2)
            
            if "login" in self.driver.current_url.lower():
                log_callback("Login failed. Please check credentials.")
                return False
            
            log_callback("Login successful!")
            return True
            
        except Exception as e:
            log_callback(f"Error during login: {e}")
            return False
    
    def scroll_page(self, scrolls, log_callback):
        """Scroll the page to load more listings"""
        log_callback(f"Scrolling page {scrolls} times to load listings...")
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        
        for i in range(scrolls):
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(5)  # Increased wait time to let content load
            
            # Dismiss popups every few scrolls
            if i % 3 == 0:
                self.dismiss_popups()
            
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                log_callback(f"No new content after scroll {i+1}, waiting longer...")
                time.sleep(3)  # Wait a bit more
                # Try one more time
                new_height = self.driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    log_callback("Reached end of page")
                    break
            last_height = new_height
            log_callback(f"Scroll {i+1}/{scrolls} completed")
    
    def extract_price(self, price_text):
        """Extract numeric price from text"""
        if not price_text or price_text.lower() == 'free':
            return 0
        
        price_text = re.sub(r'[$,]', '', price_text)
        match = re.search(r'(\d+(?:\.\d{2})?)', price_text)
        if match:
            return float(match.group(1))
        return 0
    
    def is_trade_only(self, text):
        """Check if listing is trade-only"""
        trade_keywords = [
            'trade only', 'trades only', 'trade for', 'looking to trade',
            'no cash', 'must trade', 'trade preferred', 'trades preferred',
            'will trade', 'want to trade', 'interested in trades'
        ]
        
        text_lower = text.lower()
        return any(keyword in text_lower for keyword in trade_keywords)
    
    def download_image(self, img_url, listing_id):
        """Download product image"""
        try:
            if not img_url or img_url == 'N/A':
                return None
            
            response = requests.get(img_url, timeout=10)
            if response.status_code == 200:
                img = Image.open(BytesIO(response.content))
                
                # Create images directory if it doesn't exist
                os.makedirs('listing_images', exist_ok=True)
                
                # Save image
                img_path = f'listing_images/{listing_id}.jpg'
                img.save(img_path, 'JPEG')
                return img_path
        except Exception as e:
            print(f"Error downloading image: {e}")
        return None
    
    def scrape_marketplace(self, url, scrolls, log_callback, city=None, state=None):
        """Scrape marketplace listings with proper navigation flow"""
        
        # Step 1: Navigate to marketplace with city
        if city:
            city_slug = city.lower().replace(' ', '-')
            marketplace_url = f"https://www.facebook.com/marketplace/{city_slug}"
            log_callback(f"Step 1: Navigating to {marketplace_url}...")
            self.driver.get(marketplace_url)
            time.sleep(5)
        else:
            log_callback("Step 1: Navigating to Facebook Marketplace...")
            self.driver.get("https://www.facebook.com/marketplace")
            time.sleep(5)
        
        # Dismiss any popups
        log_callback("Dismissing popups...")
        self.dismiss_popups()
        time.sleep(2)
        
        # Extract category and keywords from original URL
        category = None
        keywords = None
        
        if '/category/' in url:
            # Extract category from URL
            category_match = re.search(r'/category/([^?/]+)', url)
            if category_match:
                category = category_match.group(1)
        
        if 'query=' in url:
            # Extract keywords
            keyword_match = re.search(r'query=([^&]+)', url)
            if keyword_match:
                keywords = unquote(keyword_match.group(1))
        
        # Step 2: Search for keyword OR category (keyword takes priority)
        search_term = keywords if keywords else category
        
        if search_term:
            log_callback(f"Step 2: Searching for '{search_term}'...")
            try:
                # Find search box
                search_box = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//input[@placeholder='Search Marketplace' or @aria-label='Search Marketplace']"))
                )
                search_box.clear()
                search_box.send_keys(search_term)
                search_box.send_keys(Keys.RETURN)
                time.sleep(5)
                log_callback(f"Search completed for: {search_term}")
            except Exception as e:
                log_callback(f"Could not find search box: {e}")
        else:
            log_callback("Step 2: No search term provided, showing all marketplace items")
        
        # Final URL check
        current_url = self.driver.current_url
        log_callback(f"Final URL before scraping: {current_url}")
        
        # Dismiss any remaining popups
        self.dismiss_popups()
        time.sleep(2)
        
        # Step 3: Start scrolling and scraping
        log_callback("Step 3: Starting page scroll and scrape...")
        time.sleep(3)
        
        # Scroll to load items
        self.scroll_page(scrolls, log_callback)
        
        log_callback("Extracting listings...")
        listings = []
        
        try:
            listing_elements = self.driver.find_elements(By.XPATH, "//a[contains(@href, '/marketplace/item/')]")
            log_callback(f"Found {len(listing_elements)} potential listings")
            
            seen_urls = set()
            
            for element in listing_elements:
                try:
                    link = element.get_attribute('href')
                    if not link or link in seen_urls:
                        continue
                    seen_urls.add(link)
                    
                    # Extract listing ID
                    listing_id = re.search(r'/item/(\d+)', link)
                    listing_id = listing_id.group(1) if listing_id else str(hash(link))
                    
                    # Extract title - try multiple methods
                    title = ""
                    try:
                        # Method 1: Look for span with specific classes (most reliable)
                        title_element = element.find_element(By.XPATH, ".//span[contains(@class, 'x1lliihq') and contains(@class, 'x6ikm8r')]")
                        title = title_element.text.strip()
                    except:
                        try:
                            # Method 2: Get all text and filter out price/location
                            all_text = element.text.split('\n')
                            for line in all_text:
                                # Skip lines that are just prices, "Just listed", or locations
                                if line and not line.startswith('$') and 'Just listed' not in line and len(line) > 3:
                                    # Skip if it's just a number or price format
                                    if not re.match(r'^\$?[\d,]+(\.\d{2})?$', line.strip()):
                                        title = line.strip()
                                        break
                        except:
                            pass
                    
                    # If still no title, try getting from aria-label
                    if not title or title == "Unknown":
                        try:
                            aria_label = element.get_attribute('aria-label')
                            if aria_label:
                                title = aria_label.split(' for $')[0].strip()  # Remove price from aria-label
                        except:
                            pass
                    
                    if not title:
                        title = "Unknown"
                    
                    # Extract price - be more specific
                    price_text = ""
                    try:
                        # Look specifically for price span
                        price_element = element.find_element(By.XPATH, ".//span[contains(text(), '$') and (contains(@class, 'x193iq5w') or contains(@class, 'xeuugli'))]")
                        price_text = price_element.text.strip()
                    except:
                        try:
                            # Fallback: find any text with $ that looks like a price
                            all_text = element.text.split('\n')
                            for line in all_text:
                                if '$' in line and re.match(r'^\$[\d,]+(\.\d{2})?$', line.strip()):
                                    price_text = line.strip()
                                    break
                        except:
                            pass
                    
                    if not price_text:
                        price_text = "$0"
                    
                    # Extract image URL
                    img_url = "N/A"
                    try:
                        img_element = element.find_element(By.TAG_NAME, "img")
                        img_url = img_element.get_attribute('src')
                    except:
                        pass
                    
                    # Get all text for trade detection
                    full_text = element.text
                    
                    # Check if trade only
                    if self.is_trade_only(full_text):
                        log_callback(f"Filtered out (trade only): {title}")
                        continue
                    
                    price = self.extract_price(price_text)
                    
                    # Filter out $1 listings (placeholder/spam posts)
                    if price_text.strip() in ["$1", "$ 1", "$1.00", "$ 1.00"] or price == 1.0:
                        log_callback(f"Filtered out ($1 listing): {title}")
                        continue
                    
                    # Validate we have good data
                    if not title or title == "Unknown" or len(title) < 3:
                        continue
                    
                    # Skip if title is actually a price
                    if re.match(r'^\$?[\d,]+(\.\d{2})?$', title.strip()):
                        continue
                    
                    if title and title != "Unknown" and price >= 0:
                        listing = {
                            'listing_id': listing_id,
                            'title': title,
                            'price': price,
                            'price_text': price_text,
                            'url': link,
                            'image_url': img_url,
                            'image_path': None,
                            'scraped_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                        }
                        listings.append(listing)
                        log_callback(f"Found: {title} - ${price}")
                
                except Exception as e:
                    continue
            
        except Exception as e:
            log_callback(f"Error extracting listings: {e}")
        
        log_callback(f"Total valid listings scraped: {len(listings)}")
        self.listings = listings
        return listings
    
    def download_all_images(self, log_callback):
        """Download images for all listings"""
        log_callback("Downloading product images...")
        for idx, listing in enumerate(self.listings, 1):
            log_callback(f"Downloading image {idx}/{len(self.listings)}")
            img_path = self.download_image(listing['image_url'], listing['listing_id'])
            listing['image_path'] = img_path
            time.sleep(0.5)
    
    def analyze_with_ai(self, listing, api_key, category):
        """Analyze a single listing with AI"""
        try:
            client = OpenAI(api_key=api_key)
            
            prompt = f"""You are an expert in {category} resale. Analyze this listing for resale profitability.

Item Title: {listing['title']}
Asking Price: ${listing['price']}

Provide a JSON response with:
1. item_name: Clean, descriptive name of the item (string)
2. estimated_resale_value: Estimated resale value (number)
3. potential_profit: Potential profit after fees and costs (number)
4. profit_percentage: Profit percentage (number)
5. offer_low: Low offer amount (number)
6. offer_high: High offer amount (number)
7. recommended_offer: Best offer amount (number)
8. profitability_score: Score from 1-10 (number)
9. analysis: Brief analysis (string)
10. risk_level: LOW, MEDIUM, or HIGH (string)
11. recommendation: BUY, MAYBE, or PASS (string)

Consider platform fees, shipping, condition, market demand, and typical prices.
Return ONLY valid JSON."""

            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a resale expert. Always respond with valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=500
            )
            
            result_text = response.choices[0].message.content.strip()
            
            if result_text.startswith('```'):
                result_text = re.sub(r'^```json?\s*|\s*```$', '', result_text, flags=re.MULTILINE)
            
            return json.loads(result_text)
            
        except Exception as e:
            return {
                'item_name': listing['title'],
                'estimated_resale_value': 0,
                'potential_profit': 0,
                'profit_percentage': 0,
                'offer_low': listing['price'] * 0.7,
                'offer_high': listing['price'] * 0.85,
                'recommended_offer': listing['price'] * 0.75,
                'profitability_score': 0,
                'analysis': f'Error during analysis: {e}',
                'risk_level': 'UNKNOWN',
                'recommendation': 'PASS'
            }
    
    def analyze_all_listings(self, api_key, category, log_callback):
        """Analyze all listings with AI"""
        log_callback("Starting AI Profitability Analysis...")
        analyzed = []
        
        for idx, listing in enumerate(self.listings, 1):
            log_callback(f"[{idx}/{len(self.listings)}] Analyzing: {listing['title'][:40]}...")
            
            analysis = self.analyze_with_ai(listing, api_key, category)
            combined = {**listing, **analysis}
            analyzed.append(combined)
            
            potential_profit = analysis.get('potential_profit', 0)
            log_callback(f"  → {analysis.get('recommendation', 'N/A')} (Score: {analysis.get('profitability_score', 0)}/10, Profit: ${potential_profit:.2f})")
            time.sleep(1)
        
        self.analyzed_listings = analyzed
        return analyzed
    
    def export_to_excel(self, filename, log_callback):
        """Export to Excel with embedded images"""
        log_callback("Creating Excel file with images...")
        
        df = pd.DataFrame(self.analyzed_listings)
        
        column_order = [
            'item_name', 'title', 'price', 'recommendation', 'profitability_score',
            'estimated_resale_value', 'potential_profit', 'profit_percentage',
            'recommended_offer', 'offer_low', 'offer_high', 'risk_level',
            'analysis', 'url', 'image_path', 'scraped_at'
        ]
        
        column_order = [col for col in column_order if col in df.columns]
        df = df[column_order]
        df = df.sort_values('profitability_score', ascending=False)
        
        # Write to Excel
        with pd.ExcelWriter(filename, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Analysis', index=False)
        
        # Add images
        log_callback("Embedding product images in Excel...")
        wb = load_workbook(filename)
        ws = wb['Analysis']
        
        # Add Image column header
        img_col = len(column_order) + 1
        ws.cell(row=1, column=img_col, value='Product Image')
        
        # Set column width for images
        ws.column_dimensions[get_column_letter(img_col)].width = 15
        
        for idx, listing in enumerate(self.analyzed_listings, 2):
            if listing.get('image_path') and os.path.exists(listing['image_path']):
                try:
                    img = XLImage(listing['image_path'])
                    # Resize image
                    img.width = 100
                    img.height = 100
                    
                    # Set row height
                    ws.row_dimensions[idx].height = 75
                    
                    # Add image
                    cell = f'{get_column_letter(img_col)}{idx}'
                    ws.add_image(img, cell)
                except Exception as e:
                    log_callback(f"Could not embed image for row {idx}: {e}")
        
        wb.save(filename)
        log_callback(f"Excel file created: {filename}")
        return filename
    
    def cleanup(self):
        """Close browser"""
        if self.driver:
            self.driver.quit()


class ScraperGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Facebook Marketplace Scraper Pro")
        self.root.geometry("800x700")
        self.root.configure(bg='#f0f0f0')
        
        self.scraper = MarketplaceScraper()
        self.is_running = False
        
        self.create_widgets()
    
    def create_widgets(self):
        # Title
        title = tk.Label(self.root, text="Facebook Marketplace Scraper Pro", 
                        font=("Arial", 18, "bold"), bg='#f0f0f0', fg='#333')
        title.pack(pady=10)
        
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Login credentials
        cred_frame = ttk.LabelFrame(main_frame, text="Facebook Login", padding="10")
        cred_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(cred_frame, text="Email/Phone:").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.email_entry = ttk.Entry(cred_frame, width=40)
        self.email_entry.grid(row=0, column=1, padx=5, pady=2)
        # Load from environment if available
        import os
        from dotenv import load_dotenv
        load_dotenv()
        if os.getenv('FB_EMAIL'):
            self.email_entry.insert(0, os.getenv('FB_EMAIL'))
        
        ttk.Label(cred_frame, text="Password:").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.password_entry = ttk.Entry(cred_frame, width=40, show="*")
        self.password_entry.grid(row=1, column=1, padx=5, pady=2)
        if os.getenv('FB_PASSWORD'):
            self.password_entry.insert(0, os.getenv('FB_PASSWORD'))
        
        # API Key
        api_frame = ttk.LabelFrame(main_frame, text="OpenAI API Key", padding="10")
        api_frame.pack(fill=tk.X, pady=5)
        
        self.api_entry = ttk.Entry(api_frame, width=70)
        self.api_entry.pack(fill=tk.X)
        if os.getenv('OPENAI_API_KEY'):
            self.api_entry.insert(0, os.getenv('OPENAI_API_KEY'))
        
        # Marketplace URL
        url_frame = ttk.LabelFrame(main_frame, text="Marketplace URL", padding="10")
        url_frame.pack(fill=tk.X, pady=5)
        
        self.url_entry = ttk.Entry(url_frame, width=70)
        self.url_entry.pack(fill=tk.X, pady=2)
        self.url_entry.insert(0, "https://www.facebook.com/marketplace/category/electronics")
        
        ttk.Label(url_frame, text="Examples: /category/cameras, /category/vehicles, /charlotte/electronics", 
                 font=("Arial", 8), foreground="gray").pack()
        
        # Settings
        settings_frame = ttk.LabelFrame(main_frame, text="Scraping Settings", padding="10")
        settings_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(settings_frame, text="Scroll Count:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self.scrolls_var = tk.IntVar(value=10)
        ttk.Spinbox(settings_frame, from_=5, to=30, textvariable=self.scrolls_var, width=10).grid(row=0, column=1, sticky=tk.W)
        
        ttk.Label(settings_frame, text="Category:").grid(row=0, column=2, sticky=tk.W, padx=20)
        self.category_var = tk.StringVar(value="electronics")
        category_combo = ttk.Combobox(settings_frame, textvariable=self.category_var, width=15,
                                     values=["electronics", "cameras", "vehicles", "furniture", "clothing"])
        category_combo.grid(row=0, column=3, sticky=tk.W)
        
        # Action buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        self.start_btn = ttk.Button(button_frame, text="▶ Start Scraping", command=self.start_scraping)
        self.start_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = ttk.Button(button_frame, text="⬛ Stop", command=self.stop_scraping, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(button_frame, text="Clear Log", command=self.clear_log).pack(side=tk.LEFT, padx=5)
        
        # Progress
        self.progress = ttk.Progressbar(main_frame, mode='indeterminate')
        self.progress.pack(fill=tk.X, pady=5)
        
        # Log area
        log_frame = ttk.LabelFrame(main_frame, text="Activity Log", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=5)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, wrap=tk.WORD, 
                                                  bg='#1e1e1e', fg='#00ff00', 
                                                  font=("Consolas", 9))
        self.log_text.pack(fill=tk.BOTH, expand=True)
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)
    
    def log(self, message):
        """Add message to log"""
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()
    
    def clear_log(self):
        """Clear log"""
        self.log_text.delete(1.0, tk.END)
    
    def start_scraping(self):
        """Start the scraping process"""
        if self.is_running:
            return
        
        # Validate inputs
        if not self.email_entry.get() or not self.password_entry.get():
            messagebox.showerror("Error", "Please enter Facebook credentials")
            return
        
        if not self.api_entry.get():
            messagebox.showerror("Error", "Please enter OpenAI API Key")
            return
        
        if not self.url_entry.get():
            messagebox.showerror("Error", "Please enter Marketplace URL")
            return
        
        self.is_running = True
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.progress.start()
        
        # Run in thread
        thread = threading.Thread(target=self.run_scraper)
        thread.daemon = True
        thread.start()
    
    def stop_scraping(self):
        """Stop scraping"""
        self.is_running = False
        self.scraper.cleanup()
        self.progress.stop()
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.log("Scraping stopped by user")
        self.status_var.set("Stopped")
    
    def run_scraper(self):
        """Main scraping workflow"""
        try:
            self.status_var.set("Initializing...")
            self.log("="*60)
            self.log("Starting Facebook Marketplace Scraper")
            self.log("="*60)
            
            # Initialize driver
            self.log("Initializing Chrome browser...")
            self.scraper.init_driver()
            
            # Login
            if not self.scraper.login_to_facebook(self.email_entry.get(), 
                                                  self.password_entry.get(), 
                                                  self.log):
                raise Exception("Login failed")
            
            # Scrape
            self.status_var.set("Scraping listings...")
            listings = self.scraper.scrape_marketplace(self.url_entry.get(),
                                                       self.scrolls_var.get(),
                                                       self.log)
            
            if not listings:
                raise Exception("No listings found")
            
            # Download images
            self.status_var.set("Downloading images...")
            self.scraper.download_all_images(self.log)
            
            # Analyze
            self.status_var.set("AI Analysis in progress...")
            self.scraper.analyze_all_listings(self.api_entry.get(),
                                             self.category_var.get(),
                                             self.log)
            
            # Export
            self.status_var.set("Creating Excel file...")
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'marketplace_analysis_{timestamp}.xlsx'
            self.scraper.export_to_excel(filename, self.log)
            
            # Summary
            self.log("="*60)
            self.log("COMPLETED SUCCESSFULLY!")
            self.log("="*60)
            buy_count = sum(1 for l in self.scraper.analyzed_listings if l.get('recommendation') == 'BUY')
            maybe_count = sum(1 for l in self.scraper.analyzed_listings if l.get('recommendation') == 'MAYBE')
            
            self.log(f"Total analyzed: {len(self.scraper.analyzed_listings)}")
            self.log(f"BUY recommendations: {buy_count}")
            self.log(f"MAYBE recommendations: {maybe_count}")
            self.log(f"Excel file: {filename}")
            
            self.status_var.set(f"Complete! File: {filename}")
            
            messagebox.showinfo("Success", f"Scraping complete!\n\nFile saved: {filename}\n\nBUY: {buy_count} | MAYBE: {maybe_count}")
            
        except Exception as e:
            self.log(f"ERROR: {e}")
            self.status_var.set("Error occurred")
            messagebox.showerror("Error", str(e))
        
        finally:
            self.scraper.cleanup()
            self.progress.stop()
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
            self.is_running = False


def main():
    root = tk.Tk()
    app = ScraperGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
