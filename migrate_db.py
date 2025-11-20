"""
Database Migration: Add subscription_start field
Run this script to update your database schema
"""

from web_app_simple import app, db, User
from datetime import datetime, timezone

print("=" * 60)
print("Database Migration: Adding subscription_start field")
print("=" * 60)

with app.app_context():
    try:
        # Check if column exists
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('user')]
        
        if 'subscription_start' not in columns:
            print("\nAdding subscription_start column...")
            
            # Add column using raw SQL
            with db.engine.connect() as conn:
                conn.execute(db.text('ALTER TABLE "user" ADD COLUMN subscription_start TIMESTAMP'))
                conn.commit()
            
            print("✓ Column added successfully!")
            
            # Update existing subscriptions with start date
            print("\nUpdating existing subscriptions...")
            users_with_subs = User.query.filter(User.subscription_status == 'active').all()
            
            for user in users_with_subs:
                if user.subscription_end and not user.subscription_start:
                    # Set start date to 30 days before end date
                    from datetime import timedelta
                    user.subscription_start = user.subscription_end - timedelta(days=30)
            
            db.session.commit()
            print(f"✓ Updated {len(users_with_subs)} existing subscriptions")
        else:
            print("\n✓ Column already exists, no migration needed")
        
        print("\n" + "=" * 60)
        print("Migration completed successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        print("\nIf using SQLite and column already exists, you can ignore this.")
        print("If using PostgreSQL, check the error message above.")
