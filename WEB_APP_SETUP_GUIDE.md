# Marketplace Analyzer Pro - Web App Setup Guide

## Quick Start (Test Mode - No Real Payments)

1. **Run the web app:**
   ```
   Double-click: run_web_app.bat
   ```

2. **Open browser:**
   ```
   http://localhost:5000
   ```

3. **Create account:**
   - Click "Sign Up"
   - Enter email and password
   - You'll be redirected to subscribe page

4. **Test without Stripe (Development):**
   - The subscribe button won't work yet (needs Stripe keys)
   - For testing, manually activate subscription in database

## Full Setup with Real Payments

### Step 1: Get Stripe Account
1. Go to https://stripe.com
2. Create account
3. Verify your business

### Step 2: Create Subscription Product
1. In Stripe Dashboard → Products → Create Product
2. Name: "Marketplace Analyzer Pro"
3. Price: $29/month recurring
4. Copy the **Price ID** (starts with `price_`)

### Step 3: Get API Keys
1. Stripe Dashboard → Developers → API Keys
2. Copy:
   - **Publishable key** (starts with `pk_test_` or `pk_live_`)
   - **Secret key** (starts with `sk_test_` or `sk_live_`)

### Step 4: Update web_app_simple.py
Open `web_app_simple.py` and replace:

```python
stripe.api_key = 'sk_test_YOUR_STRIPE_SECRET_KEY'  # Your secret key here
STRIPE_PRICE_ID = 'price_YOUR_MONTHLY_PRICE_ID'    # Your price ID here
STRIPE_PUBLISHABLE_KEY = 'pk_test_YOUR_PUBLISHABLE_KEY'  # Your publishable key here
```

### Step 5: Run and Test
1. Run: `run_web_app.bat`
2. Visit: `http://localhost:5000`
3. Sign up and test subscription flow
4. Test with Stripe test cards:
   - Success: `4242 4242 4242 4242`
   - Decline: `4000 0000 0000 0002`

## How It Works

### User Flow:
1. **Visit homepage** → See landing page with features
2. **Sign up** → Create account with email/password
3. **Subscribe** → Redirected to Stripe checkout ($29/month)
4. **Pay** → Stripe processes payment
5. **Access dashboard** → Submit marketplace URLs
6. **Get results** → Download Excel files

### Behind the Scenes:
1. User submits marketplace URL
2. Background task scrapes Facebook Marketplace
3. AI analyzes each listing for profit
4. Excel file created with images
5. User downloads completed file
6. Unlimited analyses while subscribed

## Features

### For Users:
- ✅ Secure login/signup
- ✅ Stripe subscription billing
- ✅ Submit any marketplace URL
- ✅ AI profit analysis
- ✅ Download Excel with images
- ✅ View request history
- ✅ Cancel subscription anytime

### For You (Admin):
- ✅ Automatic recurring revenue
- ✅ Stripe handles all billing
- ✅ User database tracking
- ✅ Request history
- ✅ Scalable architecture

## Pricing & Revenue

### Recommended Pricing:
- $29/month - Basic tier
- $49/month - Pro tier (faster processing)
- $99/month - Agency tier (API access)

### Revenue Potential:
- 10 users = $290/month
- 50 users = $1,450/month
- 100 users = $2,900/month
- 500 users = $14,500/month

### Costs:
- OpenAI API: ~$1 per 50 listings
- Stripe fees: 2.9% + $0.30 per transaction
- Hosting: $10-50/month (DigitalOcean/Heroku)
- **Net profit per user: ~$26/month**

## Deploy to Production

### Option 1: Heroku (Easiest)
```bash
# Install Heroku CLI
# Create Procfile:
web: python web_app_simple.py

# Deploy:
git init
git add .
git commit -m "Initial commit"
heroku create your-app-name
git push heroku main
```

### Option 2: DigitalOcean
1. Create $10/month droplet
2. Install Python, dependencies
3. Use Gunicorn + Nginx
4. Setup SSL certificate
5. Configure domain

### Option 3: AWS
1. Use Elastic Beanstalk
2. Or EC2 + RDS
3. Configure load balancer
4. Add CloudFront CDN

## Marketing Ideas

### Target Audience:
- Resellers & flippers
- eBay/Mercari sellers
- Pawn shop owners
- Thrift store buyers
- Side hustle community

### Marketing Channels:
1. **YouTube** - Partner with reselling channels
2. **Facebook Groups** - Join flipping communities
3. **Reddit** - r/Flipping, r/Entrepreneur
4. **TikTok** - Money-making content
5. **SEO** - "facebook marketplace profit tool"
6. **Paid Ads** - Facebook/Google targeting resellers

### Content Ideas:
- "I made $500 using this tool in one week"
- "Find profitable deals in minutes with AI"
- "Stop guessing on marketplace items"
- Tutorial videos showing real profits

## Support

### Common Issues:

**Stripe checkout not working?**
- Check API keys are correct
- Use test mode first
- Check browser console for errors

**Scraping not working?**
- Facebook credentials correct?
- Update ChromeDriver if needed
- Check OpenAI API key

**Excel download fails?**
- Check 'results' folder exists
- Verify file permissions
- Check disk space

## Next Steps

1. ✅ Test locally with test Stripe keys
2. ✅ Create real Stripe account
3. ✅ Setup production keys
4. ✅ Deploy to hosting
5. ✅ Setup custom domain
6. ✅ Add SSL certificate
7. ✅ Start marketing!

---

**You're ready to launch a subscription business!** 🚀💰

Need help? Check Stripe documentation or Flask tutorials.
