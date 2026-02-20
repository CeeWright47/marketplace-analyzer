"""
Facebook Marketplace Analyzer - Subscription Web Service
Users submit URLs and receive analyzed spreadsheets via email
Includes Stripe payment integration for subscription management
"""

from flask import Flask, render_template, request, jsonify, send_file, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import secrets
import os
import sys
from datetime import datetime, timedelta
import threading
from dotenv import load_dotenv
import stripe
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders

load_dotenv()

# Add parent directory to path to import scraper
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from marketplace_scraper_playwright import MarketplaceScraper

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///marketplace_service.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Stripe configuration
stripe.api_key = os.getenv('STRIPE_SECRET_KEY')
STRIPE_PRICE_ID = os.getenv('STRIPE_PRICE_ID')  # Replace with your price ID

# Email configuration
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USER = os.getenv('EMAIL_USER')
EMAIL_PASSWORD = os.getenv('EMAIL_PASSWORD')


# Database Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    subscription_status = db.Column(db.String(20), default='inactive')  # active, inactive, canceled
    subscription_end = db.Column(db.DateTime)
    stripe_customer_id = db.Column(db.String(100))
    requests = db.relationship('ScrapeRequest', backref='user', lazy=True)


class ScrapeRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    marketplace_url = db.Column(db.String(500), nullable=False)
    category = db.Column(db.String(50))
    status = db.Column(db.String(20), default='pending')  # pending, processing, completed, failed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)
    result_file = db.Column(db.String(200))
    error_message = db.Column(db.Text)
    items_found = db.Column(db.Integer, default=0)
    buy_recommendations = db.Column(db.Integer, default=0)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def send_email_with_attachment(to_email, subject, body, attachment_path):
    """Send email with Excel attachment"""
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_USER
        msg['To'] = to_email
        msg['Subject'] = subject
        
        msg.attach(MIMEText(body, 'html'))
        
        # Attach file
        if attachment_path and os.path.exists(attachment_path):
            with open(attachment_path, 'rb') as f:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f'attachment; filename={os.path.basename(attachment_path)}')
                msg.attach(part)
        
        server = smtplib.SMTP(EMAIL_HOST, EMAIL_PORT)
        server.starttls()
        server.login(EMAIL_USER, EMAIL_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False


def process_scrape_request(request_id, fb_email, fb_password, api_key):
    """Background task to process scraping request"""
    scrape_req = ScrapeRequest.query.get(request_id)
    user = User.query.get(scrape_req.user_id)
    
    try:
        scrape_req.status = 'processing'
        db.session.commit()
        
        # Run scraper
        scraper = MarketplaceScraper()
        scraper.init_driver()
        
        def dummy_log(msg):
            print(f"[{request_id}] {msg}")
        
        # Login
        if not scraper.login_to_facebook(fb_email, fb_password, dummy_log):
            raise Exception("Facebook login failed")
        
        # Scrape (30 scrolls loads ~60-100 items)
        listings = scraper.scrape_marketplace(scrape_req.marketplace_url, 30, dummy_log)
        
        if not listings:
            raise Exception("No listings found")
        
        scrape_req.items_found = len(listings)
        
        # Download images
        scraper.download_all_images(dummy_log)
        
        # Analyze
        analyzed = scraper.analyze_all_listings(api_key, scrape_req.category, 50, dummy_log)
        
        buy_count = sum(1 for l in analyzed if l.get('recommendation') == 'BUY')
        scrape_req.buy_recommendations = buy_count
        
        # Export
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'results/user_{user.id}_{timestamp}.xlsx'
        os.makedirs('results', exist_ok=True)
        
        scraper.export_to_excel(filename, dummy_log)
        scrape_req.result_file = filename
        
        scraper.cleanup()
        
        # Send email
        email_body = f"""
        <html>
        <body>
            <h2>Your Marketplace Analysis is Ready!</h2>
            <p>We've analyzed <strong>{len(analyzed)}</strong> listings from your request.</p>
            <ul>
                <li><strong>BUY Recommendations:</strong> {buy_count}</li>
                <li><strong>Items with $50+ profit:</strong> {len(analyzed)}</li>
            </ul>
            <p>Your detailed analysis spreadsheet is attached to this email.</p>
            <p>Thank you for using Marketplace Analyzer Pro!</p>
        </body>
        </html>
        """
        
        send_email_with_attachment(
            user.email,
            "Your Marketplace Analysis is Ready!",
            email_body,
            filename
        )
        
        scrape_req.status = 'completed'
        scrape_req.completed_at = datetime.utcnow()
        
    except Exception as e:
        scrape_req.status = 'failed'
        scrape_req.error_message = str(e)
    
    finally:
        db.session.commit()


# Routes
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if User.query.filter_by(email=email).first():
            return jsonify({'error': 'Email already registered'}), 400
        
        user = User(
            email=email,
            password_hash=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        
        login_user(user)
        return redirect(url_for('dashboard'))
    
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        
        return jsonify({'error': 'Invalid credentials'}), 401
    
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))


@app.route('/subscribe')
@login_required
def subscribe():
    """Create Stripe checkout session"""
    try:
        checkout_session = stripe.checkout.Session.create(
            customer_email=current_user.email,
            payment_method_types=['card'],
            line_items=[{
                'price': STRIPE_PRICE_ID,
                'quantity': 1,
            }],
            mode='subscription',
            success_url=url_for('subscription_success', _external=True),
            cancel_url=url_for('dashboard', _external=True),
        )
        return redirect(checkout_session.url)
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/subscription-success')
@login_required
def subscription_success():
    current_user.subscription_status = 'active'
    current_user.subscription_end = datetime.utcnow() + timedelta(days=30)
    db.session.commit()
    return redirect(url_for('dashboard'))


@app.route('/dashboard')
@login_required
def dashboard():
    requests = ScrapeRequest.query.filter_by(user_id=current_user.id).order_by(ScrapeRequest.created_at.desc()).all()
    return render_template('dashboard.html', user=current_user, requests=requests)


@app.route('/submit-scrape', methods=['POST'])
@login_required
def submit_scrape():
    # Check subscription
    if current_user.subscription_status != 'active':
        return jsonify({'error': 'Active subscription required'}), 403
    
    if current_user.subscription_end and current_user.subscription_end < datetime.utcnow():
        return jsonify({'error': 'Subscription expired'}), 403
    
    data = request.json
    marketplace_url = data.get('url')
    category = data.get('category', 'electronics')
    
    if not marketplace_url:
        return jsonify({'error': 'URL required'}), 400
    
    # Create request
    scrape_req = ScrapeRequest(
        user_id=current_user.id,
        marketplace_url=marketplace_url,
        category=category
    )
    db.session.add(scrape_req)
    db.session.commit()
    
    # Start background processing
    FB_EMAIL = os.getenv('FB_EMAIL')
    FB_PASSWORD = os.getenv('FB_PASSWORD')
    OPENAI_KEY = os.getenv('OPENAI_API_KEY')
    
    thread = threading.Thread(
        target=process_scrape_request,
        args=(scrape_req.id, FB_EMAIL, FB_PASSWORD, OPENAI_KEY)
    )
    thread.daemon = True
    thread.start()
    
    return jsonify({
        'success': True,
        'request_id': scrape_req.id,
        'message': 'Analysis started! You will receive an email when complete.'
    })


@app.route('/download/<int:request_id>')
@login_required
def download_result(request_id):
    scrape_req = ScrapeRequest.query.get_or_404(request_id)
    
    if scrape_req.user_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    
    if scrape_req.status != 'completed' or not scrape_req.result_file:
        return jsonify({'error': 'File not available'}), 404
    
    return send_file(scrape_req.result_file, as_attachment=True)


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
