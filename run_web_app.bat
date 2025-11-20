@echo off
echo ============================================================
echo   Marketplace Analyzer Pro - Web App
echo ============================================================
echo.
echo Starting web server on http://localhost:5000
echo.
echo IMPORTANT: Before accepting real payments:
echo 1. Sign up at https://stripe.com
echo 2. Create a $29/month subscription product
echo 3. Update the Stripe keys in web_app_simple.py
echo.
echo Press Ctrl+C to stop the server
echo ============================================================
echo.

cd /d "%~dp0"
C:\Users\CLwri\AppData\Local\Python\pythoncore-3.14-64\python.exe web_app_simple.py

pause
