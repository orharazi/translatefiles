"""
Migration script to add versioning fields to Job model.

This script adds three new columns:
- versions (TEXT): JSON array of version information
- current_version (INTEGER): Current version number (default 1)
- modified_segments_count (INTEGER): Count of modified segments (default 0)
"""

import sqlite3
import sys
import os

# Get database path from environment or use default
DB_PATH = os.environ.get('DATABASE_URL', 'sqlite:///./app.db')
if DB_PATH.startswith('sqlite:///'):
    DB_PATH = DB_PATH.replace('sqlite:///', '')

print(f"Connecting to database: {DB_PATH}")

try:
    # Connect to database
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Check if columns already exist
    cursor.execute("PRAGMA table_info(jobs)")
    columns = [row[1] for row in cursor.fetchall()]

    print(f"Existing columns: {columns}")

    # Add versions column if it doesn't exist
    if 'versions' not in columns:
        print("Adding 'versions' column...")
        cursor.execute("ALTER TABLE jobs ADD COLUMN versions TEXT")
        print("✓ Added 'versions' column")
    else:
        print("✓ Column 'versions' already exists")

    # Add current_version column if it doesn't exist
    if 'current_version' not in columns:
        print("Adding 'current_version' column...")
        cursor.execute("ALTER TABLE jobs ADD COLUMN current_version INTEGER DEFAULT 1 NOT NULL")
        print("✓ Added 'current_version' column")
    else:
        print("✓ Column 'current_version' already exists")

    # Add modified_segments_count column if it doesn't exist
    if 'modified_segments_count' not in columns:
        print("Adding 'modified_segments_count' column...")
        cursor.execute("ALTER TABLE jobs ADD COLUMN modified_segments_count INTEGER DEFAULT 0 NOT NULL")
        print("✓ Added 'modified_segments_count' column")
    else:
        print("✓ Column 'modified_segments_count' already exists")

    # Commit changes
    conn.commit()
    print("\n✓ Migration completed successfully!")

    # Verify new schema
    cursor.execute("PRAGMA table_info(jobs)")
    new_columns = [row[1] for row in cursor.fetchall()]
    print(f"\nNew schema has {len(new_columns)} columns:")
    for col in new_columns:
        print(f"  - {col}")

except Exception as e:
    print(f"\n✗ Migration failed: {e}")
    sys.exit(1)

finally:
    if conn:
        conn.close()
