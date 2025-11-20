"""
Create database tables in Neon Postgres

Run this after updating DATABASE_URL in web_app_simple.py
"""

from web_app_simple import app, db

print("Creating tables in Neon Postgres...")

with app.app_context():
    # Drop all tables first (if migrating from SQLite)
    # db.drop_all()  # Uncomment if you want to reset
    
    # Create all tables
    db.create_all()
    
    print("✓ Tables created successfully!")
    print("\nTables created:")
    print("  - user")
    print("  - analysis_request")
    print("\nCheck your Neon dashboard to verify!")
