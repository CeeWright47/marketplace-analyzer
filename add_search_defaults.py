"""
Migration script to add default_location and default_radius columns to User table
Run this once to update the database schema
"""

from web_app_simple import app, db, User
from sqlalchemy import text

def add_search_defaults():
    with app.app_context():
        # Check if columns exist
        inspector = db.inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('user')]
        
        if 'default_location' not in columns:
            print("Adding default_location column...")
            db.session.execute(text('ALTER TABLE "user" ADD COLUMN default_location VARCHAR(200)'))
            db.session.commit()
            print("✅ default_location column added")
        else:
            print("ℹ️  default_location column already exists")
        
        if 'default_radius' not in columns:
            print("Adding default_radius column...")
            db.session.execute(text('ALTER TABLE "user" ADD COLUMN default_radius INTEGER DEFAULT 25'))
            db.session.commit()
            print("✅ default_radius column added")
        else:
            print("ℹ️  default_radius column already exists")
        
        print("\n✅ Migration complete!")

if __name__ == '__main__':
    add_search_defaults()
