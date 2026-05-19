"""
Migration: Add nickname column to users table.

Usage:
  cd backend
  set PYTHONPATH=.
  python scripts/migrate_add_nickname.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import engine
from sqlalchemy import text


def migrate():
    with engine.connect() as conn:
        # Check if column already exists
        result = conn.execute(text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name='users' AND column_name='nickname'"
        ))
        if result.fetchone():
            print("[OK] Column 'nickname' already exists in users table.")
            return

        conn.execute(text(
            "ALTER TABLE users ADD COLUMN nickname VARCHAR(50) NOT NULL DEFAULT ''"
        ))
        conn.commit()
        print("[OK] Added 'nickname' column to users table.")


if __name__ == "__main__":
    migrate()
