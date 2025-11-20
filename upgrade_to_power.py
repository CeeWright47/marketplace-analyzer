"""
Update user account to Power Seller plan
"""
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

# Neon connection string
DATABASE_URL = os.getenv('DATABASE_URL')

def upgrade_to_power():
    try:
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        print("Upgrading your account to Power Seller plan...")
        
        # Update user to power plan
        cursor.execute("""
            UPDATE "user" 
            SET subscription_status = 'active',
                subscription_plan = 'power'
            WHERE email = 'chrisLwright47@gmail.com';
        """)
        
        rows_updated = cursor.rowcount
        conn.commit()
        
        print(f"✓ Upgraded {rows_updated} account(s) to Power Seller plan!")
        
        # Show updated user info
        cursor.execute("""
            SELECT id, email, subscription_status, subscription_plan, searches_today
            FROM "user"
            WHERE email = 'chrisLwright47@gmail.com';
        """)
        
        user = cursor.fetchone()
        if user:
            print(f"\nYour Account:")
            print("-" * 80)
            print(f"Email: {user[1]}")
            print(f"Status: {user[2]}")
            print(f"Plan: {user[3].upper()}")
            print(f"Searches Today: {user[4]}")
            print("\n🎉 You now have:")
            print("  • Unlimited searches per day")
            print("  • Unlimited items per search")
            print("  • All premium features")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"✗ Error: {e}")
        raise

if __name__ == "__main__":
    upgrade_to_power()
