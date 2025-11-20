"""
Quick Neon Setup Script

This script helps you migrate from SQLite to Neon Postgres in 3 steps.
"""

import os
import subprocess
import sys

def print_header(text):
    print("\n" + "="*60)
    print(f"  {text}")
    print("="*60 + "\n")

def main():
    print_header("Neon Postgres Migration Tool")
    
    # Step 1: Check if psycopg2 is installed
    print("Step 1: Checking dependencies...")
    try:
        import psycopg2
        print("✓ psycopg2 is already installed")
    except ImportError:
        print("⚠ psycopg2 not found. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "psycopg2-binary"])
        print("✓ psycopg2-binary installed successfully!")
    
    # Step 2: Get Neon connection string
    print_header("Step 2: Enter Your Neon Connection String")
    print("Go to https://console.neon.tech")
    print("Copy your connection string (should start with postgresql://)\n")
    
    connection_string = input("Paste your Neon connection string here: ").strip()
    
    if not connection_string.startswith('postgresql://'):
        print("\n❌ Error: Connection string should start with 'postgresql://'")
        print("Example: postgresql://user:pass@ep-xxx.us-east-2.aws.neon.tech/neondb")
        return
    
    # Step 3: Update web_app_simple.py
    print_header("Step 3: Updating web_app_simple.py")
    
    with open('web_app_simple.py', 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Replace the DATABASE_URL line
    old_line = "# DATABASE_URL = 'postgresql://username:password@ep-xxx.us-east-2.aws.neon.tech/neondb?sslmode=require'"
    new_line = f"DATABASE_URL = '{connection_string}'"
    
    if old_line in content:
        content = content.replace(old_line, new_line)
        
        with open('web_app_simple.py', 'w', encoding='utf-8') as f:
            f.write(content)
        
        print("✓ Updated web_app_simple.py with your Neon connection string")
    else:
        print("⚠ Could not automatically update. Please manually paste this into web_app_simple.py:")
        print(f"\n{new_line}\n")
    
    # Step 4: Create tables
    print_header("Step 4: Creating Database Tables")
    print("Running create_neon_tables.py...")
    
    try:
        from web_app_simple import app, db
        
        with app.app_context():
            db.create_all()
            print("✓ All tables created in Neon Postgres!")
            print("\nTables created:")
            print("  - user")
            print("  - analysis_request")
    except Exception as e:
        print(f"❌ Error creating tables: {e}")
        print("\nTry running manually:")
        print("  python create_neon_tables.py")
        return
    
    # Success!
    print_header("Migration Complete! 🚀")
    print("✓ Neon Postgres is now configured")
    print("✓ Database tables created")
    print("\nNext steps:")
    print("1. Restart your Flask app: python web_app_simple.py")
    print("2. Sign up for a new account at http://localhost:5000")
    print("3. Check your Neon dashboard to see the data!")
    print("\nNeon Dashboard: https://console.neon.tech")

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nSetup cancelled.")
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        print("\nPlease follow the manual steps in NEON_MIGRATION.md")
