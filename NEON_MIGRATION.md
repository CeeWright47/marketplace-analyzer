# Neon Postgres Migration Guide

## Step 1: Create Neon Account & Database

1. Go to https://neon.tech
2. Sign up (free tier available)
3. Click "Create Project"
4. Name it: "Marketplace Analyzer"
5. Select region closest to you
6. Click "Create Project"

## Step 2: Get Your Connection String

1. In Neon dashboard, click on your project
2. Go to "Dashboard" tab
3. Find "Connection Details" section
4. Copy the **Connection string** (looks like this):
   ```
   postgresql://username:password@ep-xxx-xxx.us-east-2.aws.neon.tech/neondb?sslmode=require
   ```
5. **Save this connection string** - you'll need it!

## Step 3: Install PostgreSQL Driver

We need to install `psycopg2` (PostgreSQL adapter for Python):

```bash
pip install psycopg2-binary
```

## Step 4: Update web_app_simple.py

Replace line 24 (SQLite database URI) with your Neon connection string:

**BEFORE:**
```python
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///marketplace_users.db'
```

**AFTER:**
```python
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://your-neon-connection-string-here'
```

Paste your full connection string from Step 2.

## Step 5: Create Database Tables

Run this Python script to create all tables in Neon:

```python
from web_app_simple import app, db

with app.app_context():
    db.create_all()
    print("✓ All tables created in Neon Postgres!")
```

Save as `create_neon_tables.py` and run:
```bash
python create_neon_tables.py
```

## Step 6: Verify Connection

Check your Neon dashboard:
1. Go to "Tables" tab
2. You should see:
   - `user` table
   - `analysis_request` table

## Step 7: Test Your App

1. Stop your current Flask app (Ctrl+C)
2. Start it again: `python web_app_simple.py`
3. Go to http://localhost:5000
4. Sign up for a new account
5. Check Neon dashboard - you should see the user!

## Benefits of Neon vs SQLite

✅ **No file limits** - SQLite locks with multiple users  
✅ **Automatic backups** - Neon backs up every 24 hours  
✅ **Scalable** - Handles thousands of concurrent users  
✅ **Branching** - Test database changes safely  
✅ **Connection pooling** - Better performance  
✅ **Analytics** - Built-in query insights  

## Troubleshooting

**Error: "No module named 'psycopg2'"**
```bash
pip install psycopg2-binary
```

**Error: "connection refused"**
- Check your connection string is correct
- Make sure you copied the entire string including `?sslmode=require`

**Error: "password authentication failed"**
- Reset your database password in Neon dashboard
- Get a fresh connection string

## Migration Checklist

- [ ] Create Neon account
- [ ] Create project
- [ ] Copy connection string
- [ ] Install psycopg2-binary
- [ ] Update database URI in web_app_simple.py
- [ ] Run create_all() to create tables
- [ ] Test signup/login
- [ ] Verify users in Neon dashboard

## Production Tips

1. **Use environment variable for connection string:**
   ```python
   import os
   app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///marketplace_users.db')
   ```

2. **Enable SSL (already in Neon URLs):**
   ```
   ?sslmode=require
   ```

3. **Connection pooling (for high traffic):**
   ```python
   app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
       'pool_size': 10,
       'pool_recycle': 3600,
   }
   ```

## Need Help?

- Neon Docs: https://neon.tech/docs
- Discord: https://discord.gg/92vNTzKDGp
- Dashboard: https://console.neon.tech

That's it! Your app will now use Neon Postgres instead of SQLite. 🚀
