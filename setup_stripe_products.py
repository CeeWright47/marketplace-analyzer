"""
Stripe Product Setup Script
Run this script to automatically create your subscription products in Stripe
"""

import stripe
import os
from dotenv import load_dotenv

load_dotenv()

# STEP 1: UPDATE THIS WITH YOUR STRIPE SECRET KEY
# Get it from: https://dashboard.stripe.com/test/apikeys
stripe.api_key = os.getenv('STRIPE_SECRET_KEY')

if not stripe.api_key:
    print("ERROR: STRIPE_SECRET_KEY not found in environment variables")
    print("Please set it in your .env file or environment")
    exit(1)

print("=" * 60)
print("Marketplace Analyzer - Stripe Product Setup")
print("=" * 60)
print()

try:
    # Test the API key
    print("Testing Stripe connection...")
    stripe.Account.retrieve()
    print("✓ Connected to Stripe successfully!\n")
    
    # Create Basic Plan
    print("Creating Basic Plan ($9.99/month)...")
    basic_product = stripe.Product.create(
        name="Marketplace Analyzer - Basic",
        description="20 searches per day with unlimited items per search"
    )
    basic_price = stripe.Price.create(
        product=basic_product.id,
        unit_amount=999,  # $9.99 in cents
        currency='usd',
        recurring={'interval': 'month'}
    )
    print(f"✓ Basic Plan created!")
    print(f"  Product ID: {basic_product.id}")
    print(f"  Price ID: {basic_price.id}\n")
    
    # Create Pro Plan
    print("Creating Pro Plan ($24.99/month)...")
    pro_product = stripe.Product.create(
        name="Marketplace Analyzer - Pro",
        description="Unlimited searches with AI negotiation scripts and alerts"
    )
    pro_price = stripe.Price.create(
        product=pro_product.id,
        unit_amount=2499,  # $24.99 in cents
        currency='usd',
        recurring={'interval': 'month'}
    )
    print(f"✓ Pro Plan created!")
    print(f"  Product ID: {pro_product.id}")
    print(f"  Price ID: {pro_price.id}\n")
    
    # Create Power Plan
    print("Creating Power Seller Plan ($49.99/month)...")
    power_product = stripe.Product.create(
        name="Marketplace Analyzer - Power Seller",
        description="Real-time scanning, SMS alerts, and custom profit rules"
    )
    power_price = stripe.Price.create(
        product=power_product.id,
        unit_amount=4999,  # $49.99 in cents
        currency='usd',
        recurring={'interval': 'month'}
    )
    print(f"✓ Power Seller Plan created!")
    print(f"  Product ID: {power_product.id}")
    print(f"  Price ID: {power_price.id}\n")
    
    print("=" * 60)
    print("SUCCESS! All products created.")
    print("=" * 60)
    print()
    print("Now update web_app_simple.py with these Price IDs:")
    print()
    print(f"'basic': {{'price_id': '{basic_price.id}', ...}},")
    print(f"'pro': {{'price_id': '{pro_price.id}', ...}},")
    print(f"'power': {{'price_id': '{power_price.id}', ...}},")
    print()
    print("You can also view these in your Stripe Dashboard:")
    print("https://dashboard.stripe.com/test/products")
    print()
    
except stripe.error.AuthenticationError:
    print("❌ ERROR: Invalid API key")
    print("Please update stripe.api_key in this script with your actual key")
    print("Get it from: https://dashboard.stripe.com/test/apikeys")
except Exception as e:
    print(f"❌ ERROR: {e}")
    print()
    print("Make sure:")
    print("1. You have a Stripe account")
    print("2. You're using a valid API key")
    print("3. You have internet connection")
