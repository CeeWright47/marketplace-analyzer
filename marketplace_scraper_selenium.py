"""
Facebook Marketplace Scraper - Production Selenium Implementation

Features:
- Persistent session management (save/load cookies)
- Aggressive scrolling with human pacing (8-10 stagnant scrolls before stopping)
- Smart container detection (scrolls feed container vs window)
- Randomized timing to avoid detection
- Worker-friendly (no Flask dependency)
- Tight extraction scope (main feed only)
"""

import re
import os
import json
import time
import random
import pickle
from urllib.parse import unquote
from datetime import datetime
from typing import List, Dict, Optional, Callable
from statistics import median

import requests
from io import BytesIO
from PIL import Image
import pandas as pd
from bs4 import BeautifulSoup
from openai import OpenAI

from openpyxl import load_workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.utils import get_column_letter

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException


# Session Management Helpers
COOKIE_FILE = "fb_selenium_cookies.pkl"
STORAGE_FILE = "fb_state.json"  # For compatibility with Playwright session


def save_session(driver, cookie_file: str = COOKIE_FILE):
    """Save browser cookies to disk for reuse"""
    cookies = driver.get_cookies()
    with open(cookie_file, 'wb') as f:
        pickle.dump(cookies, f)
    print(f"✅ Session saved to {cookie_file}")


def load_session(driver, cookie_file: str = COOKIE_FILE) -> bool:
    """
    Load saved cookies into browser session.
    Returns True if cookies loaded successfully, False otherwise.
    """
    if not os.path.exists(cookie_file):
        return False
    
    try:
        # Must navigate to Facebook first (cookies need domain)
        driver.get("https://www.facebook.com")
        time.sleep(2)
        
        with open(cookie_file, 'rb') as f:
            cookies = pickle.load(f)
        
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except Exception:
                # Skip invalid cookies
                pass
        
        print(f"✅ Session loaded from {cookie_file}")
        return True
    
    except Exception as e:
        print(f"⚠️ Failed to load session: {e}")
        return False


def load_session_from_playwright_state(driver, storage_state: str = STORAGE_FILE) -> bool:
    """
    Load Playwright's fb_state.json cookies into Selenium (for backward compatibility).
    Returns True if successful, False otherwise.
    """
    if not os.path.exists(storage_state):
        return False
    
    try:
        driver.get("https://www.facebook.com")
        time.sleep(2)
        
        with open(storage_state, 'r') as f:
            state = json.load(f)
            cookies = state.get('cookies', [])
        
        for cookie in cookies:
            cookie_dict = {
                'name': cookie['name'],
                'value': cookie['value'],
                'domain': cookie.get('domain', '.facebook.com'),
            }
            
            if 'path' in cookie:
                cookie_dict['path'] = cookie['path']
            if 'secure' in cookie:
                cookie_dict['secure'] = cookie['secure']
            if 'httpOnly' in cookie:
                cookie_dict['httpOnly'] = cookie['httpOnly']
            
            try:
                driver.add_cookie(cookie_dict)
            except Exception:
                pass
        
        print(f"✅ Session loaded from {storage_state} (Playwright format)")
        return True
    
    except Exception as e:
        print(f"⚠️ Failed to load Playwright session: {e}")
        return False


class MarketplaceScraper:
    """Production-ready Selenium scraper with aggressive scrolling and session management"""

    def __init__(self):
        self.driver = None
        self.listings: List[Dict] = []
        self.analyzed_listings: List[Dict] = []
        self.scroll_container = None  # Will be detected dynamically
        self.shuttercub_title_cache: Dict[str, Optional[Dict]] = {}
        self.shuttercub_http_session: Optional[requests.Session] = None
        self.shuttercub_request_token: Optional[str] = None

    def _normalize_model_text(self, text: str) -> str:
        return re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower()).strip()

    def _is_camera_search(self, category: Optional[str], title: str) -> bool:
        camera_terms = {
            "camera", "cameras", "dslr", "mirrorless", "canon", "nikon", "sony",
            "fujifilm", "lumix", "powershot", "eos", "alpha"
        }
        haystack = f"{category or ''} {title or ''}".lower()
        return any(term in haystack for term in camera_terms)

    def _init_shuttercub_session(self) -> bool:
        if self.shuttercub_http_session and self.shuttercub_request_token:
            return True

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

        try:
            session = requests.Session()
            session.headers.update(headers)
            response = session.get("https://shuttercub.com/Database", timeout=20)
            response.raise_for_status()

            token_match = re.search(
                r'name="__RequestVerificationToken"\s+type="hidden"\s+value="([^"]+)"',
                response.text,
            )
            if not token_match:
                return False

            self.shuttercub_http_session = session
            self.shuttercub_request_token = token_match.group(1)
            return True

        except Exception:
            return False

    def _parse_shuttercub_cards(self, html_text: str) -> List[Dict]:
        soup = BeautifulSoup(html_text or "", "html.parser")
        rows: List[Dict] = []

        for card in soup.select("div.card"):
            name_el = card.find("h5")
            if not name_el:
                continue

            model_name = name_el.get_text(" ", strip=True)
            if not model_name:
                continue

            card_text = card.get_text(" ", strip=True)
            prices = [int(p.replace(",", "")) for p in re.findall(r"\$([\d,]+)", card_text)]
            if not prices:
                continue

            listings_match = re.search(r"(\d+)\s+listings", card_text, re.IGNORECASE)
            listings_count = int(listings_match.group(1)) if listings_match else 0

            market_link = None
            for link in card.find_all("a", href=True):
                href = link.get("href", "")
                if "/Product/" in href:
                    market_link = href if href.startswith("http") else f"https://shuttercub.com{href}"
                    break

            rows.append({
                "model": model_name,
                "normalized": self._normalize_model_text(model_name),
                "market_low": min(prices),
                "market_high": max(prices),
                "market_mid": float(median(prices)),
                "listings_count": listings_count,
                "market_data_url": market_link,
            })

        return rows

    def _search_shuttercub_by_title(self, listing_title: str) -> Optional[Dict]:
        normalized_title = self._normalize_model_text(listing_title)
        if not normalized_title:
            return None

        if normalized_title in self.shuttercub_title_cache:
            return self.shuttercub_title_cache[normalized_title]

        if not self._init_shuttercub_session():
            self.shuttercub_title_cache[normalized_title] = None
            return None

        brand_ids = [1, 2, 31, 32, 3, 4, 5, 6, 8, 9, 11, 12, 18, 28, 35]
        brand_keywords = {
            "canon": 1,
            "nikon": 2,
            "sony": 31,
            "fujifilm": 32,
            "panasonic": 3,
            "olympus": 4,
            "sigma": 5,
            "tamron": 6,
            "rokinon": 8,
            "leica": 9,
            "pentax": 11,
            "zeiss": 12,
            "samyang": 18,
            "hasselblad": 28,
            "viltrox": 35,
        }

        preferred_brand = None
        for term, brand_id in brand_keywords.items():
            if term in normalized_title:
                preferred_brand = brand_id
                break

        if preferred_brand and preferred_brand in brand_ids:
            brand_ids = [preferred_brand] + [bid for bid in brand_ids if bid != preferred_brand]

        keyword = " ".join(normalized_title.split()[:8])
        all_rows: List[Dict] = []

        for brand_id in brand_ids:
            try:
                response = self.shuttercub_http_session.post(
                    "https://shuttercub.com/Database",
                    params={
                        "handler": "BrowseDB",
                        "brandID": brand_id,
                        "productTypeID": 2,
                        "classification": "All",
                        "keyword": keyword,
                        "cpage": 1,
                    },
                    headers={
                        "RequestVerificationToken": self.shuttercub_request_token,
                        "X-Requested-With": "XMLHttpRequest",
                    },
                    timeout=20,
                )
                if response.status_code != 200:
                    continue

                rows = self._parse_shuttercub_cards(response.text)
                if rows:
                    all_rows.extend(rows)

            except Exception:
                continue

        matched = self._match_shuttercub_camera(listing_title, all_rows)
        self.shuttercub_title_cache[normalized_title] = matched
        return matched

    def _match_shuttercub_camera(self, title: str, camera_rows: List[Dict]) -> Optional[Dict]:
        if not title or not camera_rows:
            return None

        normalized_title = self._normalize_model_text(title)
        title_tokens = set([t for t in normalized_title.split() if len(t) > 1])
        if not title_tokens:
            return None

        best = None
        best_score = 0.0

        for row in camera_rows:
            model_tokens = set([t for t in row["normalized"].split() if len(t) > 1])
            if not model_tokens:
                continue

            overlap = len(title_tokens & model_tokens)
            if overlap == 0:
                continue

            coverage = overlap / max(1, len(model_tokens))
            score = coverage + (0.05 if row.get("listings_count", 0) >= 100 else 0)

            if row["normalized"] in normalized_title:
                score += 0.25

            if score > best_score:
                best_score = score
                best = row

        return best if best_score >= 0.35 else None

    def _apply_shuttercub_influence(self, listing: Dict, analysis: Dict, category: Optional[str]) -> Dict:
        if not self._is_camera_search(category, listing.get("title", "")):
            return analysis

        matched = self._search_shuttercub_by_title(listing.get("title", ""))
        if not matched:
            return analysis

        asking_price = float(listing.get("price") or 0)
        ai_resale = float(analysis.get("estimated_resale_value") or 0)
        ai_offer = float(analysis.get("recommended_offer") or 0)

        market_mid = float(matched["market_mid"])
        market_low = float(matched["market_low"])

        influenced_resale = market_mid if ai_resale <= 0 else ((ai_resale * 0.6) + (market_mid * 0.4))
        market_guard_offer = min(market_low * 0.98, market_mid * 0.72)

        if ai_offer <= 0:
            influenced_offer = market_guard_offer
        else:
            influenced_offer = min((ai_offer * 0.6) + (market_guard_offer * 0.4), market_guard_offer)

        if asking_price > 0:
            influenced_offer = min(influenced_offer, asking_price * 0.95)

        influenced_offer = max(influenced_offer, 1)
        influenced_profit = influenced_resale - influenced_offer
        influenced_margin = (influenced_profit / influenced_offer * 100) if influenced_offer > 0 else 0

        analysis["estimated_resale_value"] = round(influenced_resale, 2)
        analysis["recommended_offer"] = round(influenced_offer, 2)
        analysis["potential_profit"] = round(influenced_profit, 2)
        analysis["profit_percentage"] = round(influenced_margin, 2)
        analysis["market_model_match"] = matched["model"]
        analysis["market_data_source"] = "Shuttercub Camera Market Data"
        analysis["market_data_url"] = matched.get("market_data_url")
        analysis["analysis"] = (
            f"{analysis.get('analysis', '')} | Market comps: {matched['model']} "
            f"(low ${int(market_low)}, mid ${int(market_mid)}) via Shuttercub"
        ).strip(" |")

        return analysis

    def _extract_listing_location(self, aria_label: str, anchor_text: str) -> str:
        """Extract listing location from aria-label or card text."""
        if aria_label and " in " in aria_label and " for $" in aria_label:
            try:
                price_part = aria_label.split(" for $", 1)[1]
                if " in " in price_part:
                    location = price_part.split(" in ", 1)[1].strip()
                    if location:
                        return location
            except Exception:
                pass

        if anchor_text:
            for raw_line in anchor_text.split("\n"):
                line = raw_line.strip()
                if not line:
                    continue
                if re.match(r"^[A-Za-z .'-]+,\s*[A-Z]{2}$", line):
                    return line

        return ""

    def _location_matches_search(self, listing_location: str, city: Optional[str], state: Optional[str]) -> bool:
        """Return True when listing location matches requested search city/state."""
        if not city or not state:
            return True

        if not listing_location:
            return True

        normalized_location = listing_location.lower()
        city_match = city.strip().lower() in normalized_location
        state_match = state.strip().lower() in normalized_location
        return city_match and state_match

    def init_driver(self, headless: bool = True, storage_state: Optional[str] = None):
        """
        Initialize Selenium Chrome driver WITHOUT loading session.
        Runs completely unauthenticated - will scrape public listings only.
        
        Args:
            headless: Run in headless mode (default True for production)
            storage_state: Ignored (kept for backward compatibility)
        """
        options = Options()
        
        if headless:
            options.add_argument('--headless=new')
        
        # Production-grade Chrome flags
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--disable-notifications')
        options.add_argument('--disable-popup-blocking')
        options.add_argument('--disable-save-password-bubble')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        # Stealth options
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # Docker/Render compatibility
        if os.getenv('RENDER') or os.getenv('DOCKER'):
            options.add_argument('--disable-gpu')
            options.add_argument('--disable-software-rasterizer')
        
        self.driver = webdriver.Chrome(options=options)
        self.driver.set_window_size(1920, 1080)
        
        # Inject anti-detection JavaScript
        self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': '''
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
                Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
            '''
        })
        
        print("✅ Chrome driver initialized (unauthenticated mode)")
        
        return self.driver

    def is_blocked_or_logged_out(self) -> bool:
        """
        Detect if Facebook returned a login wall.
        Returns True if session is invalid and needs refresh.
        """
        if not self.driver:
            return False
        
        try:
            current_url = self.driver.current_url.lower()
            
            # Check URL
            if "/login" in current_url or "/checkpoint" in current_url:
                return True
            
            # Check for login form
            try:
                email_input = self.driver.find_elements(By.NAME, "email")
                pass_input = self.driver.find_elements(By.NAME, "pass")
                
                # If both email and password inputs exist, check if they're in a login form
                if email_input and pass_input:
                    # Check if they're close together (login form vs nav bar)
                    return len(self.driver.find_elements(By.NAME, "login")) > 0
            except:
                pass
            
            return False
            
        except Exception:
            return False

    def login_to_facebook(self, email: str, password: str, log_callback: Callable) -> bool:
        """
        Login to Facebook using provided credentials.
        Returns True if login successful, False otherwise.
        """
        log_callback("Logging into Facebook...")

        try:
            self.driver.get("https://www.facebook.com")
            time.sleep(2)

            # Handle cookie consent banner
            try:
                cookie_btn = self.driver.find_element(By.CSS_SELECTOR, "button[data-cookiebanner='accept_button']")
                if cookie_btn.is_displayed():
                    cookie_btn.click()
                    time.sleep(1.2)
            except Exception:
                pass

            # Wait for and fill email field
            try:
                email_field = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.ID, "email"))
                )
                email_field.clear()
                email_field.send_keys(email)
                time.sleep(0.4)
            except Exception as e:
                log_callback(f"Could not find email field: {e}")
                return False

            # Fill password field
            try:
                password_field = self.driver.find_element(By.ID, "pass")
                password_field.clear()
                password_field.send_keys(password)
                time.sleep(0.4)
            except Exception as e:
                log_callback(f"Could not find password field: {e}")
                return False

            # Click login button
            try:
                login_button = self.driver.find_element(By.CSS_SELECTOR, "button[name='login']")
                login_button.click()
                log_callback("Waiting for login to complete...")
            except Exception as e:
                log_callback(f"Could not click login button: {e}")
                return False

            # Wait for navigation away from login page
            try:
                WebDriverWait(self.driver, 15).until(
                    lambda driver: "login" not in driver.current_url.lower()
                )
            except TimeoutException:
                if "login" in self.driver.current_url.lower():
                    log_callback("Login failed. Please check credentials.")
                    return False

            time.sleep(1.5)
            self.dismiss_popups()

            log_callback("Login successful!")
            return True

        except Exception as e:
            log_callback(f"Error during login: {e}")
            return False

    def cleanup(self):
        if self.driver:
            self.driver.quit()

    def dismiss_popups(self):
        """Dismiss popups that block scroll/clicks, including 'See more on Facebook' modal"""
        try:
            # Method 1: Find and close "See more on Facebook" login prompts
            # These appear as overlays for unauthenticated users
            close_selectors = [
                "div[role='dialog'] div[aria-label='Close']",
                "div[role='dialog'] button[aria-label='Close']",
                "div[role='dialog'] svg[aria-label='Close']",
                # Generic close buttons in dialogs
                "div[role='dialog'] div[role='button']",
                "div[role='dialog'] button",
            ]
            
            for selector in close_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elements:
                        # Check if it's a close button
                        text = elem.text.lower() if elem.text else ""
                        aria_label = elem.get_attribute("aria-label") or ""
                        
                        if "close" in text or "close" in aria_label.lower():
                            try:
                                elem.click()
                                time.sleep(0.5)
                                print("✅ Dismissed login modal")
                                return  # Successfully closed
                            except:
                                pass
                except:
                    continue
            
            # Method 2: Find "Not Now" buttons in dialogs
            try:
                dialogs = self.driver.find_elements(By.CSS_SELECTOR, 'div[role="dialog"]')
                for dialog in dialogs:
                    try:
                        buttons = dialog.find_elements(By.CSS_SELECTOR, 'button, div[role="button"]')
                        for btn in buttons:
                            text = btn.text.lower()
                            if 'not now' in text or 'dismiss' in text:
                                btn.click()
                                time.sleep(0.5)
                                print("✅ Clicked 'Not Now' button")
                                return
                    except:
                        pass
            except:
                pass
            
            # Method 3: Press ESC key to close modals (universal fallback)
            try:
                body = self.driver.find_element(By.TAG_NAME, 'body')
                body.send_keys(Keys.ESCAPE)
                time.sleep(0.3)
            except:
                pass
                
        except Exception as e:
            # Silently fail - popups are optional to close
            pass

    def extract_price(self, price_text: str) -> float:
        if not price_text or price_text.lower() == "free":
            return 0.0
        price_text = re.sub(r"[$,]", "", price_text)
        match = re.search(r"(\d+(?:\.\d{1,2})?)", price_text)
        return float(match.group(1)) if match else 0.0

    def detect_scroll_container(self, log_callback: Callable) -> Optional[str]:
        """
        Detect if results are in a scrollable container vs window scroll.
        Returns CSS selector for container, or None if window scroll.
        """
        try:
            # Check for common Marketplace container patterns
            container_selectors = [
                "div[role='main'] > div",  # Main feed container
                "div[role='feed']",
                "div.x1iyjqo2",  # Facebook's dynamic class pattern
            ]
            
            for selector in container_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elements:
                        # Check if element is scrollable
                        has_overflow = self.driver.execute_script("""
                            const elem = arguments[0];
                            const style = window.getComputedStyle(elem);
                            return (style.overflowY === 'scroll' || style.overflowY === 'auto') 
                                && elem.scrollHeight > elem.clientHeight;
                        """, elem)
                        
                        if has_overflow:
                            log_callback(f"✅ Detected scrollable container: {selector}")
                            return selector
                except:
                    continue
            
            log_callback("ℹ️ No scrollable container detected, using window scroll")
            return None
        
        except Exception as e:
            log_callback(f"⚠️ Container detection failed: {e}, using window scroll")
            return None

    def scroll_page(self, max_scrolls: int, log_callback: Callable):
        """
        Aggressive scrolling with human pacing and smart stagnation detection.
        
        Strategy:
        - Random waits (2.5-5s) between scrolls to mimic human behavior
        - Scroll in larger increments (1500-2000px)
        - Occasionally scroll up slightly to trigger reflow
        - Don't stop until 8-10 consecutive no-growth scrolls
        - Detect and scroll container if results are in a scrollable div
        """
        cards_selector = "a[href*='/marketplace/item/']"
        prev_count = 0
        stagnant_runs = 0
        max_stagnant = 10  # INCREASED: Don't give up early
        scroll_attempts = 0
        
        # Detect scrollable container
        container_selector = self.detect_scroll_container(log_callback)
        scroll_container = None
        
        if container_selector:
            try:
                containers = self.driver.find_elements(By.CSS_SELECTOR, container_selector)
                if containers:
                    scroll_container = containers[0]
            except:
                pass

        for i in range(max_scrolls):
            scroll_attempts += 1
            
            # Count current listing cards
            current_count = len(self.driver.find_elements(By.CSS_SELECTOR, cards_selector))

            if current_count == prev_count:
                stagnant_runs += 1
            else:
                # Reset stagnant counter when we find new items
                prev_count = current_count
                stagnant_runs = 0

            # Log progress every 3 scrolls
            if (i + 1) % 3 == 0 or i == 0:
                log_callback(f"Scroll {i+1}/{max_scrolls} | Cards: {current_count} | Stagnant: {stagnant_runs}/{max_stagnant}")

            # Random scroll distance (1500-2000px)
            scroll_amount = random.randint(1500, 2000)
            
            # Scroll the container or window
            if scroll_container:
                self.driver.execute_script(
                    f"arguments[0].scrollTop += {scroll_amount};",
                    scroll_container
                )
            else:
                self.driver.execute_script(f"window.scrollBy(0, {scroll_amount});")
            
            # Human-like random wait (2.5-5 seconds)
            wait_time = random.uniform(2.5, 5.0)
            time.sleep(wait_time)
            
            # Every 5 scrolls, scroll up slightly to trigger reflow
            if i % 5 == 0 and i > 0:
                up_scroll = random.randint(200, 400)
                if scroll_container:
                    self.driver.execute_script(
                        f"arguments[0].scrollTop -= {up_scroll};",
                        scroll_container
                    )
                else:
                    self.driver.execute_script(f"window.scrollBy(0, -{up_scroll});")
                time.sleep(0.5)

            # Dismiss popups every 5 scrolls
            if i % 5 == 0:
                self.dismiss_popups()

            # Stop only after MANY consecutive no-growth scrolls
            if stagnant_runs >= max_stagnant:
                log_callback(f"✅ No new cards after {max_stagnant} scrolls. Results exhausted at {current_count} cards.")
                break
        
        # Final count
        final_count = len(self.driver.find_elements(By.CSS_SELECTOR, cards_selector))
        log_callback(f"📊 Scroll complete: {final_count} total listing cards found after {scroll_attempts} scroll attempts")

    def scrape_marketplace(
        self,
        url: str,
        scrolls: int,
        log_callback: Callable,
        city: Optional[str] = None,
        state: Optional[str] = None
    ) -> List[Dict]:
        """Scrape marketplace listings"""

        if not self.driver:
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
            log_callback(f"🔗 Step 1: Navigating to Marketplace URL (unauthenticated)...")
            if keywords:
                log_callback(f"   Keywords: {keywords}")
            if category_id:
                log_callback(f"   Category ID: {category_id}")
            log_callback(f"   URL: {url}")
            
            max_retries = 2
            for attempt in range(max_retries):
                try:
                    self.driver.get(url)
                    log_callback(f"   ✅ Page loaded successfully")
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        log_callback(f"   ⚠️ Navigation attempt {attempt + 1} failed, retrying...")
                        time.sleep(2)
                    else:
                        log_callback(f"   ❌ Navigation failed after {max_retries} attempts: {str(e)}")
                        raise Exception(f"Failed to navigate to {url}: {str(e)}")
            
            # Wait for initial page load
            time.sleep(3)
            
            # CRITICAL: Dismiss "See more on Facebook" login modal
            log_callback("   🚫 Checking for login prompts...")
            self.dismiss_popups()
            time.sleep(0.5)
            self.dismiss_popups()  # Try twice to be sure
            
        else:
            log_callback("Step 1: Navigating to Facebook Marketplace...")
            self.driver.get("https://www.facebook.com/marketplace")
            time.sleep(3)
            
            # Dismiss popups for non-URL navigation
            log_callback("   🚫 Checking for login prompts...")
            self.dismiss_popups()
            time.sleep(0.5)
            self.dismiss_popups()

        # We're running unauthenticated - skip login wall check
        # Facebook allows viewing public marketplace listings without login

        # Wait for items before scroll
        try:
            log_callback("⏳ Waiting for listings to appear...")
            
            WebDriverWait(self.driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='main']"))
            )
            log_callback("✅ Main content area loaded")
            
            WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "a[href*='/marketplace/item/']"))
            )
            
            time.sleep(2)
            
            initial_count = len(self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/marketplace/item/']"))
            log_callback(f"✅ {initial_count} listing cards detected!")
            
        except TimeoutException:
            log_callback("⚠️ Timed out waiting for listings to load.")
            log_callback(f"📍 Current URL: {self.driver.current_url}")
            
            # Check for no results message
            page_source = self.driver.page_source.lower()
            if any(text in page_source for text in ["no results", "no exact matches", "try searching", "couldn't find anything"]):
                log_callback("ℹ️ Facebook is showing 'No results found' for this search.")
                return []
            
            log_callback("⚠️ Possible causes: slow connection, Facebook blocking, or page structure changed.")
            log_callback("💡 Try running save_fb_state.py to refresh your session.")
            return []

        log_callback(f"📍 Final URL before scraping: {self.driver.current_url}")

        # Step 3: Scroll + Extract
        log_callback("Step 3: Scrolling to load more items...")
        self.scroll_page(scrolls, log_callback)

        log_callback("\n🔍 Extracting listings from loaded cards...")
        listings: List[Dict] = []

        try:
            main_area = self.driver.find_element(By.CSS_SELECTOR, "div[role='main']")
            anchors = main_area.find_elements(By.CSS_SELECTOR, "a[href*='/marketplace/item/']")
            log_callback(f"📦 Found {len(anchors)} potential listing anchors in main content area")
        except:
            anchors = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='/marketplace/item/']")
            log_callback(f"📦 Found {len(anchors)} potential listing anchors (fallback)")

        seen_urls = set()
        filtered_counts = {
            "duplicate": 0, 
            "trade": 0, 
            "zero_price": 0,
            "one_price": 0, 
            "no_title": 0, 
            "invalid": 0, 
            "location_mismatch": 0,
            "extraction_error": 0
        }

        for idx, anchor in enumerate(anchors):
            try:
                href = anchor.get_attribute("href")
                if not href:
                    continue

                if href.startswith("/"):
                    href = f"https://www.facebook.com{href}"
                elif not href.startswith("http"):
                    href = f"https://www.facebook.com/{href}"

                if href in seen_urls:
                    filtered_counts["duplicate"] += 1
                    continue
                seen_urls.add(href)

                m = re.search(r"/item/(\d+)", href)
                listing_id = m.group(1) if m else str(hash(href))

                title = ""
                price_text = "$0"
                
                # Method 1: Try aria-label first (most reliable)
                aria_label = anchor.get_attribute("aria-label") or ""
                anchor_text = anchor.text or ""
                
                if aria_label:
                    # Format: "Title for $XX in Location" or "Title for $XX"
                    if " for $" in aria_label:
                        try:
                            title = aria_label.split(" for $")[0].strip()
                            # Extract price (everything after "for $" until " in " or end)
                            price_part = aria_label.split(" for $")[1]
                            if " in " in price_part:
                                price_part = price_part.split(" in ")[0]
                            price_text = f"${price_part.strip().replace(',', '')}"
                        except Exception:
                            pass
                
                # Method 2: Try to find title from specific span classes (Facebook's structure)
                if not title:
                    try:
                        title_element = anchor.find_element(By.XPATH, ".//span[contains(@class, 'x1lliihq') and contains(@class, 'x6ikm8r')]")
                        title = title_element.text.strip()
                    except:
                        pass
                
                # Method 3: Extract from card text content
                if not title or price_text == "$0":
                    try:
                        # Get all text from anchor
                        all_text = anchor.text.split('\n')
                        
                        # Find title (first line that's not a price, not "Just listed", and has letters)
                        if not title:
                            for line in all_text:
                                line = line.strip()
                                if (line and 
                                    not line.startswith('$') and 
                                    'Just listed' not in line and 
                                    len(line) > 3 and
                                    not re.match(r'^\$?[\d,]+(\.\d{2})?$', line) and
                                    re.search(r'[A-Za-z]', line)):
                                    title = line
                                    break
                        
                        # Find price (line that matches price pattern)
                        if price_text == "$0":
                            for line in all_text:
                                line = line.strip()
                                if re.match(r'^\$[\d,]+(\.\d{2})?$', line):
                                    price_text = line
                                    break
                    except Exception:
                        pass
                
                # Method 4: Try to find price from specific span classes
                if price_text == "$0":
                    try:
                        price_element = anchor.find_element(By.XPATH, ".//span[contains(text(), '$') and (contains(@class, 'x193iq5w') or contains(@class, 'xeuugli'))]")
                        price_text = price_element.text.strip()
                    except:
                        pass
                
                # Get image URL
                img_url = "N/A"
                try:
                    img_el = anchor.find_element(By.TAG_NAME, "img")
                    img_url = img_el.get_attribute("src") or "N/A"
                except:
                    pass

                if idx < 5:
                    log_callback(f"   Item {idx+1}: title='{title}', price='{price_text}'")
                
                # Filters
                if not title or len(title) < 3:
                    filtered_counts["no_title"] += 1
                    continue
                
                if re.match(r"^\$?[\d,]+(\.\d{2})?$", title.strip()):
                    filtered_counts["invalid"] += 1
                    continue
                
                price = self.extract_price(price_text)
                listing_location = self._extract_listing_location(aria_label, anchor_text)

                if not self._location_matches_search(listing_location, city, state):
                    filtered_counts["location_mismatch"] += 1
                    continue
                
                full_text = f"{title} {aria_label}".lower()
                if "trade" in full_text and ("only" in full_text or "no cash" in full_text):
                    filtered_counts["trade"] += 1
                    continue
                
                if price == 0 or price_text.strip() in ["$0", "$ 0", "$0.00", "$ 0.00"]:
                    filtered_counts["zero_price"] += 1
                    continue
                
                if price == 1.0 or price_text.strip() in ["$1", "$ 1", "$1.00", "$ 1.00"]:
                    filtered_counts["one_price"] += 1
                    continue

                listing = {
                    "listing_id": listing_id,
                    "title": title,
                    "price": price,
                    "price_text": price_text,
                    "listing_location": listing_location,
                    "url": href,
                    "image_url": img_url,
                    "image_path": None,
                    "scraped_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }

                listings.append(listing)

            except Exception as e:
                filtered_counts["extraction_error"] += 1
                if idx < 5:
                    log_callback(f"   ⚠️ Error extracting item {idx+1}: {str(e)}")
                continue

        log_callback("\n📊 Extraction Summary:")
        log_callback(f"   Total anchors found: {len(anchors)}")
        total_filtered = sum(filtered_counts.values())
        log_callback(
            f"   Filtered out: {total_filtered} "
            f"({filtered_counts['duplicate']} duplicates, "
            f"{filtered_counts['trade']} trade-only, "
            f"{filtered_counts['zero_price']} $0, "
            f"{filtered_counts['one_price']} $1, "
            f"{filtered_counts['location_mismatch']} location mismatch, "
            f"{filtered_counts['no_title']} no title, "
            f"{filtered_counts['invalid']} invalid, "
            f"{filtered_counts['extraction_error']} errors)"
        )
        log_callback(f"   ✅ Valid listings: {len(listings)}")

        self.listings = listings
        return listings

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

    def download_all_images(self, log_callback: Callable):
        log_callback("Downloading product images...")
        for idx, listing in enumerate(self.listings, 1):
            log_callback(f"Downloading image {idx}/{len(self.listings)}")
            listing["image_path"] = self.download_image(
                listing["image_url"], listing["listing_id"]
            )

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

            analysis = json.loads(result_text)
            return self._apply_shuttercub_influence(listing, analysis, category)

        except Exception as e:
            fallback = {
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
            return self._apply_shuttercub_influence(listing, fallback, category)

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

    def export_to_excel(self, filename: str, log_callback: Callable):
        log_callback("Creating Excel file with images...")

        df = pd.DataFrame(self.analyzed_listings)

        column_order = [
            "item_name", "title", "price", "recommendation", "profitability_score",
            "estimated_resale_value", "potential_profit", "profit_percentage",
            "recommended_offer", "offer_low", "offer_high", "risk_level",
            "analysis", "market_data_source", "market_model_match", "market_data_url",
            "listing_location", "url", "image_path", "scraped_at"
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
