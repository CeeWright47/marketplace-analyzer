# Stripe Webhook Setup Guide

## What are Webhooks?

Webhooks allow Stripe to automatically notify your application when important events happen (payments, subscription changes, etc.). This ensures your database stays in sync with Stripe.

## Events We Handle

✅ **checkout.session.completed** - Payment succeeded, subscription created
✅ **customer.subscription.updated** - Subscription renewed or modified  
✅ **customer.subscription.deleted** - Subscription cancelled/expired
✅ **invoice.payment_succeeded** - Successful recurring payment
✅ **invoice.payment_failed** - Payment failed (card declined, etc.)
✅ **customer.updated** - Customer info or payment method updated

## Setup Instructions

### For Local Testing (Development)

1. **Install Stripe CLI**
   - Download from: https://stripe.com/docs/stripe-cli
   - Or use: `winget install stripe.stripe-cli`

2. **Login to Stripe CLI**
   ```powershell
   stripe login
   ```
   This will open your browser to authenticate.

3. **Forward Webhooks to Local Server**
   ```powershell
   stripe listen --forward-to localhost:5000/stripe-webhook
   ```
   
4. **Copy the Webhook Signing Secret**
   The CLI will display something like:
   ```
   Ready! Your webhook signing secret is whsec_xxxxxxxxxxxxx
   ```
   
5. **Set the Webhook Secret**
   - Add to your environment or update `web_app_simple.py`:
   ```python
   STRIPE_WEBHOOK_SECRET = 'whsec_xxxxxxxxxxxxx'
   ```

6. **Test Webhook Events**
   In another terminal, trigger test events:
   ```powershell
   stripe trigger checkout.session.completed
   stripe trigger invoice.payment_succeeded
   stripe trigger customer.subscription.deleted
   ```

### For Production (Deployed App)

1. **Go to Stripe Dashboard**
   - Navigate to: https://dashboard.stripe.com/webhooks

2. **Add Endpoint**
   - Click "Add endpoint"
   - Endpoint URL: `https://yourdomain.com/stripe-webhook`
   - Description: "Marketplace Analyzer Subscription Events"

3. **Select Events to Listen For**
   Select these events:
   - ✅ `checkout.session.completed`
   - ✅ `customer.subscription.created`
   - ✅ `customer.subscription.updated`
   - ✅ `customer.subscription.deleted`
   - ✅ `invoice.payment_succeeded`
   - ✅ `invoice.payment_failed`
   - ✅ `customer.updated`

4. **Copy Webhook Signing Secret**
   - After creating the endpoint, click on it
   - Click "Reveal" under "Signing secret"
   - Copy the secret (starts with `whsec_`)

5. **Update Production App**
   Set environment variable:
   ```bash
   export STRIPE_WEBHOOK_SECRET=whsec_xxxxxxxxxxxxx
   ```
   
   Or update `web_app_simple.py`:
   ```python
   STRIPE_WEBHOOK_SECRET = 'whsec_xxxxxxxxxxxxx'
   ```

## What Gets Updated in Database

When webhook events are received, the following user fields are updated:

| Event | Database Updates |
|-------|------------------|
| Payment Success | `subscription_status='active'`, `subscription_start`, `subscription_end` |
| Subscription Updated | `subscription_start`, `subscription_end`, `subscription_status` |
| Subscription Cancelled | `subscription_status='cancelled'`, `subscription_plan='free'` |
| Payment Failed | `subscription_status='past_due'` |
| Card Updated | Customer record updated in Stripe (no DB change) |

## Testing the Webhook

### 1. Test with Stripe CLI (Local)

```powershell
# Start webhook listener
stripe listen --forward-to localhost:5000/stripe-webhook

# In another terminal, trigger events
stripe trigger checkout.session.completed
stripe trigger invoice.payment_succeeded
stripe trigger customer.subscription.deleted
```

### 2. Test with Real Checkout

1. Go to http://localhost:5000/subscribe
2. Select a plan
3. Use test card: `4242 4242 4242 4242`
4. Complete checkout
5. Check your terminal - you should see:
   ```
   Webhook received: checkout.session.completed
   ✓ Subscription activated for user@example.com: pro
   ```

### 3. Verify Database Updates

After successful checkout, check the user record:
- `subscription_status` should be 'active'
- `subscription_start` should be set to now
- `subscription_end` should be 30 days from now
- `stripe_customer_id` and `stripe_subscription_id` should be populated

## Troubleshooting

### "Invalid signature" error
- Make sure `STRIPE_WEBHOOK_SECRET` is correct
- Check that you're using the secret for the correct mode (test/live)
- For local testing, use the secret from `stripe listen` command

### Webhook not being called
- Verify endpoint URL is accessible
- Check Stripe Dashboard → Webhooks → Attempts for error logs
- For local testing, make sure `stripe listen` is running

### Database not updating
- Check application logs for errors
- Verify user email matches the checkout session email
- Check that events are being received (should see console logs)

### Testing subscription renewal
```powershell
# Trigger a subscription renewal event
stripe trigger customer.subscription.updated
```

## Monitoring Webhooks

### In Stripe Dashboard
1. Go to: Developers → Webhooks
2. Click on your endpoint
3. View "Recent deliveries" to see:
   - Event type
   - Success/failure status
   - Response codes
   - Retry attempts

### In Your Application
Check terminal/logs for webhook events:
```
Webhook received: checkout.session.completed
✓ Subscription activated for user@example.com: pro
```

## Security Best Practices

⚠️ **Always verify webhook signatures in production!**

The webhook endpoint verifies signatures to ensure events are from Stripe:

```python
event = stripe.Webhook.construct_event(
    payload, sig_header, STRIPE_WEBHOOK_SECRET
)
```

Without verification, anyone could send fake events to your endpoint!

## Next Steps

1. ✅ Set up webhooks for local testing using Stripe CLI
2. ✅ Test subscription flow end-to-end
3. ✅ Verify database updates correctly
4. ✅ Before going live, configure production webhook endpoint
5. ✅ Set production `STRIPE_WEBHOOK_SECRET`

## Additional Resources

- Stripe Webhooks Docs: https://stripe.com/docs/webhooks
- Stripe CLI Docs: https://stripe.com/docs/stripe-cli
- Testing Webhooks: https://stripe.com/docs/webhooks/test
