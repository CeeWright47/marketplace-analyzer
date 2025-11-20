@echo off
REM Quick run script for Facebook Marketplace scraper
REM Set environment variables in your system or create a .env file
REM The script will use environment variables: OPENAI_API_KEY, FB_EMAIL, FB_PASSWORD

set URL=https://www.facebook.com/marketplace/charlotte/electronics?exact=false
set LIMIT=100

echo ===============================================
echo Facebook Marketplace Scraper with AI Analysis
echo ===============================================
echo.
echo URL: %URL%
echo Limit: %LIMIT% listings
echo.

python Marketplace.py --url "%URL%" --limit %LIMIT% --auto-login --analyze

echo.
echo ===============================================
echo Scraping complete! Check marketplace_listings_analyzed.json
echo ===============================================
pause
