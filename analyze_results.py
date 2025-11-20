import json
import pandas as pd
import re
from openai import OpenAI
import os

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

def extract_resale_value(analysis_text):
    """Extract estimated resale value from AI analysis."""
    if not analysis_text:
        return "Unknown"
    
    # Look for price patterns like $300-400, $500-$600, etc.
    patterns = [
        r'\$(\d+,?\d*)\s*-\s*\$?(\d+,?\d*)',  # $300-$400
        r'\$(\d+,?\d*)\s+to\s+\$?(\d+,?\d*)',  # $300 to $400
        r'typically.*?\$(\d+,?\d*)',  # typically $400
        r'resell.*?\$(\d+,?\d*)-?\$?(\d+,?\d*)?',  # resell for $400 or $400-500
        r'worth.*?\$(\d+,?\d*)-?\$?(\d+,?\d*)?',   # worth $400 or $400-500
        r'market value.*?\$(\d+,?\d*)-?\$?(\d+,?\d*)?',  # market value $400
    ]
    
    for pattern in patterns:
        match = re.search(pattern, analysis_text, re.IGNORECASE)
        if match:
            groups = [g for g in match.groups() if g]
            if len(groups) >= 2:
                return f"${groups[0]}-${groups[1]}"
            elif len(groups) == 1:
                return f"~${groups[0]}"
    
    return "See Analysis"

def calculate_profit_range(asking_price, resale_value, analysis_text):
    """Calculate potential profit range."""
    asking = clean_price(asking_price)
    
    if not asking or asking == 0:
        return "Unknown"
    
    # Try to extract numeric resale value
    if "$" in str(resale_value):
        nums = re.findall(r'\d+,?\d*', str(resale_value))
        if len(nums) >= 2:
            low = float(nums[0].replace(',', ''))
            high = float(nums[1].replace(',', ''))
            profit_low = low - asking
            profit_high = high - asking
            return f"${profit_low:.0f} to ${profit_high:.0f}"
        elif len(nums) == 1:
            resale = float(nums[0].replace(',', ''))
            profit = resale - asking
            return f"~${profit:.0f}"
    
    return "See Analysis"

def calculate_target_offer(asking_price, verdict):
    """Calculate suggested offer price."""
    asking = clean_price(asking_price)
    
    if not asking or asking == 0:
        return "N/A"
    
    if verdict == "GOOD DEAL":
        # Offer 85-90% of asking for good deals
        offer = asking * 0.87
        return f"${offer:.0f} (13% off)"
    elif verdict == "FAIR":
        # Offer 70-75% for fair deals
        offer = asking * 0.72
        return f"${offer:.0f} (28% off)"
    elif verdict == "OVERPRICED":
        # Offer 50-60% for overpriced
        offer = asking * 0.55
        return f"${offer:.0f} (45% off)"
    else:
        return "N/A"

def extract_profit_score(analysis_text):
    """Score profitability 1-10 based on AI analysis."""
    verdict = extract_verdict(analysis_text)
    
    if verdict == "GOOD DEAL":
        return 8
    elif verdict == "FAIR":
        return 5
    elif verdict == "OVERPRICED":
        return 2
    else:
        return 0

def clean_price(price_str):
    """Convert price string to float."""
    if not price_str:
        return 0
    # Remove currency symbols and commas
    cleaned = re.sub(r'[^0-9.]', '', price_str)
    try:
        return float(cleaned)
    except:
        return 0

def create_excel_report(json_file="marketplace_listings_analyzed.json", output_file="marketplace_report.xlsx"):
    """Convert JSON to Excel with profitability rankings."""
    
    # Load JSON data
    with open(json_file, 'r', encoding='utf-8') as f:
        listings = json.load(f)
    
    # Prepare data for DataFrame
    data = []
    for listing in listings:
        # Get AI analysis
        ai_data = listing.get('ai_analysis', {})
        analysis = ai_data.get('profitability_assessment', '')
        error = ai_data.get('error', '')
        
        # Extract title
        title = listing.get('title') or listing.get('raw_text', 'No title')
        if len(title) > 100:
            title = title[:100] + "..."
        
        # Get verdict and calculations
        verdict = extract_verdict(analysis) if analysis else "ERROR"
        profit_score = extract_profit_score(analysis) if analysis else 0
        resale_value = extract_resale_value(analysis)
        asking_price = listing.get('price', 'N/A')
        target_offer = calculate_target_offer(asking_price, verdict)
        profit_range = calculate_profit_range(asking_price, resale_value, analysis)
        
        data.append({
            'Rank': 0,  # Will be calculated after sorting
            'Verdict': verdict,
            'Profit Score': profit_score,
            'Title': title,
            'Asking Price': asking_price,
            'Resale Value': resale_value,
            'Target Offer': target_offer,
            'Profit Range': profit_range,
            'AI Analysis': analysis if analysis else error,
            'URL': listing.get('url', ''),
            'Image': listing.get('image', ''),
            'Price (Numeric)': clean_price(asking_price),
        })
    
    # Create DataFrame
    df = pd.DataFrame(data)
    
    # Sort by profit score (highest first)
    df = df.sort_values('Profit Score', ascending=False).reset_index(drop=True)
    
    # Add rank numbers
    df['Rank'] = range(1, len(df) + 1)
    
    # Reorder columns
    df = df[['Rank', 'Verdict', 'Profit Score', 'Title', 'Asking Price', 'Resale Value', 
             'Target Offer', 'Profit Range', 'AI Analysis', 'URL', 'Image', 'Price (Numeric)']]
    
    # Create Excel writer with formatting
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        # Write main sheet
        df.to_excel(writer, sheet_name='All Listings', index=False)
        
        # Get workbook and worksheet
        workbook = writer.book
        worksheet = writer.sheets['All Listings']
        
        # Set column widths
        worksheet.column_dimensions['A'].width = 6   # Rank
        worksheet.column_dimensions['B'].width = 15  # Verdict
        worksheet.column_dimensions['C'].width = 12  # Score
        worksheet.column_dimensions['D'].width = 50  # Title
        worksheet.column_dimensions['E'].width = 12  # Asking Price
        worksheet.column_dimensions['F'].width = 15  # Resale Value
        worksheet.column_dimensions['G'].width = 18  # Target Offer
        worksheet.column_dimensions['H'].width = 18  # Profit Range
        worksheet.column_dimensions['I'].width = 80  # Analysis
        worksheet.column_dimensions['J'].width = 15  # URL
        
        # Make URLs clickable hyperlinks
        for idx, row in enumerate(worksheet.iter_rows(min_row=2, max_row=len(df)+1), start=2):
            url_cell = row[9]  # URL column (J)
            url = df.iloc[idx-2]['URL']
            if url:
                url_cell.hyperlink = url
                url_cell.value = "View Listing"
                url_cell.style = "Hyperlink"
        
        # Color code by verdict
        from openpyxl.styles import PatternFill, Font
        
        green_fill = PatternFill(start_color='90EE90', end_color='90EE90', fill_type='solid')
        yellow_fill = PatternFill(start_color='FFFFE0', end_color='FFFFE0', fill_type='solid')
        red_fill = PatternFill(start_color='FFB6C1', end_color='FFB6C1', fill_type='solid')
        gray_fill = PatternFill(start_color='D3D3D3', end_color='D3D3D3', fill_type='solid')
        
        # Apply formatting to each row
        for idx, row in enumerate(worksheet.iter_rows(min_row=2, max_row=len(df)+1), start=2):
            verdict = df.iloc[idx-2]['Verdict']
            
            if verdict == "GOOD DEAL":
                fill = green_fill
            elif verdict == "FAIR":
                fill = yellow_fill
            elif verdict == "OVERPRICED":
                fill = red_fill
            else:
                fill = gray_fill
            
            # Apply fill to verdict and score columns
            row[1].fill = fill  # Verdict column
            row[2].fill = fill  # Score column
        
        # Create filtered sheets
        good_deals = df[df['Verdict'] == 'GOOD DEAL'].reset_index(drop=True)
        if not good_deals.empty:
            good_deals.to_excel(writer, sheet_name='Good Deals', index=False)
        
        fair_deals = df[df['Verdict'] == 'FAIR'].reset_index(drop=True)
        if not fair_deals.empty:
            fair_deals.to_excel(writer, sheet_name='Fair Deals', index=False)
        
        overpriced = df[df['Verdict'] == 'OVERPRICED'].reset_index(drop=True)
        if not overpriced.empty:
            overpriced.to_excel(writer, sheet_name='Overpriced', index=False)
    
    # Print summary
    print("\n" + "="*60)
    print("MARKETPLACE ANALYSIS REPORT")
    print("="*60)
    print(f"Total listings analyzed: {len(df)}")
    print(f"\n📊 Breakdown:")
    print(f"  🟢 Good Deals: {len(df[df['Verdict'] == 'GOOD DEAL'])}")
    print(f"  🟡 Fair Deals: {len(df[df['Verdict'] == 'FAIR'])}")
    print(f"  🔴 Overpriced: {len(df[df['Verdict'] == 'OVERPRICED'])}")
    print(f"  ⚪ Errors/Unknown: {len(df[df['Verdict'].isin(['ERROR', 'UNKNOWN'])])}")
    
    print(f"\n💎 TOP 5 BEST DEALS:")
    for idx, row in good_deals.head(5).iterrows():
        print(f"  {idx+1}. {row['Title'][:60]} - {row['Asking Price']} → {row['Resale Value']}")
    
    print(f"\n✅ Report saved to: {output_file}")
    print("="*60)
    
    return df

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Convert marketplace JSON to Excel report')
    parser.add_argument('--input', default='marketplace_listings_analyzed.json', help='Input JSON file')
    parser.add_argument('--output', default='marketplace_report.xlsx', help='Output Excel file')
    args = parser.parse_args()
    
    try:
        df = create_excel_report(args.input, args.output)
    except FileNotFoundError:
        print(f"ERROR: Could not find {args.input}")
        print("Make sure you've run the scraper with --analyze first")
    except Exception as e:
        print(f"ERROR: {e}")
