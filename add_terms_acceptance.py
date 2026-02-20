"""
Migration script to add terms_accepted fields to User table
Run this script to update existing database with new fields
"""

import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from datetime import datetime

load_dotenv()

DATABASE_URL = os.getenv('DATABASE_URL')

if not DATABASE_URL:
    print("ERROR: DATABASE_URL not found in environment variables")
    exit(1)

print(f"Connecting to database...")

try:
    engine = create_engine(DATABASE_URL)
    
    with engine.connect() as conn:
        print("Connected successfully!")
        
        # Check if columns already exist
        if DATABASE_URL.startswith('postgresql'):
            result = conn.execute(text("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name='user' AND column_name='terms_accepted'
            """)).fetchone()
            
            if result:
                print("✓ terms_accepted column already exists")
            else:
                print("Adding terms_accepted column...")
                conn.execute(text("ALTER TABLE \"user\" ADD COLUMN terms_accepted BOOLEAN DEFAULT FALSE NOT NULL"))
                conn.commit()
                print("✓ Added terms_accepted column")
            
            result = conn.execute(text("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name='user' AND column_name='terms_accepted_date'
            """)).fetchone()
            
            if result:
                print("✓ terms_accepted_date column already exists")
            else:
                print("Adding terms_accepted_date column...")
                conn.execute(text("ALTER TABLE \"user\" ADD COLUMN terms_accepted_date TIMESTAMP"))
                conn.commit()
                print("✓ Added terms_accepted_date column")
            
            # Update existing users to have accepted terms (grandfathered in)
            print("Updating existing users...")
            result = conn.execute(text("""
                UPDATE \"user\" 
                SET terms_accepted = TRUE, 
                    terms_accepted_date = created_at 
                WHERE terms_accepted = FALSE
            """))
            conn.commit()
            print(f"✓ Updated {result.rowcount} existing users")
            
        else:  # SQLite
            # For SQLite, we need to check if columns exist differently
            result = conn.execute(text("PRAGMA table_info(user)")).fetchall()
            columns = [row[1] for row in result]
            
            if 'terms_accepted' not in columns:
                print("Adding terms_accepted column...")
                conn.execute(text("ALTER TABLE user ADD COLUMN terms_accepted BOOLEAN DEFAULT 0 NOT NULL"))
                conn.commit()
                print("✓ Added terms_accepted column")
            else:
                print("✓ terms_accepted column already exists")
            
            if 'terms_accepted_date' not in columns:
                print("Adding terms_accepted_date column...")
                conn.execute(text("ALTER TABLE user ADD COLUMN terms_accepted_date TIMESTAMP"))
                conn.commit()
                print("✓ Added terms_accepted_date column")
            else:
                print("✓ terms_accepted_date column already exists")
            
            # Update existing users
            print("Updating existing users...")
            result = conn.execute(text("""
                UPDATE user 
                SET terms_accepted = 1, 
                    terms_accepted_date = created_at 
                WHERE terms_accepted = 0
            """))
            conn.commit()
            print(f"✓ Updated {result.rowcount} existing users")
        
        print("\n✓ Migration completed successfully!")
        
except Exception as e:
    print(f"\n✗ Migration failed: {e}")
    import traceback
    traceback.print_exc()
