"""
Add location column to analysis_request table
"""
import psycopg2
from psycopg2 import sql
import os
from dotenv import load_dotenv

load_dotenv()

# Neon connection string
DATABASE_URL = os.getenv('DATABASE_URL')

def add_location_column():
    try:
        # Connect to database
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        print("Adding location column to analysis_request table...")
        
        # Add location column if it doesn't exist
        cursor.execute("""
            ALTER TABLE analysis_request 
            ADD COLUMN IF NOT EXISTS location VARCHAR(200);
        """)
        
        # Also make marketplace_url nullable (for location-based searches)
        cursor.execute("""
            ALTER TABLE analysis_request 
            ALTER COLUMN marketplace_url DROP NOT NULL;
        """)
        
        conn.commit()
        print("✓ Location column added successfully!")
        print("✓ marketplace_url is now nullable")
        
        # Verify the change
        cursor.execute("""
            SELECT column_name, data_type, is_nullable 
            FROM information_schema.columns 
            WHERE table_name = 'analysis_request' 
            AND column_name IN ('location', 'marketplace_url');
        """)
        
        columns = cursor.fetchall()
        print("\nCurrent schema:")
        for col in columns:
            print(f"  - {col[0]}: {col[1]} (nullable: {col[2]})")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"✗ Error: {e}")
        raise

if __name__ == "__main__":
    add_location_column()
