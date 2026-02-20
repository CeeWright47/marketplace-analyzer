#!/bin/bash
# Playwright Setup Script
# Run this after installing Python dependencies

echo "🎭 Setting up Playwright for Marketplace Analyzer Pro..."

# Check if playwright is installed
if ! python -c "import playwright" 2>/dev/null; then
    echo "❌ Playwright not found. Installing..."
    pip install playwright==1.40.0
fi

echo "📦 Installing Chromium browser..."
playwright install chromium

echo "🔧 Installing system dependencies..."
playwright install-deps chromium

echo "✅ Playwright setup complete!"
echo ""
echo "Next steps:"
echo "1. Set up your .env file with credentials"
echo "2. Run: python web_app_simple.py"
echo ""
echo "For Docker deployment:"
echo "  docker build -t marketplace-analyzer-pro ."
echo "  docker run -p 5000:5000 --env-file .env marketplace-analyzer-pro"
