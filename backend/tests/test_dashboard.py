import io
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import Mock

import openpyxl
import psycopg2
from fastapi.testclient import TestClient

from main import app
from database import get_db
from login import get_current_user
from dashboard_data import parse_metrics


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.db.cursor.fetchall.return_value = []
        self.story_rows = []
        self.db.cursor.fetchall.side_effect = lambda: self.story_rows if "FROM student_stories" in self.db.cursor.execute.call_args.args[0] else self.db.cursor.fetchall.return_value
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: {"sub": "A001", "role": "admin"}
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()

    def test_upload_then_dashboard_reads_saved_source(self):
        stored = []
        now = datetime.now(timezone.utc)
        def execute(query, params=None):
            if query.startswith("INSERT INTO files"):
                stored.append((params[0], params[1], now))
            elif query.startswith("SELECT file_name, contents"):
                self.db.cursor.fetchall.return_value = stored
        self.db.cursor.execute.side_effect = execute
        self.db.cursor.fetchone.return_value = (now,)
        content = b"report_month,department,service_visits,food_distributed_lb\n2026-11,Pantry,12,30.5\n"
        response = self.client.post("/api/files", files={"file": ("pantry.csv", content)})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["dashboardRecords"], 2)
        data = self.client.get("/api/dashboard").json()
        self.assertEqual(data["departments"], [{"id": "Pantry", "name": "Pantry"}])
        self.assertEqual({row["measureId"]: row["value"] for row in data["records"]}, {"service_visits": 12, "food_distributed_lb": 30.5})
        self.assertEqual(data["updatedAt"], now.isoformat())
        self.db.connect.commit.assert_called_once()

    def test_demo_files_monthly_and_event_aggregation(self):
        root = Path(__file__).resolve().parents[2] / "demo-data"
        now = datetime.now(timezone.utc)
        self.db.cursor.fetchall.return_value = [(name, (root / name).read_bytes(), now) for name in ("food_pantry.csv", "student_support.csv", "community_events.csv")]
        response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(len(data["departments"]), 3)
        self.assertEqual(len(data["measures"]), 6)
        attendance = next(row for row in data["records"] if row["departmentId"] == "Demo Community Service" and row["month"] == "2026-09" and row["measureId"] == "attendance_count")
        self.assertEqual(attendance["value"], 184)

    def test_latest_upload_wins_without_double_counting(self):
        now = datetime.now(timezone.utc)
        header = b"department,report_month,service_visits\n"
        self.db.cursor.fetchall.return_value = [
            ("new.csv", header + b"Pantry,2026-11,15", now),
            ("old.csv", header + b"Pantry,2026-11,10\nPantry,2026-10,9", now - timedelta(days=1)),
        ]
        data = self.client.get("/api/dashboard").json()
        self.assertEqual([row["value"] for row in data["records"]], [9, 15])

    def test_bad_legacy_and_unrelated_files_are_reported(self):
        self.db.cursor.fetchall.return_value = [
            ("other.csv", b"id,name\n1,Someone", None),
            ("bad.csv", b"department,report_month,service_visits\nPantry,2026-11,-1", None),
        ]
        data = self.client.get("/api/dashboard").json()
        self.assertEqual(data["records"], [])
        self.assertEqual([source["status"] for source in data["sources"]], ["unsupported", "invalid"])

    def test_invalid_metric_upload_is_not_saved(self):
        for value in ("-1", "NaN", "Infinity", "abc"):
            content = f"department,report_month,service_visits\nPantry,2026-11,{value}".encode()
            response = self.client.post("/api/files", files={"file": ("bad.csv", content)})
            self.assertEqual(response.status_code, 422, response.text)
        self.db.cursor.execute.assert_not_called()

    def test_missing_and_zero_are_distinct_and_duplicate_months_rejected(self):
        rows = parse_metrics("test.csv", b"department,report_month,service_visits,volunteer_hours\nPantry,2026-11,0,")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["value"], 0)
        with self.assertRaisesRegex(ValueError, "duplicate monthly"):
            parse_metrics("test.csv", b"department,report_month,service_visits\nPantry,2026-11,1\nPantry,2026-11,2")
        with self.assertRaisesRegex(ValueError, "duplicate event_id"):
            parse_metrics("test.csv", b"department,event_date,event_id,attendance_count\nOffice,2026-11-01,E1,1\nOffice,2026-11-01,E1,1")

    def test_excel_dates_and_multiple_sheets(self):
        book = openpyxl.Workbook()
        for sheet, department in ((book.active, "Pantry"), (book.create_sheet(), "Support")):
            sheet.append(["department", "report_month", "service_visits"])
            sheet.append([department, datetime(2026, 11, 1), 7])
        output = io.BytesIO()
        book.save(output)
        rows = parse_metrics("data.xlsx", output.getvalue())
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["month"] for row in rows}, {"2026-11"})

    def test_authentication_and_database_failure(self):
        self.db.cursor.execute.side_effect = psycopg2.OperationalError()
        self.assertEqual(self.client.get("/api/dashboard").status_code, 503)
        app.dependency_overrides.pop(get_current_user)
        self.assertIn(self.client.get("/api/dashboard").status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
