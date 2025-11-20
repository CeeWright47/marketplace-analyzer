# Stripe Setup Guide for Marketplace Analyzer

## Step 1: Create Stripe Account
1. Go to https://stripe.com
2. Click "Start now" or "Sign up"
3. Create your account with email/password
4. Complete business information

## Step 2: Get Your API Keys

### For Testing (Start Here):
1. Log into Stripe Dashboard: https://dashboard.stripe.com
2. Make sure you're in **TEST MODE** (toggle in top right)
3. Go to: Developers → API keys
4. Copy these keys:
   - **Publishable key**: Starts with `pk_test_...`
   - **Secret key**: Starts with `sk_test_...` (click "Reveal test key")

### For Production (After Testing):
1. Toggle to **LIVE MODE** in Stripe Dashboard
2. Go to: Developers → API keys
3. Copy live keys:
   - **Publishable key**: Starts with `pk_live_...`
   - **Secret key**: Starts with `sk_live_...`

## Step 3: Create Products & Prices in Stripe

### Option A: Create via Stripe Dashboard (Recommended)
1. Go to: Products → Add product
2. Create 3 products:

#### Product 1: Basic Plan
- Name: `Marketplace Analyzer - Basic`
- Price: `$9.99`
- Billing: `Recurring monthly`
- Click "Add product"
- **Copy the Price ID** (starts with `price_...`)

#### Product 2: Pro Plan
- Name: `Marketplace Analyzer - Pro`
- Price: `$24.99`
- Billing: `Recurring monthly`
- Click "Add product"
- **Copy the Price ID**

#### Product 3: Power Seller Plan
- Name: `Marketplace Analyzer - Power`
- Price: `$49.99`
- Billing: `Recurring monthly`
- Click "Add product"
- **Copy the Price ID**

### Option B: Create via API (Advanced)
Run these commands in your Python terminal after updating the Stripe secret key:

```python
import stripe
stripe.api_key = 'sk_test_YOUR_SECRET_KEY'

# Create Basic Plan
basic = stripe.Product.create(name="Marketplace Analyzer - Basic")
basic_price = stripe.Price.create(
    product=basic.id,
    unit_amount=999,  # $9.99 in cents
    currency='usd',
    recurring={'interval': 'month'}
)
print(f"Basic Price ID: {basic_price.id}")

# Create Pro Plan
pro = stripe.Product.create(name="Marketplace Analyzer - Pro")
pro_price = stripe.Price.create(
    product=pro.id,
    unit_amount=2499,  # $24.99 in cents
    currency='usd',
    recurring={'interval': 'month'}
)
print(f"Pro Price ID: {pro_price.id}")

# Create Power Plan
power = stripe.Product.create(name="Marketplace Analyzer - Power")
power_price = stripe.Price.create(
    product=power.id,
    unit_amount=4999,  # $49.99 in cents
    currency='usd',
    recurring={'interval': 'month'}
)
print(f"Power Price ID: {power_price.id}")
```

## Step 4: Update Your Application

After getting your keys and price IDs, update `web_app_simple.py`:

1. Replace `sk_test_YOUR_STRIPE_SECRET_KEY` with your actual secret key
2. Replace `pk_test_YOUR_PUBLISHABLE_KEY` with your actual publishable key
3. Replace `price_BASIC_PLAN_ID` with the Basic plan price ID
4. Replace `price_PRO_PLAN_ID` with the Pro plan price ID
5. Replace `price_POWER_PLAN_ID` with the Power plan price ID

## Step 5: Test Payment Flow

1. Restart your Flask application
2. Go to http://localhost:5000
3. Register/login as a user
4. Click "Upgrade for Unlimited"
5. Select a plan (Basic/Pro/Power)
6. Use Stripe test card: `4242 4242 4242 4242`
   - Expiry: Any future date (e.g., 12/25)
   - CVC: Any 3 digits (e.g., 123)
   - ZIP: Any 5 digits (e.g., 12345)
7. Complete checkout
8. Verify subscription is activated in dashboard

## Step 6: Stripe Test Cards

Use these test cards in TEST MODE:

| Card Number         | Result                    |
|---------------------|---------------------------|
| 4242 4242 4242 4242 | Successful payment        |
| 4000 0000 0000 9995 | Payment declined          |
| 4000 0025 0000 3155 | Requires authentication   |

Always use:
- **Expiry**: Any future date
- **CVC**: Any 3 digits
- **ZIP**: Any 5 digits

## Step 7: Set Up Webhooks (Important!)

Webhooks notify your app when subscription events occur (renewal, cancellation, etc.)

1. Go to: Developers → Webhooks
2. Click "Add endpoint"
3. Endpoint URL: `https://your-domain.com/stripe-webhook`
4. Select events to listen for:
   - `checkout.session.completed`
   - `customer.subscription.updated`
   - `customer.subscription.deleted`
5. Click "Add endpoint"
6. **Copy the webhook signing secret** (starts with `whsec_...`)
7. Add to your app (we'll implement the webhook handler)

## Step 8: Go Live

When ready for production:
1. Complete Stripe account verification
2. Toggle to LIVE MODE in Stripe
3. Get live API keys
4. Update your application with live keys
5. Test with real card (small amount)
6. Update webhook endpoint to production URL

## Troubleshooting

### "Invalid API Key" error
- Make sure you copied the entire key (starts with `sk_test_` or `pk_test_`)
- Check for extra spaces before/after the key

### "No such price" error
- Verify price IDs are correct (start with `price_`)
- Make sure you're using TEST price IDs in test mode
- Create products in the same mode (test/live) as your API keys

### Payment not completing
- Check browser console for JavaScript errors
- Verify Stripe.js is loading correctly
- Check network tab for failed API calls

## Security Notes

⚠️ **NEVER commit your live API keys to GitHub!**
- Use environment variables for production
- Keep `.env` in `.gitignore`
- Rotate keys if accidentally exposed

## Need Help?

- Stripe Docs: https://stripe.com/docs
- Stripe Support: https://support.stripe.com
- Test your integration: https://dashboard.stripe.com/test/payments
