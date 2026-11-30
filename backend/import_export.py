"""Validate and persist source spreadsheets, including supported dashboard metrics."""
import csv
import io
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile

import openpyxl
import psycopg2
import xlrd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response

from database import get_db
from login import get_current_user
from dashboard_data import parse_metrics, parse_stories, split_sections
from student_stories import save_stories

router = APIRouter(prefix="/api/files", dependencies=[Depends(get_current_user)])
MAX_BYTES = 10 * 1024 * 1024
csv.field_size_limit(MAX_BYTES)


def validate_file(name, contents):
    extension = Path(name).suffix.lower()
    if extension not in (".csv", ".xls", ".xlsx"):
        raise ValueError("Choose a CSV (.csv) or Excel (.xls, .xlsx) file.")
    if not contents:
        raise ValueError("This file is empty. Choose a file containing data.")
    if len(contents) > MAX_BYTES:
        raise ValueError("Choose a file no larger than 10 MB.")
    if extension == ".csv":
        try:
            text = contents.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("CSV files must use UTF-8 encoding. Save the file as CSV UTF-8 and try again.") from None
        if "\0" in text:
            raise ValueError("This is not a valid CSV file. Save it as CSV UTF-8 and try again.")
        try:
            rows = list(csv.reader(io.StringIO(text, newline=""), strict=True))
        except csv.Error as exc:
            raise ValueError(f"Malformed CSV: {exc}.") from None
        tables = list(split_sections(rows))
        if not tables:
            raise ValueError("This file contains no data.")
        for table in tables:
            width = len(table[0][1])
            for number, row in table:
                if len(row) != width:
                    raise ValueError(f"CSV row {number} has {len(row)} columns; expected {width}.")
        return
    try:
        if extension == ".xlsx":
            with ZipFile(io.BytesIO(contents)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 100 * 1024 * 1024:
                    raise ValueError("The expanded Excel workbook exceeds 100 MB. Split it into smaller files.")
            workbook = openpyxl.load_workbook(io.BytesIO(contents), read_only=True, data_only=False)
            try:
                populated = False
                for sheet in workbook:
                    for row in sheet.iter_rows(values_only=True):
                        if any(value is not None and str(value).strip() for value in row):
                            populated = True
            finally:
                workbook.close()
        else:
            workbook = xlrd.open_workbook(file_contents=contents, on_demand=True)
            try:
                populated = any(str(value).strip() for sheet in workbook.sheets()
                                for index in range(sheet.nrows) for value in sheet.row_values(index))
            finally:
                workbook.release_resources()
    except ValueError as exc:
        if str(exc).startswith("The expanded"):
            raise
        raise ValueError("Unable to read this Excel workbook. It may be damaged, password protected, or have the wrong extension.") from None
    except Exception:
        raise ValueError("Unable to read this Excel workbook. It may be damaged, password protected, or have the wrong extension.") from None
    if not populated:
        raise ValueError("This workbook contains no data.")


def metadata(name, date):
    return {"id": name, "name": name, "addedAt": date.isoformat() if date else None, "status": "good"}


@router.get("")
def list_files(db=Depends(get_db)):
    db.cursor.execute("SELECT file_name, up_dte FROM files WHERE contents IS NOT NULL ORDER BY up_dte DESC, file_name")
    return [metadata(*row) for row in db.cursor.fetchall()]


@router.post("", status_code=201)
async def import_file(file: UploadFile = File(...), db=Depends(get_db)):
    name = (file.filename or "").replace("\\", "/").split("/")[-1]
    if not name or len(name) > 255 or any(ord(char) < 32 for char in name):
        raise HTTPException(422, "Choose a file with a valid name of at most 255 characters.")
    contents = await file.read(MAX_BYTES + 1)
    try:
        validate_file(name, contents)
        dashboard_rows = parse_metrics(name, contents)
        stories = parse_stories(name, contents)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    try:
        db.cursor.execute(
            "INSERT INTO files (file_name, contents, up_dte) VALUES (%s, %s, NOW()) RETURNING up_dte",
            (name, contents),
        )
        date = db.cursor.fetchone()[0]
        save_stories(db, name, stories)
        db.connect.commit()
    except psycopg2.errors.UniqueViolation:
        db.connect.rollback()
        raise HTTPException(409, "A file with this name already exists. Rename your file before importing.") from None
    except psycopg2.Error:
        db.connect.rollback()
        raise HTTPException(503, "Unable to save the file. Please try again.") from None
    return {**metadata(name, date), "dashboardRecords": len(dashboard_rows), "dashboardStories": len(stories)}


@router.get("/{name}")
def download_file(name: str, db=Depends(get_db)):
    db.cursor.execute("SELECT contents FROM files WHERE file_name = %s", (name,))
    row = db.cursor.fetchone()
    if not row or row[0] is None:
        raise HTTPException(404, "This file is no longer available. Refresh the file history.")
    return Response(bytes(row[0]), media_type="application/octet-stream",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name, safe='')}"})
