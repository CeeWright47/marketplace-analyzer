# Stripe Setup Guide - Complete Step-by-Step

## Step 1: Create Stripe Account
1. Go to https://stripe.com
2. Click "Start now" or "Sign up"
3. Create your account (use your email)
4. Complete verification (takes a few minutes)

## Step 2: Create 3 Products (3-tier pricing)

You need to create **3 separate products** in Stripe:

### Product 1: Basic Plan ($9.99/month)
1. Go to **Products** → **+ Add product**
2. Fill in:
   - **Name**: Marketplace Analyzer - Basic
   - **Description**: For casual flippers - 20 searches/day
   - **Pricing model**: Standard pricing
   - **Price**: $9.99
   - **Billing period**: Monthly (Recurring)
   - **Currency**: USD
3. Click **Save product**
4. **COPY THE PRICE ID** → Example: `price_1Basic123...`

### Product 2: Pro Plan ($24.99/month) ⭐ RECOMMENDED
1. Go to **Products** → **+ Add product**
2. Fill in:
   - **Name**: Marketplace Analyzer - Pro
   - **Description**: For serious flippers - Unlimited searches
   - **Pricing model**: Standard pricing
   - **Price**: $24.99
   - **Billing period**: Monthly (Recurring)
   - **Currency**: USD
3. Click **Save product**
4. **COPY THE PRICE ID** → Example: `price_1Pro123...`

### Product 3: Power Seller Plan ($49.99/month)
1. Go to **Products** → **+ Add product**
2. Fill in:
   - **Name**: Marketplace Analyzer - Power Seller
   - **Description**: For professional resellers - All features
   - **Pricing model**: Standard pricing
   - **Price**: $49.99
   - **Billing period**: Monthly (Recurring)
   - **Currency**: USD
3. Click **Save product**
4. **COPY THE PRICE ID** → Example: `price_1Power123...`

## Step 3: Get Your API Keys

1. In Stripe Dashboard, click **"Developers"** in the left menu
2. Click **"API keys"**
3. You'll see two keys:
   - **Publishable key** (starts with `pk_test_...`)
   - **Secret key** (starts with `sk_test_...`) - Click "Reveal test key"
4. **COPY BOTH KEYS**

## Step 4: Update web_app_simple.py

Open `c:\Users\CLwri\Apps\web_app_simple.py` and replace lines 31-55 with your Stripe keys:

```python
# BEFORE (lines 31-55):
stripe.api_key = 'sk_test_YOUR_STRIPE_SECRET_KEY'
STRIPE_PUBLISHABLE_KEY = 'pk_test_YOUR_PUBLISHABLE_KEY'

STRIPE_PLANS = {
    'basic': {
        'price_id': 'price_BASIC_PLAN_ID',  # $9.99/month
        ...
    },
    'pro': {
        'price_id': 'price_PRO_PLAN_ID',  # $24.99/month
        ...
    },
    'power': {
        'price_id': 'price_POWER_PLAN_ID',  # $49.99/month
        ...
    }
}

# AFTER (replace with your actual keys):
stripe.api_key = 'sk_test_51AbC123XyZ...'  # Your SECRET key
STRIPE_PUBLISHABLE_KEY = 'pk_test_51AbC123XyZ...'  # Your PUBLISHABLE key

STRIPE_PLANS = {
    'basic': {
        'price_id': 'price_1BasicABC123...',  # Your Basic plan price ID
        'name': 'Basic Plan',
        'price': 9.99,
        'searches_per_day': 20,
        'features': ['AI-scored deals', 'Estimated resale value', 'Recommended offer price', 'Category filters']
    },
    'pro': {
        'price_id': 'price_1ProDEF456...',  # Your Pro plan price ID
        'name': 'Pro Plan',
        'price': 24.99,
        'searches_per_day': -1,  # Unlimited
        'features': ['Unlimited searches', 'New item alerts', 'AI negotiation scripts', 'Auto-scanning', 'eBay pricing comps', 'ROI scoring']
    },
    'power': {
        'price_id': 'price_1PowerGHI789...',  # Your Power plan price ID
        'name': 'Power Seller',
        'price': 49.99,
        'searches_per_day': -1,  # Unlimited
        'features': ['Real-time auto-scanning', 'SMS notifications', 'Bulk monitoring', 'Profit >$50 alerts', 'Market trends', 'Custom profit rules']
    }
}
```

## Step 5: Update subscribe.html Template

Open `c:\Users\CLwri\Apps\templates\subscribe.html` and find line 209:

```javascript
// BEFORE (line 209):
const stripe = Stripe('pk_test_YOUR_PUBLISHABLE_KEY');

// AFTER (replace with your actual publishable key):
const stripe = Stripe('pk_test_51AbC123XyZ...');
```

**Note:** This should be the SAME publishable key you used in web_app_simple.py

## Step 6: Test with Stripe Test Cards

Use these test credit cards:
- **Success**: `4242 4242 4242 4242`
- **Decline**: `4000 0000 0000 0002`
- Any future expiration date (e.g., 12/25)
- Any 3-digit CVV (e.g., 123)
- Any ZIP code (e.g., 12345)

## Step 7: Test the Flow

1. Restart your web app
2. Go to http://localhost:5000
3. Sign up for a new account
4. You'll see 3 pricing tiers:
   - **Basic**: $9.99/month (20 searches/day)
   - **Pro**: $24.99/month (Unlimited) ⭐ Recommended
   - **Power Seller**: $49.99/month (All features)
5. Click any plan button
6. Use test card: `4242 4242 4242 4242`
7. Complete checkout
8. You should be redirected to dashboard with your selected plan active!
9. Check search limits on dashboard banner

## Step 8: Monitor Payments in Stripe

1. Go to Stripe Dashboard
2. Click **"Payments"** to see test transactions
3. Click **"Customers"** to see subscriber list
4. Click **"Subscriptions"** to manage recurring billing

## Step 9: Go Live (When Ready for Real Customers)

1. In Stripe Dashboard, click **"Activate account"**
2. Complete business verification
3. Get your **LIVE** API keys (starts with `pk_live_` and `sk_live_`)
4. Replace test keys in `web_app_simple.py` and `subscribe.html`
5. Deploy to a real server (not localhost)

## Webhooks (Optional - For Advanced Features)

If you want Stripe to notify your app when subscriptions are cancelled/renewed:

1. In Stripe Dashboard → Developers → Webhooks
2. Click "Add endpoint"
3. URL: `https://yourdomain.com/webhook` (needs public URL, not localhost)
4. Select events: `customer.subscription.updated`, `customer.subscription.deleted`
5. Copy the **Signing secret** and add webhook handler to your app

## Quick Reference

**Your Keys (fill these in):**
```
Secret Key (sk_test_...):           _________________________________
Publishable Key (pk_test_...):      _________________________________
Basic Price ID (price_...):         _________________________________
Pro Price ID (price_...):           _________________________________
Power Price ID (price_...):         _________________________________
```

**Files to Update:**
- `web_app_simple.py` - Lines 31-55 (API keys + 3 price IDs)
- `templates/subscribe.html` - Line 209 (1 publishable key)

**Test it:**
- Card: 4242 4242 4242 4242
- Exp: 12/25
- CVV: 123
- ZIP: 12345

## Troubleshooting

**Error: "Invalid API Key"**
- Double-check you copied the full key (no spaces)
- Make sure you're using `sk_test_` for stripe.api_key

**Error: "No such price"**
- Verify the PRICE_ID starts with `price_`
- Make sure you created the product in Step 2

**Checkout page doesn't load**
- Check publishable key in subscribe.html
- Open browser console (F12) to see JavaScript errors

**Payment succeeds but subscription not active**
- Check the /subscription-success route in web_app_simple.py
- Make sure database is being updated correctly
