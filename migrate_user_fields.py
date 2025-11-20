"""
Migration script to add new fields to User table for Stripe integration
Run this once to update your existing database schema
"""

from web_app_simple import app, db
from sqlalchemy import text

def migrate():
    with app.app_context():
        try:
            # Add new columns to user table
            migrations = [
                # Account Information
                "ALTER TABLE user ADD COLUMN first_name VARCHAR(100)",
                "ALTER TABLE user ADD COLUMN last_name VARCHAR(100)",
                
                # Payment Information
                "ALTER TABLE user ADD COLUMN payment_brand VARCHAR(50)",
                "ALTER TABLE user ADD COLUMN payment_last4 VARCHAR(4)",
                "ALTER TABLE user ADD COLUMN payment_exp_month INTEGER",
                "ALTER TABLE user ADD COLUMN payment_exp_year INTEGER",
                
                # Billing Information
                "ALTER TABLE user ADD COLUMN billing_email VARCHAR(255)",
                "ALTER TABLE user ADD COLUMN billing_address VARCHAR(255)",
                "ALTER TABLE user ADD COLUMN billing_city VARCHAR(100)",
                "ALTER TABLE user ADD COLUMN billing_state VARCHAR(2)",
                "ALTER TABLE user ADD COLUMN billing_zip VARCHAR(10)",
            ]
            
            # Update subscription_plan default to 'free' for existing users
            update_queries = [
                "UPDATE user SET subscription_plan = 'free' WHERE subscription_plan IS NULL",
            ]
            
            for migration in migrations:
                try:
                    db.session.execute(text(migration))
                    print(f"✓ Executed: {migration}")
                except Exception as e:
                    # Column might already exist
                    if "duplicate column" in str(e).lower() or "already exists" in str(e).lower():
                        print(f"⚠ Skipped (already exists): {migration}")
                    else:
                        print(f"✗ Error: {migration}")
                        print(f"  {str(e)}")
            
            # Execute update queries
            for query in update_queries:
                try:
                    db.session.execute(text(query))
                    print(f"✓ Executed: {query}")
                except Exception as e:
                    print(f"✗ Error: {query}")
                    print(f"  {str(e)}")
            
            db.session.commit()
            print("\n✅ Migration completed successfully!")
            
        except Exception as e:
            db.session.rollback()
            print(f"\n❌ Migration failed: {str(e)}")
            raise

if __name__ == '__main__':
    print("🔄 Starting database migration...\n")
    migrate()
