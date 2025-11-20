"""
Facebook Marketplace Analyzer - Subscription Web App
Simple login + Stripe subscription + Direct Excel downloads
"""

from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import stripe
import secrets
import os
import sys
from datetime import datetime, timedelta, timezone
import threading
import time
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)

# Database Configuration
# Option 1: SQLite (default, for local development)
# Option 2: Neon Postgres (recommended for production)
# To use Neon: Set DATABASE_URL environment variable or replace the line below

# DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///marketplace_users.db')

# Neon Postgres (Production)
DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///marketplace_users.db')

app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Connection pooling for Postgres (optional, improves performance)
if DATABASE_URL.startswith('postgresql://'):
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
        'pool_size': 10,
        'pool_pre_ping': True,  # Enable connection health checks
        'pool_recycle': 300,    # Recycle connections after 5 minutes
        'pool_recycle': 3600,
        'pool_pre_ping': True,
    }

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Stripe configuration
stripe.api_key = os.getenv('STRIPE_SECRET_KEY')
STRIPE_PUBLISHABLE_KEY = os.getenv('STRIPE_PUBLISHABLE_KEY')
STRIPE_WEBHOOK_SECRET = os.getenv('STRIPE_WEBHOOK_SECRET', '')

# Pricing Plans
STRIPE_PLANS = {
    'free': {
        'price_id': None,  # No payment required
        'name': 'Free Trial',
        'price': 0,
        'searches_per_day': 1,
        'max_results': 10,  # Only returns 10 items
        'features': ['1 search per day', '10 items per search', 'AI-scored deals', 'Basic filtering']
    },
    'basic': {
        'price_id': 'price_1SVe5hGXxkb5937g9NeQhqOa',
        'name': 'Basic Plan',
        'price': 9.99,
        'searches_per_day': 20,
        'max_results': -1,  # Unlimited results
        'features': ['20 searches per day', 'Unlimited items', 'AI-scored deals', 'Estimated resale value', 'Recommended offer price', 'Category filters']
    },
    'pro': {
        'price_id': 'price_1SVe5iGXxkb5937g8al6u8qO',
        'name': 'Pro Plan',
        'price': 24.99,
        'searches_per_day': -1,  # Unlimited
        'max_results': -1,  # Unlimited results
        'features': ['Unlimited searches', 'Unlimited items', 'New item alerts', 'AI negotiation scripts', 'Auto-scanning', 'eBay pricing comps', 'ROI scoring']
    },
    'power': {
        'price_id': 'price_1SVe5iGXxkb5937gxnb1SkEK',
        'name': 'Power Seller',
        'price': 49.99,
        'searches_per_day': -1,  # Unlimited
        'max_results': -1,  # Unlimited results
        'features': ['Unlimited searches', 'Unlimited items', 'Real-time auto-scanning', 'SMS notifications', 'Bulk monitoring', 'Profit >$50 alerts', 'Market trends', 'Custom profit rules']
    }
}

# Facebook & OpenAI credentials
FB_EMAIL = os.getenv('FB_EMAIL')
FB_PASSWORD = os.getenv('FB_PASSWORD')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')


# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    subscription_status = db.Column(db.String(20), default='inactive')  # inactive, active, cancelled, past_due
    subscription_plan = db.Column(db.String(20), default='basic')  # basic, pro, power
    subscription_start = db.Column(db.DateTime)  # When subscription started
    subscription_end = db.Column(db.DateTime)  # When subscription ends/renews
    stripe_customer_id = db.Column(db.String(100))
    stripe_subscription_id = db.Column(db.String(100))
    searches_today = db.Column(db.Integer, default=0)
    last_search_date = db.Column(db.Date)
    requests = db.relationship('AnalysisRequest', backref='user', lazy=True)
    
    def can_search(self):
        """Check if user can perform a search based on their plan limits"""
        if self.subscription_status != 'active':
            return False, "No active subscription"
        
        plan = STRIPE_PLANS.get(self.subscription_plan, STRIPE_PLANS['basic'])
        
        # Reset daily counter if new day
        from datetime import date
        today = date.today()
        if self.last_search_date != today:
            self.searches_today = 0
            self.last_search_date = today
            db.session.commit()
        
        # Check limits
        if plan['searches_per_day'] == -1:  # Unlimited
            return True, None
        
        if self.searches_today >= plan['searches_per_day']:
            return False, f"Daily limit reached ({plan['searches_per_day']} searches/day)"
        
        return True, None
    
    def increment_search(self):
        """Increment search counter"""
        self.searches_today += 1
        db.session.commit()


class AnalysisRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    marketplace_url = db.Column(db.String(500), nullable=True)  # Made nullable for location-based searches
    location = db.Column(db.String(200))  # Formatted location string
    city = db.Column(db.String(100))  # City name
    state = db.Column(db.String(2))  # State code
    radius = db.Column(db.Integer)  # Search radius in miles
    keywords = db.Column(db.String(200))  # Search keywords
    category = db.Column(db.String(50))
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    result_file = db.Column(db.String(200))
    error_message = db.Column(db.Text)
    items_found = db.Column(db.Integer, default=0)
    buy_recommendations = db.Column(db.Integer, default=0)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def process_analysis(request_id):
    """Background task to scrape and analyze"""
    from marketplace_scraper_gui import MarketplaceScraper
    
    with app.app_context():
        analysis_req = AnalysisRequest.query.get(request_id)
        user = User.query.get(analysis_req.user_id)
        
        try:
            analysis_req.status = 'processing'
            db.session.commit()
            
            # Get user's plan limits
            plan = STRIPE_PLANS.get(user.subscription_plan, STRIPE_PLANS['free'])
            max_items = plan.get('max_results', 10)
            
            scraper = MarketplaceScraper()
            
            def log(msg):
                print(f"[Request {request_id}] {msg}")
            
            # Initialize and login
            scraper.init_driver()
            if not scraper.login_to_facebook(FB_EMAIL, FB_PASSWORD, log):
                raise Exception("Facebook login failed")
            
            # Debug: Log the URL being scraped
            log(f"Marketplace URL: {analysis_req.marketplace_url}")
            log(f"Location: {analysis_req.location}")
            log(f"Category: {analysis_req.category}")
            
            # Scrape - pass location info for filtering
            scroll_count = 15 if max_items == 10 else 30  # More scrolls = more items loaded
            listings = scraper.scrape_marketplace(
                analysis_req.marketplace_url, 
                scroll_count, 
                log,
                city=analysis_req.city,
                state=analysis_req.state
            )
            if not listings:
                raise Exception("No listings found")
            
            # Limit results for free tier
            if max_items > 0:
                listings = listings[:max_items]
            
            analysis_req.items_found = len(listings)
            db.session.commit()
            
            # Download images
            scraper.download_all_images(log)
            
            # AI Analysis
            analyzed = scraper.analyze_all_listings(OPENAI_API_KEY, analysis_req.category, log)
            
            buy_count = sum(1 for l in analyzed if l.get('recommendation') == 'BUY')
            analysis_req.buy_recommendations = buy_count
            
            # Export to Excel
            os.makedirs('results', exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'results/user_{analysis_req.user_id}_{timestamp}.xlsx'
            scraper.export_to_excel(filename, log)
            
            analysis_req.result_file = filename
            analysis_req.status = 'completed'
            analysis_req.completed_at = datetime.now(timezone.utc)
            
            scraper.cleanup()
            
        except Exception as e:
            analysis_req.status = 'failed'
            analysis_req.error_message = str(e)
            print(f"Error processing request {request_id}: {e}")
        
        finally:
            # Retry database commit with fresh connection if SSL error
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    db.session.commit()
                    break
                except Exception as db_error:
                    if attempt < max_retries - 1 and 'SSL' in str(db_error):
                        print(f"Database commit failed (attempt {attempt+1}/{max_retries}), retrying...")
                        db.session.rollback()
                        time.sleep(1)
                        # Refresh the object from database
                        db.session.expire_all()
                    else:
                        print(f"Database commit failed: {db_error}")
                        db.session.rollback()
                        break


# Routes
@app.route('/')
def index():
    return render_template('index.html', stripe_key=STRIPE_PUBLISHABLE_KEY)


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        
        # Server-side validation
        errors = []
        
        if not first_name or len(first_name) < 2:
            errors.append('First name must be at least 2 characters')
        
        if not last_name or len(last_name) < 2:
            errors.append('Last name must be at least 2 characters')
        
        if not email or '@' not in email:
            errors.append('Please provide a valid email address')
        
        if not password or len(password) < 8:
            errors.append('Password must be at least 8 characters')
        
        if password != confirm_password:
            errors.append('Passwords do not match')
        
        if User.query.filter_by(email=email).first():
            errors.append('Email already registered')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('signup.html', 
                                 first_name=first_name,
                                 last_name=last_name,
                                 email=email)
        
        # Create user
        user = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            password_hash=generate_password_hash(password),
            subscription_status='active',  # Free tier is active by default
            subscription_plan='free'  # Start with free tier
        )
        db.session.add(user)
        db.session.commit()
        
        login_user(user)
        return redirect(url_for('dashboard'))  # Go straight to dashboard
    
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Validation
        if not email or not password:
            return render_template('login.html', error='Email and password are required', email=email)
        
        user = User.query.filter_by(email=email).first()
        
        if not user:
            return render_template('login.html', error='No account found with this email', email=email)
        
        if not check_password_hash(user.password_hash, password):
            return render_template('login.html', error='Incorrect password', email=email)
        
        login_user(user)
        return redirect(url_for('dashboard'))
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/settings')
@login_required
def settings():
    """Settings page"""
    return render_template('settings.html', 
                         user=current_user,
                         stripe_publishable_key=os.getenv('STRIPE_PUBLISHABLE_KEY'))


@app.route('/settings/account', methods=['POST'])
@login_required
def update_account():
    """Update account settings"""
    first_name = request.form.get('first_name', '').strip()
    last_name = request.form.get('last_name', '').strip()
    new_password = request.form.get('new_password', '').strip()
    
    # Only update fields that have values
    updated = False
    
    if first_name:
        current_user.first_name = first_name
        updated = True
    
    if last_name:
        current_user.last_name = last_name
        updated = True
    
    if new_password:
        if len(new_password) < 8:
            flash('Password must be at least 8 characters', 'error')
            return redirect(url_for('settings'))
        current_user.password_hash = generate_password_hash(new_password)
        updated = True
    
    if updated:
        db.session.commit()
        flash('Account settings updated successfully', 'success')
    else:
        flash('No changes to save', 'info')
    
    return redirect(url_for('settings'))


@app.route('/settings/clear-history', methods=['POST'])
@login_required
def clear_history():
    """Clear all analysis request history for the user"""
    try:
        # Delete all analysis requests for current user
        deleted_count = AnalysisRequest.query.filter_by(user_id=current_user.id).delete()
        db.session.commit()
        
        flash(f'Successfully cleared {deleted_count} search{"es" if deleted_count != 1 else ""} from history', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Error clearing history. Please try again.', 'error')
        print(f"Error clearing history: {e}")
    
    return redirect(url_for('settings'))


@app.route('/subscribe')
@login_required
def subscribe():
    """Show subscription page with plan selection"""
    # Only redirect if user has a paid subscription (not free)
    if current_user.subscription_status == 'active' and current_user.subscription_plan != 'free':
        return redirect(url_for('dashboard'))
    
    return render_template('subscribe.html', 
                         stripe_key=STRIPE_PUBLISHABLE_KEY, 
                         plans=STRIPE_PLANS)


@app.route('/create-checkout-session', methods=['POST'])
@login_required
def create_checkout_session():
    """Create Stripe checkout session for selected plan"""
    try:
        data = request.json
        plan = data.get('plan', 'basic')
        
        if plan not in STRIPE_PLANS:
            return jsonify({'error': 'Invalid plan'}), 400
        
        price_id = STRIPE_PLANS[plan]['price_id']
        
        checkout_session = stripe.checkout.Session.create(
            customer_email=current_user.email,
            payment_method_types=['card'],
            line_items=[{
                'price': price_id,
                'quantity': 1,
            }],
            mode='subscription',
            success_url=url_for('subscription_success', _external=True) + f'?session_id={{CHECKOUT_SESSION_ID}}&plan={plan}',
            cancel_url=url_for('subscribe', _external=True),
        )
        return jsonify({'sessionId': checkout_session.id})
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/subscription-success')
@login_required
def subscription_success():
    """Handle successful subscription - webhook will update actual subscription details"""
    session_id = request.args.get('session_id')
    plan = request.args.get('plan', 'basic')
    
    if session_id:
        try:
            # Retrieve the checkout session to get subscription details
            session = stripe.checkout.Session.retrieve(session_id, expand=['subscription'])
            subscription = session.subscription
            
            if subscription:
                # Get subscription period from Stripe
                current_user.subscription_status = 'active'
                current_user.subscription_plan = plan
                current_user.subscription_start = datetime.fromtimestamp(subscription.current_period_start, tz=timezone.utc)
                current_user.subscription_end = datetime.fromtimestamp(subscription.current_period_end, tz=timezone.utc)
                current_user.stripe_customer_id = session.customer
                current_user.stripe_subscription_id = subscription.id
                db.session.commit()
        except Exception as e:
            print(f"Error updating subscription: {e}")
    
    plan_name = STRIPE_PLANS.get(plan, {}).get('name', 'Basic Plan')
    flash(f'{plan_name} activated! You can now analyze marketplace listings.', 'success')
    return redirect(url_for('dashboard'))


@app.route('/stripe-webhook', methods=['POST'])
def stripe_webhook():
    """Handle Stripe webhook events"""
    payload = request.data
    sig_header = request.headers.get('Stripe-Signature')
    
    # If webhook secret is configured, verify signature
    if STRIPE_WEBHOOK_SECRET:
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, STRIPE_WEBHOOK_SECRET
            )
        except ValueError as e:
            print(f"Invalid payload: {e}")
            return jsonify({'error': 'Invalid payload'}), 400
        except stripe.error.SignatureVerificationError as e:
            print(f"Invalid signature: {e}")
            return jsonify({'error': 'Invalid signature'}), 400
    else:
        # For testing without webhook secret
        event = stripe.Event.construct_from(
            request.json, stripe.api_key
        )
    
    event_type = event['type']
    data = event['data']['object']
    
    print(f"Webhook received: {event_type}")
    
    try:
        # Handle checkout.session.completed - Payment succeeded
        if event_type == 'checkout.session.completed':
            session = data
            customer_email = session.get('customer_email')
            customer_id = session.get('customer')
            subscription_id = session.get('subscription')
            
            user = User.query.filter_by(email=customer_email).first()
            if user and subscription_id:
                # Retrieve subscription details
                subscription = stripe.Subscription.retrieve(subscription_id)
                
                # Determine plan from price ID
                price_id = subscription['items']['data'][0]['price']['id']
                plan = 'basic'
                for plan_key, plan_data in STRIPE_PLANS.items():
                    if plan_data.get('price_id') == price_id:
                        plan = plan_key
                        break
                
                user.subscription_status = 'active'
                user.subscription_plan = plan
                user.subscription_start = datetime.fromtimestamp(subscription.current_period_start, tz=timezone.utc)
                user.subscription_end = datetime.fromtimestamp(subscription.current_period_end, tz=timezone.utc)
                user.stripe_customer_id = customer_id
                user.stripe_subscription_id = subscription_id
                db.session.commit()
                print(f"✓ Subscription activated for {user.email}: {plan}")
        
        # Handle customer.subscription.updated - Subscription renewed or modified
        elif event_type == 'customer.subscription.updated':
            subscription = data
            subscription_id = subscription['id']
            
            user = User.query.filter_by(stripe_subscription_id=subscription_id).first()
            if user:
                status = subscription['status']
                
                # Update subscription dates
                user.subscription_start = datetime.fromtimestamp(subscription.current_period_start, tz=timezone.utc)
                user.subscription_end = datetime.fromtimestamp(subscription.current_period_end, tz=timezone.utc)
                
                # Update status based on Stripe status
                if status == 'active':
                    user.subscription_status = 'active'
                elif status == 'past_due':
                    user.subscription_status = 'past_due'
                elif status in ['canceled', 'unpaid']:
                    user.subscription_status = 'cancelled'
                
                db.session.commit()
                print(f"✓ Subscription updated for {user.email}: {status}")
        
        # Handle customer.subscription.deleted - Subscription cancelled/expired
        elif event_type == 'customer.subscription.deleted':
            subscription = data
            subscription_id = subscription['id']
            
            user = User.query.filter_by(stripe_subscription_id=subscription_id).first()
            if user:
                user.subscription_status = 'cancelled'
                user.subscription_plan = 'free'
                # Keep subscription_end as the cancellation date
                db.session.commit()
                print(f"✓ Subscription cancelled for {user.email}")
        
        # Handle invoice.payment_succeeded - Successful payment
        elif event_type == 'invoice.payment_succeeded':
            invoice = data
            subscription_id = invoice.get('subscription')
            
            if subscription_id:
                user = User.query.filter_by(stripe_subscription_id=subscription_id).first()
                if user:
                    # Retrieve updated subscription to get new period
                    subscription = stripe.Subscription.retrieve(subscription_id)
                    user.subscription_status = 'active'
                    user.subscription_start = datetime.fromtimestamp(subscription.current_period_start, tz=timezone.utc)
                    user.subscription_end = datetime.fromtimestamp(subscription.current_period_end, tz=timezone.utc)
                    db.session.commit()
                    print(f"✓ Payment succeeded for {user.email}")
        
        # Handle invoice.payment_failed - Failed payment
        elif event_type == 'invoice.payment_failed':
            invoice = data
            subscription_id = invoice.get('subscription')
            
            if subscription_id:
                user = User.query.filter_by(stripe_subscription_id=subscription_id).first()
                if user:
                    user.subscription_status = 'past_due'
                    db.session.commit()
                    print(f"⚠ Payment failed for {user.email}")
        
        # Handle customer.updated - Card updated or customer info changed
        elif event_type == 'customer.updated':
            customer = data
            customer_id = customer['id']
            
            user = User.query.filter_by(stripe_customer_id=customer_id).first()
            if user:
                # Customer details updated (e.g., payment method)
                print(f"✓ Customer updated for {user.email}")
        
        return jsonify({'status': 'success'}), 200
    
    except Exception as e:
        print(f"Error processing webhook: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard"""
    requests = AnalysisRequest.query.filter_by(user_id=current_user.id)\
        .order_by(AnalysisRequest.created_at.desc()).limit(20).all()
    return render_template('dashboard.html', user=current_user, requests=requests)


@app.route('/api/submit-analysis', methods=['POST'])
@login_required
def submit_analysis():
    """Submit new analysis request"""
    # Check subscription and limits
    can_search, error_msg = current_user.can_search()
    if not can_search:
        return jsonify({'error': error_msg}), 403
    
    data = request.json
    city = data.get('city')
    state = data.get('state', '').upper()
    radius = int(data.get('radius', 20))
    keywords = data.get('keywords', '').strip()
    category = data.get('category', '')
    
    if not city or not state:
        return jsonify({'error': 'City and state required'}), 400
    
    # Build formatted location string
    location = f"{city}, {state}"
    
    # Build Facebook Marketplace URL
    # Facebook Marketplace current URL format
    
    if category:
        # Category-specific URL: https://www.facebook.com/marketplace/category/electronics?daysSinceListed=1&radius=20&lat=35.7796&long=-78.6382
        # We'll use the simpler format without exact coordinates
        marketplace_url = f"https://www.facebook.com/marketplace/category/{category}?radius={radius}"
        if keywords:
            marketplace_url += f"&query={keywords}"
    else:
        # General search URL
        marketplace_url = f"https://www.facebook.com/marketplace/search?radius={radius}"
        if keywords:
            marketplace_url += f"&query={keywords}"
    
    # Create request
    analysis_req = AnalysisRequest(
        user_id=current_user.id,
        marketplace_url=marketplace_url,
        location=location,
        city=city,
        state=state,
        radius=radius,
        keywords=keywords,
        category=category
    )
    db.session.add(analysis_req)
    db.session.commit()
    
    # Increment search counter
    current_user.increment_search()
    
    # Start background processing
    thread = threading.Thread(target=process_analysis, args=(analysis_req.id,))
    thread.daemon = True
    thread.start()
    
    plan = STRIPE_PLANS.get(current_user.subscription_plan, STRIPE_PLANS['basic'])
    searches_left = plan['searches_per_day'] - current_user.searches_today if plan['searches_per_day'] != -1 else 'Unlimited'
    
    search_desc = f"{keywords} in {location}" if keywords else f"{category or 'items'} in {location}"
    
    return jsonify({
        'success': True,
        'request_id': analysis_req.id,
        'message': f'Searching {search_desc} within {radius} miles... You have {searches_left} searches remaining today.',
    })


@app.route('/api/check-status/<int:request_id>')
@login_required
def check_status(request_id):
    """Check analysis status"""
    analysis_req = AnalysisRequest.query.get_or_404(request_id)
    
    if analysis_req.user_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    return jsonify({
        'status': analysis_req.status,
        'items_found': analysis_req.items_found,
        'buy_recommendations': analysis_req.buy_recommendations,
        'completed_at': analysis_req.completed_at.isoformat() if analysis_req.completed_at else None
    })


@app.route('/download/<int:request_id>')
@login_required
def download_result(request_id):
    """Download Excel file"""
    analysis_req = AnalysisRequest.query.get_or_404(request_id)
    
    if analysis_req.user_id != current_user.id:
        flash('Unauthorized', 'error')
        return redirect(url_for('dashboard'))
    
    if analysis_req.status != 'completed' or not analysis_req.result_file:
        flash('File not available', 'error')
        return redirect(url_for('dashboard'))
    
    if not os.path.exists(analysis_req.result_file):
        flash('File not found', 'error')
        return redirect(url_for('dashboard'))
    
    return send_file(
        analysis_req.result_file,
        as_attachment=True,
        download_name=f'marketplace_analysis_{request_id}.xlsx'
    )


@app.route('/image/<path:filename>')
def serve_image(filename):
    """Serve listing images"""
    # Support both listing_images/ and absolute paths
    if os.path.exists(filename):
        image_path = filename
    else:
        image_path = os.path.join('listing_images', filename)
    
    if os.path.exists(image_path):
        return send_file(image_path, mimetype='image/jpeg')
    else:
        # Return a placeholder if image doesn't exist
        return '', 404


@app.route('/report/<int:request_id>')
@login_required
def view_report(request_id):
    """View detailed report with card layout"""
    import pandas as pd
    
    analysis_req = AnalysisRequest.query.get_or_404(request_id)
    
    if analysis_req.user_id != current_user.id:
        flash('Unauthorized', 'error')
        return redirect(url_for('dashboard'))
    
    results = []
    total_profit = 0
    
    # If completed, read the Excel file to get results
    if analysis_req.status == 'completed' and analysis_req.result_file:
        if os.path.exists(analysis_req.result_file):
            try:
                df = pd.read_excel(analysis_req.result_file)
                
                for _, row in df.iterrows():
                    profit = 0
                    if pd.notna(row.get('potential_profit')):
                        try:
                            profit_str = str(row['potential_profit']).replace('$', '').replace(',', '')
                            profit = float(profit_str)
                            total_profit += profit
                        except:
                            pass
                    
                    # Extract resale value range
                    resale_min = None
                    resale_max = None
                    if pd.notna(row.get('estimated_resale_value')):
                        resale_str = str(row['estimated_resale_value'])
                        # Parse format like "$200-$300"
                        if '-' in resale_str:
                            parts = resale_str.replace('$', '').split('-')
                            try:
                                resale_min = float(parts[0].strip())
                                resale_max = float(parts[1].strip())
                            except:
                                pass
                    
                    # Parse offer range
                    offer_price = None
                    if pd.notna(row.get('recommended_offer')):
                        try:
                            offer_price = str(row['recommended_offer']).replace('$', '').strip()
                        except:
                            pass
                    
                    # Convert local image path to web-accessible URL
                    image_url = None
                    if pd.notna(row.get('image_path')):
                        img_path = str(row['image_path'])
                        # Extract just the filename from the path
                        if os.path.exists(img_path):
                            filename = os.path.basename(img_path)
                            image_url = url_for('serve_image', filename=filename)
                    
                    item = {
                        'title': row.get('title', row.get('item_name', 'N/A')),
                        'price': row.get('price', 'N/A'),
                        'resale_min': resale_min,
                        'resale_max': resale_max,
                        'offer_price': offer_price,
                        'profit_estimate': profit,
                        'recommendation': row.get('recommendation', ''),
                        'ai_confidence': row.get('profitability_score', ''),
                        'condition': None,  # Not in current Excel
                        'distance': None,  # Not in current Excel
                        'listing_url': row.get('url'),
                        'image_url': image_url
                    }
                    results.append(item)
            except Exception as e:
                print(f"Error reading Excel: {e}")
                import traceback
                traceback.print_exc()
    
    return render_template('report_detail.html', 
                         report=analysis_req, 
                         user=current_user,
                         results=results,
                         total_profit=int(total_profit))


@app.route('/cancel-subscription', methods=['POST'])
@login_required
def cancel_subscription():
    """Cancel user subscription"""
    try:
        if current_user.stripe_subscription_id:
            stripe.Subscription.delete(current_user.stripe_subscription_id)
        
        current_user.subscription_status = 'canceled'
        db.session.commit()
        
        flash('Subscription canceled', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'error')
    
    return redirect(url_for('dashboard'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    
    print("\n" + "="*60)
    print("Marketplace Analyzer Web App")
    print("="*60)
    print("Running on: http://localhost:5000")
    print("\nIMPORTANT: Update Stripe keys in app.py before accepting payments!")
    print("="*60 + "\n")
    
    app.run(debug=True, port=5000, threaded=True)
