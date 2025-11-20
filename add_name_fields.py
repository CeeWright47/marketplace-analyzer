"""
Migration script to add first_name and last_name to User table
Run this once to update your existing database schema
"""

from web_app_simple import app, db
from sqlalchemy import text

def migrate():
    with app.app_context():
        try:
            # Add new columns to user table
            migrations = [
                "ALTER TABLE \"user\" ADD COLUMN first_name VARCHAR(100)",
                "ALTER TABLE \"user\" ADD COLUMN last_name VARCHAR(100)",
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
            
            db.session.commit()
            print("\n✅ Migration completed successfully!")
            
        except Exception as e:
            db.session.rollback()
            print(f"\n❌ Migration failed: {str(e)}")
            raise

if __name__ == '__main__':
    print("🔄 Starting database migration...\n")
    migrate()
