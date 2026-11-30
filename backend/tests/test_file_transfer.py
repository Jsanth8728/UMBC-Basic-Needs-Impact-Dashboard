import io
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock
from pathlib import Path

import openpyxl
import psycopg2
from fastapi import FastAPI
from fastapi.testclient import TestClient

import import_export
from database import get_db
from login import get_current_user


class FileTransferTests(unittest.TestCase):
    def setUp(self):
        self.db = Mock()
        self.app = FastAPI()
        self.app.include_router(import_export.router)
        self.app.dependency_overrides[get_db] = lambda: self.db
        self.app.dependency_overrides[get_current_user] = lambda: {"sub": "A001", "role": "admin"}
        self.client = TestClient(self.app)

    def upload(self, name, contents):
        return self.client.post("/api/files", files={"file": (name, contents)})

    def test_csv_saved_listed_and_downloaded_without_changing_bytes(self):
        content = b'ID,Name\r\n001,"Smith, John"\r\n'
        date = datetime.now(timezone.utc)
        self.db.cursor.fetchone.return_value = (date,)
        response = self.upload("students.csv", content)
        self.assertEqual(response.status_code, 201, response.text)
        self.db.connect.commit.assert_called_once()
        self.assertEqual(self.db.cursor.execute.call_args.args[1], ("students.csv", content))
        self.db.cursor.fetchall.return_value = [("students.csv", date)]
        self.assertEqual(self.client.get("/api/files").json(), [{key: value for key, value in response.json().items() if key not in ("dashboardRecords", "dashboardStories")}])
        self.db.cursor.fetchone.return_value = (memoryview(content),)
        download = self.client.get("/api/files/students.csv")
        self.assertEqual(download.content, content)
        self.assertIn("attachment", download.headers["content-disposition"])

    def test_excel_upload(self):
        book = openpyxl.Workbook()
        book.active.append(["Name", "Value"])
        book.active.append(["Test", 10])
        book.create_sheet("Second").append(["Other", 20])
        output = io.BytesIO()
        book.save(output)
        self.db.cursor.fetchone.return_value = (datetime.now(timezone.utc),)
        self.assertEqual(self.upload("data.xlsx", output.getvalue()).status_code, 201)
        self.assertEqual(self.upload("data.xls", (Path(__file__).parent / "fixtures" / "transfer.xls").read_bytes()).status_code, 201)

    def test_blank_excel_is_rejected(self):
        output = io.BytesIO()
        openpyxl.Workbook().save(output)
        response = self.upload("empty.xlsx", output.getvalue())
        self.assertEqual(response.status_code, 422)
        self.assertIn("no data", response.json()["detail"])
        self.db.cursor.execute.assert_not_called()

    def test_invalid_files_are_rejected_before_database_write(self):
        for name, content, detail in [
            ("file.txt", b"hello", "Choose a CSV"),
            ("empty.csv", b"", "empty"),
            ("empty.csv", b" \n,,", "no data"),
            ("bad.csv", b'a,b\n1,"unfinished', "Malformed CSV"),
            ("bad.csv", b"a,b\n1,2,3", "row 2"),
            ("bad.csv", b"\xff", "UTF-8"),
            ("bad.csv", b"a\0b", "valid CSV"),
            ("bad.xlsx", b"not excel", "Unable to read"),
            ("bad.xls", b"not excel", "Unable to read"),
            ("big.csv", b"a" * (import_export.MAX_BYTES + 1), "10 MB"),
        ]:
            with self.subTest(name=name, detail=detail):
                response = self.upload(name, content)
                self.assertEqual(response.status_code, 422, response.text)
                self.assertIn(detail, response.json()["detail"])
        self.db.cursor.execute.assert_not_called()

    def test_duplicate_and_database_failure_are_reported(self):
        for error, status in [(psycopg2.errors.UniqueViolation(), 409), (psycopg2.OperationalError(), 503)]:
            self.db.cursor.execute.side_effect = error
            self.assertEqual(self.upload("data.csv", b"a,b\n1,2").status_code, status)
        self.assertEqual(self.db.connect.rollback.call_count, 2)

    def test_missing_file_and_unauthenticated_requests(self):
        self.db.cursor.fetchone.return_value = None
        self.assertEqual(self.client.get("/api/files/missing.csv").status_code, 404)
        del self.app.dependency_overrides[get_current_user]
        self.assertIn(self.client.get("/api/files").status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
