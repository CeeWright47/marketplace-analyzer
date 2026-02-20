"""
Test script to verify Playwright installation and scraper functionality
Run this to ensure everything is working before deploying
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

def test_playwright_installation():
    """Test if Playwright is installed correctly"""
    print("🔍 Testing Playwright installation...")
    try:
        from playwright.sync_api import sync_playwright
        print("✅ Playwright imported successfully")
        return True
    except ImportError as e:
        print(f"❌ Playwright import failed: {e}")
        print("   Run: pip install playwright")
        return False

def test_browser_launch():
    """Test if browser can launch"""
    print("\n🌐 Testing browser launch...")
    try:
        from playwright.sync_api import sync_playwright
        
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto("https://www.google.com")
            title = page.title()
            browser.close()
            
        print(f"✅ Browser launched successfully")
        print(f"   Page title: {title}")
        return True
    except Exception as e:
        print(f"❌ Browser launch failed: {e}")
        print("   Run: playwright install chromium")
        return False

def test_scraper_import():
    """Test if scraper can be imported"""
    print("\n📦 Testing scraper import...")
    try:
        from marketplace_scraper_playwright import MarketplaceScraper
        print("✅ MarketplaceScraper imported successfully")
        return True
    except ImportError as e:
        print(f"❌ Scraper import failed: {e}")
        return False

def test_environment_variables():
    """Test if required environment variables are set"""
    print("\n🔑 Testing environment variables...")
    
    required_vars = [
        'DATABASE_URL',
        'STRIPE_SECRET_KEY',
        'FB_EMAIL',
        'FB_PASSWORD',
        'OPENAI_API_KEY'
    ]
    
    all_set = True
    for var in required_vars:
        if os.getenv(var):
            print(f"✅ {var} is set")
        else:
            print(f"❌ {var} is missing")
            all_set = False
    
    return all_set

def test_scraper_initialization():
    """Test if scraper can be initialized"""
    print("\n🚀 Testing scraper initialization...")
    try:
        from marketplace_scraper_playwright import MarketplaceScraper
        
        scraper = MarketplaceScraper()
        scraper.init_driver(headless=True)
        print("✅ Scraper initialized successfully")
        
        scraper.cleanup()
        print("✅ Cleanup successful")
        return True
    except Exception as e:
        print(f"❌ Scraper initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests"""
    print("=" * 60)
    print("🎭 Playwright Migration Test Suite")
    print("=" * 60)
    
    results = []
    
    # Run tests
    results.append(("Playwright Installation", test_playwright_installation()))
    results.append(("Browser Launch", test_browser_launch()))
    results.append(("Scraper Import", test_scraper_import()))
    results.append(("Environment Variables", test_environment_variables()))
    results.append(("Scraper Initialization", test_scraper_initialization()))
    
    # Summary
    print("\n" + "=" * 60)
    print("📊 Test Summary")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print(f"\n{passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 All tests passed! Playwright migration is complete.")
        print("   You can now run: python web_app_simple.py")
        return 0
    else:
        print("\n⚠️  Some tests failed. Please fix the issues above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
