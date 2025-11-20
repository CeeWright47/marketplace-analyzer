import json
import pandas as pd
import re
import os
import time
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup

def init_driver(headless=True):
    """Initialize Chrome driver for eBay scraping."""
    opts = webdriver.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-bam")
    service = Service()
    driver = webdriver.Chrome(service=service, options=opts)
    return driver

def search_ebay_sold(item_title, driver):
    """Search eBay for sold/completed listings of similar items."""
    try:
        # Clean up title for search
        search_query = item_title.replace("$", "").strip()
        # Remove location info
        search_query = re.sub(r'\b(Charlotte|NC|Concord|Matthews|Fort Mill|SC)\b', '', search_query, flags=re.IGNORECASE)
        # Take first 60 chars for search
        search_query = search_query[:60].strip()
        
        # eBay sold listings URL
        search_url = f"https://www.ebay.com/sch/i.html?_nkw={search_query}&_sacat=0&LH_Sold=1&LH_Complete=1&_sop=13"
        
        driver.get(search_url)
        time.sleep(3)
        
        # Get page source and parse with BeautifulSoup
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        
        # Find sold items
        items = soup.find_all('div', {'class': 's-item__info'})[:5]  # Get top 5 sold items
        
        sold_prices = []
        for item in items:
            price_elem = item.find('span', {'class': 's-item__price'})
            if price_elem:
                price_text = price_elem.get_text()
                # Extract price
                match = re.search(r'\$[\d,]+\.?\d*', price_text)
                if match:
                    price = match.group()
                    sold_prices.append(price)
        
        if sold_prices:
            return {
                'sold_count': len(sold_prices),
                'sold_prices': sold_prices,
                'avg_sold_price': calculate_avg_price(sold_prices),
                'ebay_url': search_url
            }
        else:
            return {
                'sold_count': 0,
                'sold_prices': [],
                'avg_sold_price': 'No data',
                'ebay_url': search_url
            }
    
    except Exception as e:
        return {
            'sold_count': 0,
            'sold_prices': [],
            'avg_sold_price': f'Error: {str(e)}',
            'ebay_url': ''
        }

def calculate_avg_price(price_list):
    """Calculate average from list of price strings."""
    prices = []
    for p in price_list:
        cleaned = re.sub(r'[^0-9.]', '', p)
        try:
            prices.append(float(cleaned))
        except:
            continue
    
    if prices:
        avg = sum(prices) / len(prices)
        return f"${avg:.2f}"
    return "N/A"

def clean_price(price_str):
    """Convert price string to float."""
    if not price_str:
        return 0
    cleaned = re.sub(r'[^0-9.]', '', price_str)
    try:
        return float(cleaned)
    except:
        return 0

def extract_verdict(analysis_text):
    """Extract verdict from AI analysis."""
    if not analysis_text:
        return "UNKNOWN"
    
    text = analysis_text.upper()
    if "GOOD DEAL" in text or "EXCELLENT" in text or "GREAT DEAL" in text:
        return "GOOD DEAL"
    elif "OVERPRICED" in text or "TOO HIGH" in text or "EXPENSIVE" in text:
        return "OVERPRICED"
    elif "FAIR" in text or "REASONABLE" in text:
        return "FAIR"
    else:
        return "UNKNOWN"

def calculate_profit_from_ebay(asking_price, ebay_avg):
    """Calculate profit based on eBay average."""
    asking = clean_price(asking_price)
    ebay_price = clean_price(ebay_avg)
    
    if asking and ebay_price:
        profit = ebay_price - asking
        profit_pct = (profit / asking) * 100
        return f"${profit:.0f} ({profit_pct:.0f}%)"
    return "N/A"

def create_enhanced_report(json_file="marketplace_listings_analyzed.json", output_file="marketplace_ebay_report.xlsx"):
    """Create Excel report with eBay sold data."""
    
    # Load JSON
    with open(json_file, 'r', encoding='utf-8') as f:
        listings = json.load(f)
    
    print(f"\n{'='*60}")
    print("🔍 SEARCHING EBAY FOR SOLD LISTINGS...")
    print(f"{'='*60}\n")
    
    # Initialize driver
    driver = init_driver(headless=True)
    
    data = []
    for idx, listing in enumerate(listings):
        title = listing.get('title') or listing.get('raw_text', 'No title')
        if len(title) > 100:
            title = title[:100]
        
        asking_price = listing.get('price', 'N/A')
        ai_data = listing.get('ai_analysis', {})
        analysis = ai_data.get('profitability_assessment', '')
        verdict = extract_verdict(analysis)
        
        print(f"[{idx+1}/{len(listings)}] Searching eBay for: {title[:50]}...")
        
        # Search eBay
        ebay_data = search_ebay_sold(title, driver)
        
        # Format sold prices
        sold_prices_str = ", ".join(ebay_data['sold_prices'][:3]) if ebay_data['sold_prices'] else "No data"
        
        # Calculate profit
        profit_calc = calculate_profit_from_ebay(asking_price, ebay_data['avg_sold_price'])
        
        data.append({
            'Rank': idx + 1,
            'Verdict': verdict,
            'Title': title,
            'Asking Price': asking_price,
            'eBay Avg Sold': ebay_data['avg_sold_price'],
            'Recent Sold Prices': sold_prices_str,
            'Items Found': ebay_data['sold_count'],
            'Estimated Profit': profit_calc,
            'AI Analysis': analysis,
            'FB URL': listing.get('url', ''),
            'eBay Search': ebay_data['ebay_url'],
        })
        
        time.sleep(2)  # Be nice to eBay
    
    driver.quit()
    
    # Create DataFrame
    df = pd.DataFrame(data)
    
    # Sort by estimated profit
    df['Profit_Numeric'] = df['Estimated Profit'].apply(lambda x: clean_price(str(x).split('(')[0]) if x != 'N/A' else 0)
    df = df.sort_values('Profit_Numeric', ascending=False).reset_index(drop=True)
    df['Rank'] = range(1, len(df) + 1)
    df = df.drop('Profit_Numeric', axis=1)
    
    # Create Excel
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='eBay Analysis', index=False)
        
        workbook = writer.book
        worksheet = writer.sheets['eBay Analysis']
        
        # Set column widths
        worksheet.column_dimensions['A'].width = 6
        worksheet.column_dimensions['B'].width = 15
        worksheet.column_dimensions['C'].width = 50
        worksheet.column_dimensions['D'].width = 12
        worksheet.column_dimensions['E'].width = 15
        worksheet.column_dimensions['F'].width = 30
        worksheet.column_dimensions['G'].width = 12
        worksheet.column_dimensions['H'].width = 18
        worksheet.column_dimensions['I'].width = 80
        worksheet.column_dimensions['J'].width = 15
        worksheet.column_dimensions['K'].width = 15
        
        # Make URLs clickable
        from openpyxl.styles import PatternFill, Font
        
        green_fill = PatternFill(start_color='90EE90', end_color='90EE90', fill_type='solid')
        yellow_fill = PatternFill(start_color='FFFFE0', end_color='FFFFE0', fill_type='solid')
        red_fill = PatternFill(start_color='FFB6C1', end_color='FFB6C1', fill_type='solid')
        
        for idx, row in enumerate(worksheet.iter_rows(min_row=2, max_row=len(df)+1), start=2):
            verdict = df.iloc[idx-2]['Verdict']
            
            # Color code
            if verdict == "GOOD DEAL":
                fill = green_fill
            elif verdict == "FAIR":
                fill = yellow_fill
            else:
                fill = red_fill
            
            row[1].fill = fill
            
            # Make URLs clickable
            fb_url = df.iloc[idx-2]['FB URL']
            ebay_url = df.iloc[idx-2]['eBay Search']
            
            if fb_url:
                row[9].hyperlink = fb_url
                row[9].value = "View FB"
                row[9].style = "Hyperlink"
            
            if ebay_url:
                row[10].hyperlink = ebay_url
                row[10].value = "View eBay"
                row[10].style = "Hyperlink"
    
    # Print summary
    print(f"\n{'='*60}")
    print("📊 EBAY ANALYSIS COMPLETE")
    print(f"{'='*60}")
    print(f"Total items analyzed: {len(df)}")
    print(f"\n💰 TOP 5 PROFIT OPPORTUNITIES (based on eBay sold data):")
    for idx, row in df.head(5).iterrows():
        print(f"  {idx+1}. {row['Title'][:50]}")
        print(f"     Asking: {row['Asking Price']} → eBay Avg: {row['eBay Avg Sold']} → Profit: {row['Estimated Profit']}")
    
    print(f"\n✅ Report saved to: {output_file}")
    print(f"{'='*60}\n")

if __name__ == "__main__":
    try:
        create_enhanced_report()
    except FileNotFoundError:
        print("ERROR: marketplace_listings_analyzed.json not found")
    except Exception as e:
        print(f"ERROR: {e}")
