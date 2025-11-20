# Environment Variables Setup Guide

## Critical: Before Running the Application

This application now uses environment variables to protect sensitive credentials. You **must** create a `.env` file before running the application.

## Quick Setup

1. **Copy the example file:**
   ```powershell
   Copy-Item .env.example .env
   ```

2. **Edit `.env` with your actual credentials:**
   - Open `.env` in your text editor
   - Replace all placeholder values with your actual credentials
   - **NEVER commit this file to Git** (it's already in `.gitignore`)

## Required Environment Variables

### Database (Required)
- `DATABASE_URL` - Your Neon PostgreSQL connection string
  - Get from: https://console.neon.tech
  - Format: `postgresql://username:password@host/database`

### Stripe Payment (Required for web app)
- `STRIPE_SECRET_KEY` - Your Stripe secret key (starts with `sk_test_`)
- `STRIPE_PUBLISHABLE_KEY` - Your Stripe publishable key (starts with `pk_test_`)
- `STRIPE_WEBHOOK_SECRET` - Webhook signing secret (starts with `whsec_`)
  - Get from: https://dashboard.stripe.com/apikeys
  - Webhook setup: https://dashboard.stripe.com/webhooks

### Facebook Credentials (Required for scraping)
- `FB_EMAIL` - Your Facebook email or phone number
- `FB_PASSWORD` - Your Facebook password

### OpenAI API (Required for AI analysis)
- `OPENAI_API_KEY` - Your OpenAI API key (starts with `sk-proj-`)
  - Get from: https://platform.openai.com/api-keys

### Email (Optional - only for web service)
- `EMAIL_USER` - Gmail address for sending emails
- `EMAIL_PASSWORD` - Gmail app password (not your regular password)
  - Setup: https://support.google.com/accounts/answer/185833

## Installation

Install the required package:
```powershell
pip install python-dotenv
```

Or install all dependencies:
```powershell
pip install -r requirements.txt
```

## Verification

To verify your environment is set up correctly:

1. Create your `.env` file with all required variables
2. Run a simple test:
   ```powershell
   python -c "from dotenv import load_dotenv; import os; load_dotenv(); print('DB:', 'OK' if os.getenv('DATABASE_URL') else 'MISSING'); print('Stripe:', 'OK' if os.getenv('STRIPE_SECRET_KEY') else 'MISSING'); print('OpenAI:', 'OK' if os.getenv('OPENAI_API_KEY') else 'MISSING')"
   ```

## Security Best Practices

✅ **DO:**
- Keep `.env` file local to your machine
- Use different credentials for development and production
- Rotate your API keys periodically
- Use Stripe test keys for development

❌ **DON'T:**
- Commit `.env` file to Git
- Share your `.env` file with others
- Hardcode credentials in source files
- Use production keys in development

## Troubleshooting

### "No module named 'dotenv'"
```powershell
pip install python-dotenv
```

### Environment variables not loading
- Check that `.env` file is in the root directory (same level as `web_app_simple.py`)
- Verify no spaces around `=` in `.env` file
- Check that variable names match exactly (case-sensitive)

### Application can't connect to database
- Verify `DATABASE_URL` is correct
- Test connection: `psql "your-connection-string-here"`
- Check Neon console for connection issues

### Stripe errors
- Verify you're using TEST keys (start with `sk_test_` and `pk_test_`)
- Check keys are from the same Stripe account
- Ensure webhook secret matches your endpoint

## Migration from Old Code

If you previously had hardcoded credentials in the code, they have been removed for security. You must now:

1. Create `.env` file from `.env.example`
2. Add all your credentials to `.env`
3. Install `python-dotenv` if not already installed
4. Run the application - it will load from `.env` automatically

## Getting Help

If you encounter issues:
1. Check this guide first
2. Verify all required variables are in `.env`
3. Test each service (database, Stripe, OpenAI) individually
4. Check application logs for specific error messages
