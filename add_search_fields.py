"""
Add city, state, radius, and keywords columns to analysis_request table
"""
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

# Neon connection string
DATABASE_URL = os.getenv('DATABASE_URL')

def add_search_fields():
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        print("Adding city, state, radius, and keywords columns to analysis_request table...")
        
        # Add new columns if they don't exist
        cursor.execute("""
            ALTER TABLE analysis_request 
            ADD COLUMN IF NOT EXISTS city VARCHAR(100);
        """)
        
        cursor.execute("""
            ALTER TABLE analysis_request 
            ADD COLUMN IF NOT EXISTS state VARCHAR(2);
        """)
        
        cursor.execute("""
            ALTER TABLE analysis_request 
            ADD COLUMN IF NOT EXISTS radius INTEGER DEFAULT 20;
        """)
        
        cursor.execute("""
            ALTER TABLE analysis_request 
            ADD COLUMN IF NOT EXISTS keywords VARCHAR(200);
        """)
        
        conn.commit()
        print("✓ Columns added successfully!")
        
        # Verify the changes
        cursor.execute("""
            SELECT column_name, data_type, is_nullable 
            FROM information_schema.columns 
            WHERE table_name = 'analysis_request' 
            AND column_name IN ('city', 'state', 'radius', 'keywords', 'location');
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
    add_search_fields()
