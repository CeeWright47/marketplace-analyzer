# Quick Guide: Push to GitHub

## Step 1: Install Git
1. Download Git for Windows: https://git-scm.com/download/win
2. Run the installer (use default options)
3. Restart PowerShell after installation

## Step 2: Configure Git (first time only)
```powershell
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"
```

## Step 3: Create GitHub Repository
1. Go to https://github.com/new
2. Repository name: `marketplace-analyzer` (or whatever you prefer)
3. Description: "AI-powered Facebook Marketplace analyzer"
4. Set to **Private** (recommended - has sensitive code)
5. Do NOT check "Initialize with README"
6. Click "Create repository"

## Step 4: Push Your Code
```powershell
cd C:\Users\CLwri\Apps

# Initialize git
git init

# Add all files
git add .

# Create first commit
git commit -m "Initial commit: Marketplace Analyzer Pro"

# Connect to GitHub (replace YOUR_USERNAME with your GitHub username)
git remote add origin https://github.com/YOUR_USERNAME/marketplace-analyzer.git

# Push to GitHub
git branch -M main
git push -u origin main
```

## Step 5: Authentication
When you push, GitHub will ask for credentials:
- Username: your GitHub username
- Password: use a **Personal Access Token** (NOT your password)

### How to create a Personal Access Token:
1. Go to https://github.com/settings/tokens
2. Click "Generate new token (classic)"
3. Select scope: `repo` (full control of private repositories)
4. Click "Generate token"
5. **Copy the token** (you won't see it again!)
6. Use this token as your password when pushing

## IMPORTANT: Before Pushing!
Remove sensitive data from `web_app_simple.py`:
- Line 34: Database connection string
- Line 52-54: Stripe keys
- Line 59: OpenAI API key
- Line 60-61: Facebook credentials

Replace with environment variables or placeholders:
```python
DATABASE_URL = os.getenv('DATABASE_URL', 'your_database_url_here')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', 'your_openai_key_here')
```

## Alternative: Use GitHub Desktop (Easier)
1. Download: https://desktop.github.com/
2. Install and sign in
3. Click "Add Local Repository" → Select C:\Users\CLwri\Apps
4. Click "Publish repository"
5. Choose public/private
6. Click "Publish"

Much simpler - no command line needed!
