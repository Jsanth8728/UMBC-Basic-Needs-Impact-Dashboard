"""Story persistence and idempotent startup migration for existing databases."""
from pathlib import Path

from database import DBManager
from dashboard_data import parse_stories

INSERT_STORY = """
    INSERT INTO student_stories (source_file, story_id, student_name, story_date, department, quote)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (source_file, story_id) DO NOTHING
"""


def save_stories(db, filename, stories):
    if stories:
        db.cursor.executemany(INSERT_STORY, [
            (filename, story["id"], story["student_name"], story["date"], story["department"], story["quote"])
            for story in stories
        ])


def initialize_stories():
    """Create the table and backfill stories in saved spreadsheets atomically."""
    db = DBManager()
    try:
        db.cursor.execute((Path(__file__).parent / "migrations" / "001_student_stories.sql").read_text(encoding="utf-8"))
        db.cursor.execute("SELECT file_name, contents FROM files WHERE contents IS NOT NULL")
        for filename, contents in db.cursor.fetchall():
            try:
                stories = parse_stories(filename, bytes(contents))
            except ValueError:
                continue  # Existing unsupported files must not prevent startup.
            save_stories(db, filename, stories)
        db.connect.commit()
    except Exception:
        db.connect.rollback()
        raise
    finally:
        db.close()
