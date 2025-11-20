"""
Test Stripe Webhook Integration
Run this to verify webhooks update the database correctly
"""

import stripe
import os
from dotenv import load_dotenv
from web_app_simple import app, db, User, STRIPE_PLANS

load_dotenv()

# Use your test key
stripe.api_key = os.getenv('STRIPE_SECRET_KEY')

print("=" * 60)
print("Testing Stripe Webhook Events")
print("=" * 60)

with app.app_context():
    # Get a test user
    user = User.query.filter(User.email != 'admin@test.com').first()
    
    if not user:
        print("No test users found. Please register a user first.")
    else:
        print(f"\nTest User: {user.email}")
        print(f"Current Status: {user.subscription_status}")
        print(f"Current Plan: {user.subscription_plan}")
        
        if user.subscription_start:
            print(f"Subscription Start: {user.subscription_start}")
        if user.subscription_end:
            print(f"Subscription End: {user.subscription_end}")
        
        print("\n" + "-" * 60)
        print("To test webhooks:")
        print("-" * 60)
        
        print("\n1. Start webhook listener (in another terminal):")
        print("   stripe listen --forward-to localhost:5000/stripe-webhook")
        
        print("\n2. Copy the webhook secret (whsec_...) and update web_app_simple.py")
        
        print("\n3. Make sure Flask app is running:")
        print("   python web_app_simple.py")
        
        print("\n4. Test checkout flow:")
        print("   - Go to http://localhost:5000/subscribe")
        print("   - Select a plan")
        print("   - Use test card: 4242 4242 4242 4242")
        print("   - Complete checkout")
        
        print("\n5. Watch terminal for webhook events:")
        print("   You should see:")
        print("   - Webhook received: checkout.session.completed")
        print("   - ✓ Subscription activated for user@example.com: plan")
        
        print("\n6. Verify database updated:")
        print("   - subscription_status = 'active'")
        print("   - subscription_start = (current date)")
        print("   - subscription_end = (30 days from now)")
        print("   - stripe_customer_id and stripe_subscription_id populated")
        
        print("\n" + "-" * 60)
        print("Other test events you can trigger:")
        print("-" * 60)
        print("stripe trigger checkout.session.completed")
        print("stripe trigger invoice.payment_succeeded")
        print("stripe trigger invoice.payment_failed")
        print("stripe trigger customer.subscription.updated")
        print("stripe trigger customer.subscription.deleted")
        
        print("\n" + "=" * 60)
