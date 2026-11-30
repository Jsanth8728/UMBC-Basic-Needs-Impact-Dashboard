import io
import unittest
from datetime import date, datetime, timezone
from unittest.mock import Mock, patch

import openpyxl
import psycopg2
from fastapi.testclient import TestClient

from main import app
from database import get_db
from login import get_current_user
from dashboard_data import parse_metrics, parse_stories
from import_export import validate_file
from student_stories import initialize_stories


STORY_CSV = b'student_name,story_date,department,quote\nAlex Example,2026-11-12,Food Pantry,"The pantry helped me focus on classes, even during a difficult month."\n'
MIXED_CSV = b'department,report_month,service_visits\nFood Pantry,2026-11,12\n\nStudent stories\nname,date,department,quote\nAlex Example,2026-11-12,Food Pantry,"Support made a difference."\n'


class StoryParserTests(unittest.TestCase):
    def test_dedicated_and_section_csv(self):
        for content in (STORY_CSV, MIXED_CSV):
            validate_file("stories.csv", content)
            stories = parse_stories("stories.csv", content)
            self.assertEqual(len(stories), 1)
            self.assertEqual(stories[0]["student_name"], "Alex Example")
            self.assertEqual(stories[0]["date"], "2026-11-12")
            self.assertEqual(stories[0]["department"], "Food Pantry")
        self.assertEqual(parse_metrics("mixed.csv", MIXED_CSV)[0]["value"], 12)
        self.assertEqual(parse_metrics("stories.csv", STORY_CSV), [])

    def test_story_columns_alongside_metric_columns_and_blank_quotes(self):
        content = b'department,report_month,service_visits,student_name,story_date,student_story\nPantry,2026-11,8,Alex,2026-11-12,Helpful\nPantry,2026-12,9,,,\n'
        self.assertEqual(len(parse_metrics("mixed.csv", content)), 2)
        self.assertEqual(len(parse_stories("mixed.csv", content)), 1)

    def test_multiline_unicode_and_duplicate_stories(self):
        content = 'Student Name,Story Date,Department,Student Stories\n"Zoë, Example",2026-11-12,Pantry,"Line one\nLine two"\n"Zoë, Example",2026-11-12,Pantry,"Line one\nLine two"'.encode()
        stories = parse_stories("stories.csv", content)
        self.assertEqual(len(stories), 1)
        self.assertEqual(stories[0]["quote"], "Line one\nLine two")
        self.assertEqual(stories, parse_stories("renamed.csv", content))

    def test_missing_metadata_and_invalid_dates_rejected(self):
        for values in (",2026-11-12,Pantry,Helpful", "Alex,2026-11-12,,Helpful", "Alex,2026-02-30,Pantry,Helpful", "Alex,11/12/2026,Pantry,Helpful", "Alex,,Pantry,Helpful"):
            with self.subTest(values=values), self.assertRaises(ValueError):
                parse_stories("bad.csv", ("student_name,story_date,department,quote\n" + values).encode())
        self.assertEqual(parse_stories("blank.csv", b"student_name,story_date,department,quote\nAlex,2026-11-12,Pantry,"), [])

    def test_excel_story_sheet_with_real_date_cells(self):
        book = openpyxl.Workbook()
        book.active.append(["department", "report_month", "service_visits"])
        book.active.append(["Pantry", "2026-11", 12])
        stories = book.create_sheet("Student stories")
        stories.append(["name", "date", "department", "quote"])
        stories.append(["Alex", datetime(2026, 11, 12), "Pantry", "Helpful"])
        output = io.BytesIO()
        book.save(output)
        self.assertEqual(parse_stories("book.xlsx", output.getvalue())[0]["date"], "2026-11-12")
        self.assertEqual(parse_metrics("book.xlsx", output.getvalue())[0]["value"], 12)


class StoryApiTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: {"sub": "A001", "role": "admin"}
        self.client = TestClient(app)
        self.now = datetime.now(timezone.utc)
        self.db.cursor.fetchone.return_value = (self.now,)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_upload_saves_named_dated_stories_then_dashboard_returns_them(self):
        story_rows = []
        def save(query, rows):
            for filename, story_id, name, story_date, department, quote in rows:
                story_rows.append((story_id, name, date.fromisoformat(story_date), department, quote, self.now, filename))
        self.db.cursor.executemany.side_effect = save
        response = self.client.post("/api/files", files={"file": ("stories.csv", STORY_CSV)})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["dashboardStories"], 1)
        self.assertEqual(response.json()["dashboardRecords"], 0)
        self.db.connect.commit.assert_called_once()
        self.db.cursor.fetchall.side_effect = [[], story_rows + story_rows]
        data = self.client.get("/api/dashboard").json()
        self.assertEqual(len(data["stories"]), 1)
        self.assertEqual(data["stories"][0]["attribution"], "Alex Example")
        self.assertEqual(data["stories"][0]["date"], "2026-11-12")
        self.assertEqual(data["stories"][0]["month"], "2026-11")
        self.assertEqual(data["departments"], [{"id": "Food Pantry", "name": "Food Pantry"}])

    def test_story_failure_rolls_back_entire_upload(self):
        self.db.cursor.executemany.side_effect = psycopg2.OperationalError()
        response = self.client.post("/api/files", files={"file": ("stories.csv", STORY_CSV)})
        self.assertEqual(response.status_code, 503)
        self.db.connect.rollback.assert_called_once()
        self.db.connect.commit.assert_not_called()

    def test_invalid_story_rejected_before_database_write(self):
        response = self.client.post("/api/files", files={"file": ("bad.csv", STORY_CSV.replace(b"2026-11-12", b"2026-02-30"))})
        self.assertEqual(response.status_code, 422)
        self.db.cursor.execute.assert_not_called()

    def test_existing_database_migration_backfills_saved_stories_idempotently(self):
        self.db.cursor.fetchall.return_value = [("old.csv", STORY_CSV), ("unrelated.csv", b"id,name\n1,Example"), ("invalid.csv", b"\xff")]
        with patch("student_stories.DBManager", return_value=self.db):
            initialize_stories()
            initialize_stories()
        self.assertEqual(self.db.cursor.executemany.call_count, 2)
        query, rows = self.db.cursor.executemany.call_args.args
        self.assertIn("ON CONFLICT", query)
        self.assertEqual(rows[0][0], "old.csv")
        self.assertEqual(rows[0][2:5], ("Alex Example", "2026-11-12", "Food Pantry"))
        self.assertEqual(self.db.connect.commit.call_count, 2)
        self.assertEqual(self.db.close.call_count, 2)

    def test_app_startup_runs_story_migration(self):
        with patch("main.initialize_stories") as initialize:
            with TestClient(app) as client:
                self.assertEqual(client.get("/health").status_code, 200)
            initialize.assert_called_once()


if __name__ == "__main__":
    unittest.main()
