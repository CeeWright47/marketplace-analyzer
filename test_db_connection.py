from dotenv import load_dotenv
import os
from sqlalchemy import create_engine, text

load_dotenv()

DATABASE_URL = os.getenv('DATABASE_URL')
print(f"Database type: {'PostgreSQL' if DATABASE_URL.startswith('postgresql') else 'SQLite'}")
print(f"Attempting connection...")

try:
    engine = create_engine(DATABASE_URL)
    conn = engine.connect()
    print("✓ Database connection successful!")
    
    result = conn.execute(text('SELECT version()')).fetchone()
    print(f"PostgreSQL version: {result[0][:80]}")
    
    conn.close()
    print("\n✓ All tests passed! Your database connection is working correctly.")
except Exception as e:
    print(f"✗ Connection failed: {e}")
