"""
Gunicorn entry-point.

Usage (Docker / production):
    gunicorn wsgi:app --bind 0.0.0.0:5000 --workers 4
"""

from app import app, cfg
from db import init_db

# Bootstrap the database schema on import so gunicorn workers
# see an initialised table without running app.py directly.
init_db(cfg.DATABASE_URL)
