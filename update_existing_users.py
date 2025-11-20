"""                                  
Update existing users to have free tier active
"""
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

# Neon connection string
DATABASE_URL = os.getenv('DATABASE_URL')

def update_users():
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        print("Updating existing users to free tier...")
        
        # Update all users without a subscription_plan to have free tier
        cursor.execute("""
            UPDATE "user" 
            SET subscription_status = 'active',
                subscription_plan = 'free'
            WHERE subscription_plan IS NULL 
               OR subscription_plan = ''
               OR subscription_status IS NULL
               OR subscription_status = 'inactive';
        """)
        
        rows_updated = cursor.rowcount
        conn.commit()
        
        print(f"✓ Updated {rows_updated} user(s) to free tier")
        
        # Show all users
        cursor.execute("""
            SELECT id, email, subscription_status, subscription_plan, searches_today
            FROM "user"
            ORDER BY id;
        """)
        
        users = cursor.fetchall()
        print(f"\nAll users in database:")
        print("-" * 80)
        for user in users:
            print(f"ID: {user[0]} | Email: {user[1]} | Status: {user[2]} | Plan: {user[3]} | Searches: {user[4]}")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"✗ Error: {e}")
        raise

if __name__ == "__main__":
    update_users()
