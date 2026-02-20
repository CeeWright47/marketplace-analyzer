"""
Facebook Marketplace Scraper - Playwright Implementation (Improved)

Fixes vs previous version:
- Scroll stopping based on ITEM COUNT growth, not scrollHeight (Marketplace is virtualized)
- Extract title/price/image from CARD containers, not raw anchor text blobs
- Title extraction priority: aria-label -> filtered text fallback
- Price extraction priority: first clean $ price line within card
- Waits for initial results before scroll
- Keeps same listing schema for backward compatibility
"""

import re
import os
import json
from urllib.parse import unquote
from datetime import datetime
from typing import List, Dict, Optional, Callable, Tuple

import requests
from io import BytesIO
from PIL import Image
import pandas as pd
from openai import OpenAI

from openpyxl import load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter

from playwright.sync_api import (
    sync_playwright,
    Browser,
    BrowserContext,
    Page,
    TimeoutError as PlaywrightTimeout
)


# ---------------------------
# Browser Manager
# ---------------------------
class PlaywrightBrowserManager:
    """Centralized Playwright browser management with production config"""

    @staticmethod
    def get_browser_context(playwright, headless: bool = True) -> Tuple[Browser, BrowserContext]:
        browser = playwright.chromium.launch(
            headless=headless,
            slow_mo=60 if headless else 0,  # small slowdown helps Marketplace stability
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
                "--window-size=1920,1080",
                "--disable-notifications",
                "--disable-save-password-bubble",
            ],
        )

        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            locale="en-US",
            timezone_id="America/New_York",
            permissions=["geolocation"],
        )

        # Stealth-ish tweaks
        context.add_init_script(
            """
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1,2,3,4,5] });
            Object.defineProperty(navigator, 'languages', { get: () => ['en-US','en'] });
            """
        )

        return browser, context


# ---------------------------
# Main Scraper
# ---------------------------
class MarketplaceScraper:
    """Main scraper class using Playwright"""

    def __init__(self):
        self.playwright = None
        self.browser = None
        self.context = None
        self.page: Optional[Page] = None
        self.listings: List[Dict] = []
        self.analyzed_listings: List[Dict] = []

    # -------- Browser lifecycle --------
    def init_driver(self, headless: bool = True, storage_state: Optional[str] = None):
        """
        Initialize Playwright browser with optional saved session state.
        
        Args:
            headless: Run in headless mode (default True for production)
            storage_state: Path to saved session state JSON (e.g., "fb_state.json")
        """
        self.playwright = sync_playwright().start()
        
        browser_args = [
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-dev-shm-usage",
            "--disable-blink-features=AutomationControlled",
            "--window-size=1920,1080",
            "--disable-notifications",
        ]
        
        self.browser = self.playwright.chromium.launch(
            headless=headless,
            slow_mo=50 if headless else 0,
            args=browser_args
        )
        
        context_options = {
            "viewport": {"width": 1920, "height": 1080},
            "user_agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "locale": "en-US",
            "timezone_id": "America/New_York",
        }
        
        # Load saved session state if provided
        if storage_state and os.path.exists(storage_state):
            context_options["storage_state"] = storage_state
        
        self.context = self.browser.new_context(**context_options)
        
        # Anti-detection stealth
        self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1,2,3,4,5] });
        """)
        
        self.page = self.context.new_page()
        self.page.set_default_timeout(30000)
        return self.page
    
    def is_blocked_or_logged_out(self) -> bool:
        """
        Detect if Facebook returned a login wall / neutered shell page.
        Returns True if session is invalid and needs refresh.
        Uses multiple checks to avoid false positives.
        """
        if not self.page:
            return False
        
        try:
            current_url = self.page.url.lower()
            
            # Check 1: URL contains login/checkpoint (strong indicator)
            if "/login" in current_url or "/checkpoint" in current_url:
                return True
            
            # Check 2: Look for the actual login form container (not just inputs that might be in nav)
            # Facebook's login page has a specific structure with email/pass inputs together
            login_form_present = self.page.evaluate("""
                () => {
                    // Look for a form or container that has BOTH email and password inputs
                    const emailInputs = document.querySelectorAll('input[name="email"]');
                    const passInputs = document.querySelectorAll('input[name="pass"]');
                    
                    // If we have both email and password inputs on the page
                    if (emailInputs.length > 0 && passInputs.length > 0) {
                        // Check if they're close together (within same parent container)
                        for (let email of emailInputs) {
                            for (let pass of passInputs) {
                                // If they share a common ancestor within 3 levels, it's a login form
                                let emailParent = email.parentElement?.parentElement?.parentElement;
                                let passParent = pass.parentElement?.parentElement?.parentElement;
                                if (emailParent && emailParent === passParent) {
                                    return true;
                                }
                            }
                        }
                    }
                    return false;
                }
            """)
            
            if login_form_present:
                return True
            
            # Check 3: Look for "You must log in" or similar text in main content
            page_text = self.page.content()
            if "you must log in to continue" in page_text.lower():
                return True
            
            return False
            
        except Exception:
            # If check fails, assume we're not blocked
            return False

    def cleanup(self):
        if self.page:
            self.page.close()
        if self.context:
            self.context.close()
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()

    # -------- Utils --------
    def dismiss_popups(self):
        """Dismiss popups that block scroll/clicks"""
        try:
            self.page.evaluate(
                """
                () => {
                    const dialogs = document.querySelectorAll('div[role="dialog"]');
                    dialogs.forEach(d => {
                        const btns = d.querySelectorAll('button, div[role="button"]');
                        btns.forEach(b => {
                            const t = (b.textContent || '').toLowerCase();
                            if (t.includes('not now') || t.includes('close')) {
                                b.click();
                            }
                        });
                    });
                }
                """
            )
        except Exception:
            pass

    def extract_price(self, price_text: str) -> float:
        if not price_text or price_text.lower() == "free":
            return 0.0
        price_text = re.sub(r"[$,]", "", price_text)
        match = re.search(r"(\d+(?:\.\d{1,2})?)", price_text)
        return float(match.group(1)) if match else 0.0

    def is_trade_only(self, text: str) -> bool:
        trade_keywords = [
            "trade only", "trades only", "trade for", "looking to trade",
            "no cash", "must trade", "trade preferred", "trades preferred",
            "will trade", "want to trade", "interested in trades"
        ]
        tl = (text or "").lower()
        return any(k in tl for k in trade_keywords)

    def clean_title_from_lines(self, lines: List[str]) -> str:
        junk = [
            "just listed", "new listing", "used", "new", "in stock",
            "available", "ship", "local pickup", "pickup", "meetup",
        ]
        for line in lines:
            l = line.strip()
            if len(l) < 5:
                continue
            if not re.search(r"[A-Za-z]", l):
                continue
            if any(j in l.lower() for j in junk):
                continue
            if re.match(r"^\$?[\d,]+(\.\d{2})?$", l):
                continue
            return l
        return ""

    def download_image(self, img_url: str, listing_id: str) -> Optional[str]:
        try:
            if not img_url or img_url == "N/A":
                return None
            r = requests.get(img_url, timeout=10)
            if r.status_code == 200:
                img = Image.open(BytesIO(r.content))
                os.makedirs("listing_images", exist_ok=True)
                path = f"listing_images/{listing_id}.jpg"
                img.save(path, "JPEG")
                return path
        except Exception:
            pass
        return None

    # -------- Auth --------
    def login_to_facebook(self, email: str, password: str, log_callback: Callable) -> bool:
        log_callback("Logging into Facebook...")

        try:
            self.page.goto("https://www.facebook.com", wait_until="domcontentloaded")

            # cookies prompt
            try:
                cookie_btn = self.page.locator("button[data-cookiebanner='accept_button']").first
                if cookie_btn.is_visible(timeout=5000):
                    cookie_btn.click()
                    self.page.wait_for_timeout(1200)
            except Exception:
                pass

            self.page.locator("#email").wait_for(state="visible", timeout=10000)
            self.page.locator("#email").fill(email)
            self.page.wait_for_timeout(400)

            self.page.locator("#pass").fill(password)
            self.page.wait_for_timeout(400)

            self.page.locator("button[name='login']").click()
            log_callback("Waiting for login to complete...")

            try:
                self.page.wait_for_url(lambda u: "login" not in u.lower(), timeout=15000)
            except PlaywrightTimeout:
                if "login" in self.page.url.lower():
                    log_callback("Login failed. Please check credentials.")
                    return False

            self.page.wait_for_timeout(1500)
            self.dismiss_popups()

            log_callback("Login successful!")
            return True

        except Exception as e:
            log_callback(f"Error during login: {e}")
            return False

    # -------- Scrolling --------
    def scroll_page(self, max_scrolls: int, log_callback: Callable):
        """
        Scroll using JavaScript evaluation until item count stops growing.
        Marketplace uses virtualized DOM, so scrollHeight is unreliable.
        This implementation:
        - Uses JS to scroll by pixels
        - Waits for React to render new cards
        - Stops when no new listing cards appear
        """
        # Target the actual listing cards, not just any anchor
        cards_selector = "a[href*='/marketplace/item/']"
        prev_count = 0
        stagnant_runs = 0
        max_stagnant = 3  # Stop after 3 scrolls with no new items

        for i in range(max_scrolls):
            # Count current listing cards
            current_count = self.page.locator(cards_selector).count()

            if current_count == prev_count:
                stagnant_runs += 1
            else:
                prev_count = current_count
                stagnant_runs = 0

            # Log progress every 3 scrolls
            if (i + 1) % 3 == 0 or i == 0:
                log_callback(f"Scroll {i+1}/{max_scrolls} | Listing cards loaded: {current_count}")

            # Scroll using JavaScript (more reliable than mouse wheel)
            self.page.evaluate("window.scrollBy(0, 1500)")
            
            # Wait for React to render new content
            self.page.wait_for_timeout(1500)

            # Dismiss popups every 5 scrolls
            if i % 5 == 0:
                self.dismiss_popups()

            # Stop if no new cards for 3 consecutive scrolls
            if stagnant_runs >= max_stagnant:
                log_callback(f"✅ No new cards after {max_stagnant} scrolls. Stopping at {current_count} cards.")
                break
        
        # Final count
        final_count = self.page.locator(cards_selector).count()
        log_callback(f"📊 Scroll complete: {final_count} total listing cards found")

    # -------- Scrape --------
    def scrape_marketplace(
        self,
        url: str,
        scrolls: int,
        log_callback: Callable,
        city: Optional[str] = None,
        state: Optional[str] = None
    ) -> List[Dict]:
        """
        Scrape marketplace listings with proper navigation flow.
        Keeps same return schema as previous Selenium version.
        """

        if not self.page:
            raise RuntimeError("Driver not initialized. Call init_driver() first.")

        is_facebook_url = url.startswith("https://www.facebook.com/marketplace")

        # Pull category + keywords if present
        category_id = None
        keywords = None

        if "category_id=" in url:
            m = re.search(r"category_id=([^&]+)", url)
            if m:
                category_id = m.group(1)

        if "query=" in url:
            m = re.search(r"query=([^&]+)", url)
            if m:
                keywords = unquote(m.group(1))

        # Step 1: Navigate
        if is_facebook_url:
            log_callback(f"🔗 Step 1: Navigating to Marketplace URL...")
            if keywords:
                log_callback(f"   Keywords: {keywords}")
            if category_id:
                log_callback(f"   Category ID: {category_id}")
            log_callback(f"   URL: {url}")
            
            # Retry navigation up to 2 times if it fails
            max_retries = 2
            for attempt in range(max_retries):
                try:
                    self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    log_callback(f"   ✅ Page loaded successfully")
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        log_callback(f"   ⚠️ Navigation attempt {attempt + 1} failed, retrying...")
                        self.page.wait_for_timeout(2000)
                    else:
                        log_callback(f"   ❌ Navigation failed after {max_retries} attempts: {str(e)}")
                        raise Exception(f"Failed to navigate to {url}: {str(e)}")
            
            # Give Facebook extra time to process search query and render React
            self.page.wait_for_timeout(3000)
        elif city:
            city_slug = city.lower().replace(" ", "-")
            marketplace_url = f"https://www.facebook.com/marketplace/{city_slug}"
            log_callback(f"Step 1: Navigating to {marketplace_url}...")
            self.page.goto(marketplace_url, wait_until="domcontentloaded")
        else:
            log_callback("Step 1: Navigating to Facebook Marketplace...")
            self.page.goto("https://www.facebook.com/marketplace", wait_until="domcontentloaded")

        self.page.wait_for_timeout(1500)
        self.dismiss_popups()
        
        # CHECK FOR LOGIN WALL / BLOCKED STATE
        if self.is_blocked_or_logged_out():
            raise Exception(
                "❌ Facebook session invalid or blocked. "
                "Please recreate fb_state.json by running: python save_fb_state.py"
            )

        # Step 2: If legacy, do in-page search
        if not is_facebook_url and keywords:
            log_callback("Step 2: Using legacy search box method")
            try:
                search_box = self.page.locator(
                    "input[placeholder*='Search Marketplace'], input[aria-label*='Search Marketplace']"
                ).first
                search_box.wait_for(state="visible", timeout=10000)
                search_box.fill(keywords)
                search_box.press("Enter")
                self.page.wait_for_timeout(2500)
            except Exception as e:
                log_callback(f"Legacy search fallback failed: {e}")

        # Wait for items before scroll
        try:
            log_callback("⏳ Waiting for listings to appear...")
            # First wait for main content area
            self.page.wait_for_selector("div[role='main']", timeout=15000)
            log_callback("✅ Main content area loaded")
            
            # Then wait for actual listing cards
            self.page.wait_for_selector("a[href*='/marketplace/item/']", timeout=30000)
            
            # Give React time to fully render
            self.page.wait_for_timeout(2000)
            
            initial_count = self.page.locator("a[href*='/marketplace/item/']").count()
            log_callback(f"✅ {initial_count} listing cards detected!")
            
        except PlaywrightTimeout:
            log_callback("⚠️ Timed out waiting for listings to load.")
            log_callback(f"📍 Current URL: {self.page.url}")
            
            # Check if there's a "no results" message
            no_results_selectors = [
                "text=No results",
                "text=No exact matches",
                "text=Try searching for something else",
                "text=We couldn't find anything"
            ]
            
            for selector in no_results_selectors:
                try:
                    if self.page.locator(selector).count() > 0:
                        log_callback("ℹ️ Facebook is showing 'No results found' for this search.")
                        return []
                except:
                    pass
            
            log_callback("⚠️ Possible causes: slow connection, Facebook blocking, or page structure changed.")
            log_callback("💡 Try running save_fb_state.py to refresh your session.")
            return []

        log_callback(f"📍 Final URL before scraping: {self.page.url}")

        # Step 3: Scroll + Extract
        log_callback("Step 3: Scrolling to load more items...")
        self.scroll_page(scrolls, log_callback)

        log_callback("\n🔍 Extracting listings from loaded cards...")
        listings: List[Dict] = []

        # CRITICAL: Get listing cards from main content area only
        # This avoids sidebar navigation, filters, and other non-listing links
        try:
            main_area = self.page.locator("div[role='main']").first
            
            # Get all marketplace item anchors within main area
            anchors = main_area.locator("a[href*='/marketplace/item/']").all()
            log_callback(f"📦 Found {len(anchors)} potential listing anchors in main content area")
            
        except Exception as e:
            log_callback(f"⚠️ Could not locate main content area: {e}")
            log_callback("   Falling back to body-level search...")
            anchors = self.page.locator("a[href*='/marketplace/item/']").all()
            log_callback(f"📦 Found {len(anchors)} potential listing anchors (fallback)")

        seen_urls = set()
        filtered_counts = {
            "duplicate": 0, 
            "trade": 0, 
            "zero_price": 0,
            "one_price": 0, 
            "no_title": 0, 
            "invalid": 0, 
            "extraction_error": 0
        }

        for idx, anchor in enumerate(anchors):
            try:
                # Get the href
                href = anchor.get_attribute("href")
                if not href:
                    continue

                # Normalize URL
                if href.startswith("/"):
                    href = f"https://www.facebook.com{href}"
                elif not href.startswith("http"):
                    href = f"https://www.facebook.com/{href}"

                # Skip duplicates
                if href in seen_urls:
                    filtered_counts["duplicate"] += 1
                    continue
                seen_urls.add(href)

                # Extract listing ID from URL
                m = re.search(r"/item/(\d+)", href)
                listing_id = m.group(1) if m else str(hash(href))

                # EXTRACTION STRATEGY:
                # 1. Try to get title and price from aria-label (most reliable)
                # 2. Fall back to finding the parent card container and extracting from it
                
                title = ""
                price_text = "$0"
                location = ""
                
                # Method 1: Extract from aria-label
                aria_label = anchor.get_attribute("aria-label") or ""
                
                if aria_label and " for $" in aria_label and " in " in aria_label:
                    # Format: "Title for $XX in Location"
                    try:
                        parts = aria_label.split(" for $")
                        title = parts[0].strip()
                        
                        # Extract price and location
                        remainder = parts[1]  # "XX in Location"
                        price_and_loc = remainder.split(" in ", 1)
                        
                        if len(price_and_loc) >= 1:
                            price_str = price_and_loc[0].strip().replace(",", "")
                            price_text = f"${price_str}"
                        
                        if len(price_and_loc) >= 2:
                            location = price_and_loc[1].strip()
                            
                    except Exception:
                        pass
                
                # Method 2: Extract from card container if aria-label failed
                if not title or price_text == "$0":
                    try:
                        # Find the nearest parent div that contains an image (the listing card)
                        card = anchor.locator("xpath=ancestor::div[.//img][1]").first
                        
                        if card.count() > 0:
                            # Get all text from the card
                            card_text = card.inner_text()
                            lines = [ln.strip() for ln in card_text.split("\n") if ln.strip()]
                            
                            # Filter out obvious UI junk
                            junk_keywords = [
                                "Log In", "Log Out", "Forgot", "Filter", "Sort by",
                                "Delivery method", "Condition", "Categories", "Price",
                                "Location", "Radius", "Sold items", "Marketplace"
                            ]
                            
                            clean_lines = []
                            for line in lines:
                                if len(line) < 3:
                                    continue
                                if any(junk in line for junk in junk_keywords):
                                    continue
                                clean_lines.append(line)
                            
                            # First clean line is likely the title (if we don't have it)
                            if not title and clean_lines:
                                for line in clean_lines:
                                    # Skip if it looks like a price
                                    if re.match(r"^\$[\d,]+(\.\d{2})?$", line):
                                        continue
                                    # Skip if too short or all numbers
                                    if len(line) > 3 and re.search(r"[A-Za-z]", line):
                                        title = line
                                        break
                            
                            # Find first $ price line (if we don't have it)
                            if price_text == "$0":
                                for line in clean_lines:
                                    if re.match(r"^\$[\d,]+(\.\d{2})?$", line):
                                        price_text = line
                                        break
                    
                    except Exception as e:
                        # Card extraction failed, will use what we have
                        pass
                
                # Get image URL from the anchor's img tag
                img_url = "N/A"
                try:
                    img_el = anchor.locator("img").first
                    if img_el.count() > 0:
                        img_url = img_el.get_attribute("src") or "N/A"
                except Exception:
                    pass

                # Debug first 5 items
                if idx < 5:
                    log_callback(f"   Item {idx+1}: title='{title}', price='{price_text}', location='{location}'")
                
                # Apply filters
                
                # Skip if no title
                if not title or len(title) < 3:
                    filtered_counts["no_title"] += 1
                    continue
                
                # Skip if title is just a price
                if re.match(r"^\$?[\d,]+(\.\d{2})?$", title.strip()):
                    filtered_counts["invalid"] += 1
                    continue
                
                # Parse numeric price
                price = self.extract_price(price_text)
                
                # Skip trade-only listings
                full_text = f"{title} {aria_label}".lower()
                if "trade" in full_text and ("only" in full_text or "no cash" in full_text):
                    filtered_counts["trade"] += 1
                    continue
                
                # Skip $0 listings
                if price == 0 or price_text.strip() in ["$0", "$ 0", "$0.00", "$ 0.00"]:
                    filtered_counts["zero_price"] += 1
                    continue
                
                # Skip $1 listings (usually spam)
                if price == 1.0 or price_text.strip() in ["$1", "$ 1", "$1.00", "$ 1.00"]:
                    filtered_counts["one_price"] += 1
                    continue

                # Valid listing - add to results
                listing = {
                    "listing_id": listing_id,
                    "title": title,
                    "price": price,
                    "price_text": price_text,
                    "url": href,
                    "location": location if location else "N/A",
                    "image_url": img_url,
                    "image_path": None,
                    "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }

                listings.append(listing)

            except Exception as e:
                filtered_counts["extraction_error"] += 1
                if idx < 5:  # Log errors for first few items to help debug
                    log_callback(f"   ⚠️ Error extracting item {idx+1}: {str(e)}")
                continue

        # Summary
        log_callback("\n📊 Extraction Summary:")
        log_callback(f"   Total anchors found: {len(anchors)}")
        total_filtered = sum(filtered_counts.values())
        log_callback(
            f"   Filtered out: {total_filtered} "
            f"({filtered_counts['duplicate']} duplicates, "
            f"{filtered_counts['trade']} trade-only, "
            f"{filtered_counts['zero_price']} $0, "
            f"{filtered_counts['one_price']} $1, "
            f"{filtered_counts['no_title']} no title, "
            f"{filtered_counts['invalid']} invalid, "
            f"{filtered_counts['extraction_error']} errors)"
        )
        log_callback(f"   ✅ Valid listings: {len(listings)}")

        self.listings = listings
        return listings

    # -------- Images --------
    def download_all_images(self, log_callback: Callable):
        log_callback("Downloading product images...")
        for idx, listing in enumerate(self.listings, 1):
            log_callback(f"Downloading image {idx}/{len(self.listings)}")
            listing["image_path"] = self.download_image(
                listing["image_url"], listing["listing_id"]
            )

    # -------- AI Analysis --------
    def analyze_with_ai(self, listing: Dict, api_key: str, category: str) -> Dict:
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
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
                max_tokens=500,
            )

            result_text = response.choices[0].message.content.strip()
            if result_text.startswith("```"):
                result_text = re.sub(r"^```json?\s*|\s*```$", "", result_text, flags=re.MULTILINE)

            return json.loads(result_text)

        except Exception as e:
            return {
                "item_name": listing["title"],
                "estimated_resale_value": 0,
                "potential_profit": 0,
                "profit_percentage": 0,
                "offer_low": listing["price"] * 0.7,
                "offer_high": listing["price"] * 0.85,
                "recommended_offer": listing["price"] * 0.75,
                "profitability_score": 0,
                "analysis": f"Error during analysis: {e}",
                "risk_level": "UNKNOWN",
                "recommendation": "PASS",
            }

    def analyze_all_listings(self, api_key: str, category: str, log_callback: Callable) -> List[Dict]:
        log_callback("Starting AI Profitability Analysis...")
        analyzed = []
        for idx, listing in enumerate(self.listings, 1):
            log_callback(f"[{idx}/{len(self.listings)}] Analyzing: {listing['title'][:40]}...")
            analysis = self.analyze_with_ai(listing, api_key, category)
            combined = {**listing, **analysis}
            analyzed.append(combined)
            log_callback(
                f"  → {analysis.get('recommendation', 'N/A')} "
                f"(Score: {analysis.get('profitability_score', 0)}/10, "
                f"Profit: ${analysis.get('potential_profit', 0):.2f})"
            )
        self.analyzed_listings = analyzed
        return analyzed

    # -------- Excel Export --------
    def export_to_excel(self, filename: str, log_callback: Callable):
        log_callback("Creating Excel file with images...")

        df = pd.DataFrame(self.analyzed_listings)

        column_order = [
            "item_name", "title", "price", "recommendation", "profitability_score",
            "estimated_resale_value", "potential_profit", "profit_percentage",
            "recommended_offer", "offer_low", "offer_high", "risk_level",
            "analysis", "url", "image_path", "scraped_at"
        ]
        column_order = [c for c in column_order if c in df.columns]
        df = df[column_order].sort_values("profitability_score", ascending=False)

        with pd.ExcelWriter(filename, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Analysis", index=False)

        log_callback("Embedding product images in Excel...")
        wb = load_workbook(filename)
        ws = wb["Analysis"]

        img_col_idx = None
        for idx, col in enumerate(ws[1], 1):
            if col.value == "image_path":
                img_col_idx = idx
                break

        if img_col_idx:
            for row_idx in range(2, len(self.analyzed_listings) + 2):
                ws.row_dimensions[row_idx].height = 80
                img_path = ws.cell(row_idx, img_col_idx).value
                if img_path and os.path.exists(img_path):
                    try:
                        img = XLImage(img_path)
                        img.width = 100
                        img.height = 100
                        col_letter = get_column_letter(img_col_idx)
                        ws.add_image(img, f"{col_letter}{row_idx}")
                    except Exception:
                        pass

        wb.save(filename)
        log_callback(f"Excel file saved: {filename}")
