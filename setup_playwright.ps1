# Playwright Setup Script for Windows
# Run this after installing Python dependencies

Write-Host "🎭 Setting up Playwright for Marketplace Analyzer Pro..." -ForegroundColor Cyan

# Check if playwright is installed
try {
    python -c "import playwright" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Playwright not found"
    }
} catch {
    Write-Host "❌ Playwright not found. Installing..." -ForegroundColor Yellow
    pip install playwright==1.40.0
}

Write-Host "📦 Installing Chromium browser..." -ForegroundColor Cyan
playwright install chromium

Write-Host "🔧 Installing system dependencies (if needed)..." -ForegroundColor Cyan
playwright install-deps chromium

Write-Host ""
Write-Host "✅ Playwright setup complete!" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "1. Set up your .env file with credentials"
Write-Host "2. Run: python web_app_simple.py"
Write-Host ""
Write-Host "For Docker deployment:" -ForegroundColor Yellow
Write-Host "  docker build -t marketplace-analyzer-pro ."
Write-Host "  docker run -p 5000:5000 --env-file .env marketplace-analyzer-pro"
