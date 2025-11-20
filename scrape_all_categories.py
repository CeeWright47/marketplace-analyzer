"""
Multi-Category Facebook Marketplace Scraper
Scrapes multiple categories and creates separate Excel reports for each
"""
import subprocess
import os
import sys

# Categories to scrape
CATEGORIES = [
    ("Electronics", "https://www.facebook.com/marketplace/charlotte/electronics?exact=false"),
    ("Entertainment", "https://www.facebook.com/marketplace/charlotte/entertainment"),
    ("Free_Items", "https://www.facebook.com/marketplace/charlotte/free"),
    ("Instruments", "https://www.facebook.com/marketplace/charlotte/instruments"),
    ("Sports", "https://www.facebook.com/marketplace/charlotte/sports"),
    ("Toys", "https://www.facebook.com/marketplace/charlotte/toys"),
    ("Apparel", "https://www.facebook.com/marketplace/charlotte/apparel"),
    ("Tools_Home_Improvements", "https://www.facebook.com/marketplace/charlotte/home-improvements/?exact=false"),
]

def scrape_category(category_name, url):
    """Scrape a category and generate its Excel report."""
    print(f"\n{'='*70}")
    print(f"📦 CATEGORY: {category_name}")
    print(f"{'='*70}")
    
    json_file = f"marketplace_{category_name.lower()}.json"
    excel_file = f"marketplace_{category_name.lower()}_report.xlsx"
    
    # Step 1: Scrape the category
    print(f"\n🔍 Step 1/3: Scraping {category_name}...")
    scrape_cmd = [
        "python",
        "Marketplace.py",
        "--url", url,
        "--limit", "100",
        "--auto-login",
        "--analyze"
    ]
    
    result = subprocess.run(scrape_cmd)
    
    if result.returncode != 0:
        print(f"⚠ Error scraping {category_name}, skipping...")
        return False
    
    # Step 2: Rename the output file
    print(f"\n📝 Step 2/3: Organizing files...")
    if os.path.exists("marketplace_listings_analyzed.json"):
        if os.path.exists(json_file):
            os.remove(json_file)
        os.rename("marketplace_listings_analyzed.json", json_file)
        print(f"✅ Saved to: {json_file}")
    else:
        print(f"⚠ No data collected for {category_name}")
        return False
    
    # Step 3: Generate Excel report
    print(f"\n📊 Step 3/3: Creating Excel report...")
    excel_cmd = [
        "python",
        "analyze_results.py",
        "--input", json_file,
        "--output", excel_file
    ]
    
    result = subprocess.run(excel_cmd)
    
    if result.returncode == 0:
        print(f"✅ Excel report created: {excel_file}")
        return True
    else:
        print(f"⚠ Error creating Excel for {category_name}")
        return False

def main():
    print(f"\n{'='*70}")
    print("🎯 MULTI-CATEGORY FACEBOOK MARKETPLACE SCRAPER")
    print(f"{'='*70}")
    print(f"\nCategories to scrape: {len(CATEGORIES)}")
    for name, _ in CATEGORIES:
        print(f"  • {name}")
    print(f"\n{'='*70}")
    
    input("\nPress Enter to start scraping all categories...")
    
    results = []
    for category_name, url in CATEGORIES:
        success = scrape_category(category_name, url)
        results.append((category_name, success))
        
        # Small delay between categories
        if category_name != CATEGORIES[-1][0]:
            print("\n⏳ Waiting 5 seconds before next category...")
            import time
            time.sleep(5)
    
    # Print summary
    print(f"\n{'='*70}")
    print("📋 FINAL SUMMARY")
    print(f"{'='*70}")
    
    successful = [name for name, success in results if success]
    failed = [name for name, success in results if not success]
    
    print(f"\n✅ Successfully completed: {len(successful)}/{len(CATEGORIES)}")
    for name in successful:
        print(f"  • {name} → marketplace_{name.lower()}_report.xlsx")
    
    if failed:
        print(f"\n⚠ Failed: {len(failed)}")
        for name in failed:
            print(f"  • {name}")
    
    print(f"\n{'='*70}")
    print("🎉 ALL DONE!")
    print(f"{'='*70}\n")

if __name__ == "__main__":
    # Set OpenAI API key
    # Set OpenAI API key from environment
    import os
    from dotenv import load_dotenv
    load_dotenv()
    
    openai_key = os.getenv('OPENAI_API_KEY')
    if not openai_key:
        print("ERROR: OPENAI_API_KEY not found in environment variables")
        return
    
    os.environ['OPENAI_API_KEY'] = openai_key
    
    main()
