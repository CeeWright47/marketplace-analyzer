# Marketplace Analyzer Pro

AI-powered Facebook Marketplace scraper and analyzer to find profitable resale deals.

## Features

- 🔍 Smart marketplace scraping with Selenium
- 🤖 AI-powered profitability analysis using OpenAI GPT-4
- 📊 Beautiful Excel reports with embedded images
- 🔐 User authentication and subscription management
- 💳 Stripe integration for payments
- 🗄️ PostgreSQL database (Neon)

## Tech Stack

- **Backend**: Flask, SQLAlchemy
- **Frontend**: HTML, CSS, JavaScript (vanilla)
- **Scraping**: Selenium WebDriver
- **AI**: OpenAI GPT-4 API
- **Database**: PostgreSQL (Neon)
- **Payments**: Stripe
- **Deployment**: Python 3.9+

## Installation

1. Clone the repository:
```bash
git clone https://github.com/YOUR_USERNAME/marketplace-analyzer.git
cd marketplace-analyzer
```

2. Install dependencies:
```bash
pip install flask flask-sqlalchemy flask-login selenium openai openpyxl pillow requests stripe psycopg2-binary
```

3. Set up environment variables:
```bash
# Database
DATABASE_URL=your_postgresql_connection_string

# API Keys
OPENAI_API_KEY=your_openai_api_key
STRIPE_SECRET_KEY=your_stripe_secret_key
STRIPE_PUBLISHABLE_KEY=your_stripe_publishable_key

# Facebook credentials (for scraping)
FB_EMAIL=your_facebook_email
FB_PASSWORD=your_facebook_password
```

4. Initialize the database:
```bash
python create_neon_tables.py
```

5. Run the application:
```bash
python web_app_simple.py
```

## Usage

1. Sign up for an account
2. Choose a subscription plan (Free, Basic, or Pro)
3. Submit a marketplace search with location and category
4. Wait for AI analysis to complete
5. Download Excel report with profitable items highlighted

## Project Structure

```
marketplace-analyzer/
├── web_app_simple.py          # Main Flask application
├── Marketplace.py              # Marketplace scraper
├── marketplace_scraper_gui.py  # Scraper with GUI support
├── templates/                  # HTML templates
│   ├── dashboard.html
│   ├── settings.html
│   ├── login.html
│   ├── signup.html
│   └── subscribe.html
├── add_name_fields.py         # Database migration scripts
├── add_search_fields.py
├── add_location_column.py
├── create_neon_tables.py      # Initial database setup
└── setup_neon.py              # Database utilities

```

## Features Details

### Scraping
- Filters out $1 placeholder listings
- Removes trade-only posts
- Downloads product images
- Handles Facebook login and popups automatically

### AI Analysis
- Market value estimation
- Profit potential assessment
- Deal quality rating (BUY/FAIR/OVERPRICED)
- Condition and demand analysis

### Subscription Tiers

| Feature | Free | Basic ($29/mo) | Pro ($99/mo) |
|---------|------|----------------|--------------|
| Searches/day | 1 | 20 | Unlimited |
| Results per search | 10 | Unlimited | Unlimited |
| AI Analysis | ✓ | ✓ | ✓ |
| Excel Export | ✓ | ✓ | ✓ |
| Priority Support | - | - | ✓ |

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.

## License

[MIT](https://choosealicense.com/licenses/mit/)

## Disclaimer

This tool is for educational purposes. Always follow Facebook's Terms of Service and use responsibly.
