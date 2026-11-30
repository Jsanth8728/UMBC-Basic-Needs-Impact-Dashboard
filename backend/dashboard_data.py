"""Explicit additive metric mapping shared by uploads and dashboard reads."""
import csv
import hashlib
import io
import json
import math
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
import openpyxl
import xlrd

MEASURES = {
    "service_visits": ("Service visits", "visits"),
    "food_distributed_lb": ("Food distributed", "lb"),
    "volunteer_hours": ("Volunteer hours", "hours"),
    "meal_vouchers_issued": ("Meal vouchers issued", "vouchers"),
    "emergency_grants_usd": ("Emergency grants", "USD"),
    "attendance_count": ("Event attendance", "attendances"),
}


def worksheets(name, contents):
    extension = Path(name).suffix.lower()
    if extension == ".csv":
        yield list(csv.reader(io.StringIO(contents.decode("utf-8-sig"), newline=""), strict=True))
    elif extension == ".xlsx":
        book = openpyxl.load_workbook(io.BytesIO(contents), read_only=True, data_only=True)
        try:
            for sheet in book:
                yield list(sheet.iter_rows(values_only=True))
        finally:
            book.close()
    elif extension == ".xls":
        book = xlrd.open_workbook(file_contents=contents, on_demand=True)
        try:
            for sheet in book.sheets():
                yield [[xlrd.xldate_as_datetime(cell.value, book.datemode) if cell.ctype == xlrd.XL_CELL_DATE else cell.value
                        for cell in sheet.row(index)] for index in range(sheet.nrows)]
        finally:
            book.release_resources()


def text(value):
    return "" if value is None else str(value).strip()


def header(value):
    return re.sub(r"[\s-]+", "_", text(value).lower())


def split_sections(rows):
    """A standalone Student stories row starts a new table with its own header."""
    section = []
    for number, row in enumerate(rows, 1):
        if not any(text(cell) for cell in row):
            continue
        if header(row[0]) == "student_stories" and not any(text(cell) for cell in row[1:]):
            if section:
                yield section
            section = []
        else:
            section.append((number, row))
    if section:
        yield section


def sections(name, contents):
    for sheet in worksheets(name, contents):
        yield from split_sections(sheet)


def parse_metrics(name, contents):
    totals, monthly_keys, event_ids = {}, set(), set()
    try:
        for populated in sections(name, contents):
            headers = [header(cell) for cell in populated[0][1]]
            metrics = [key for key in MEASURES if key in headers]
            if not metrics or "department" not in headers or not ({"report_month", "event_date"} & set(headers)):
                continue
            if len(headers) != len(set(headers)):
                raise ValueError("Dashboard columns must have unique names.")
            monthly = "report_month" in headers
            for number, values in populated[1:]:
                if len(values) != len(headers):
                    raise ValueError(f"Row {number}: expected {len(headers)} columns.")
                row = dict(zip(headers, values))
                if not any(text(row.get(metric)) for metric in metrics):
                    continue
                department = text(row.get("department"))
                if not department:
                    raise ValueError(f"Row {number}: department is required.")
                raw = row.get("report_month" if monthly else "event_date")
                if isinstance(raw, (date, datetime)):
                    raw = raw.strftime("%Y-%m" if monthly else "%Y-%m-%d")
                raw = text(raw)
                pattern = r"\d{4}-(0[1-9]|1[0-2])" if monthly else r"\d{4}-\d{2}-\d{2}"
                if not re.fullmatch(pattern, raw):
                    raise ValueError(f"Row {number}: use {'YYYY-MM' if monthly else 'YYYY-MM-DD'} dates.")
                date.fromisoformat(raw + "-01" if monthly else raw)
                month = raw[:7]
                if not monthly and text(row.get("event_id")):
                    event_key = (department, text(row["event_id"]))
                    if event_key in event_ids:
                        raise ValueError(f"Row {number}: duplicate event_id.")
                    event_ids.add(event_key)
                for metric in metrics:
                    value = text(row.get(metric))
                    if not value:
                        continue
                    try:
                        value = Decimal(value)
                    except InvalidOperation:
                        raise ValueError(f"Row {number}: {metric} must be a nonnegative finite number.") from None
                    if not value.is_finite() or value < 0 or not math.isfinite(float(value)):
                        raise ValueError(f"Row {number}: {metric} must be a nonnegative finite number.")
                    key = (department, month, metric)
                    if key in monthly_keys or (monthly and key in totals):
                        raise ValueError(f"Row {number}: duplicate monthly metric for {department}, {month}, {metric}.")
                    if monthly:
                        monthly_keys.add(key)
                    totals[key] = totals.get(key, Decimal(0)) + value
                    if not math.isfinite(float(totals[key])):
                        raise ValueError(f"Row {number}: {metric} total is too large.")
    except ValueError:
        raise
    except Exception:
        raise ValueError("Unable to read dashboard data from this spreadsheet.") from None
    return [{"departmentId": department, "month": month, "measureId": metric, "value": float(value)}
            for (department, month, metric), value in totals.items()]


def parse_stories(name, contents):
    stories = {}
    try:
        for populated in sections(name, contents):
            headers = [header(cell) for cell in populated[0][1]]
            quote_col = next((key for key in ("story_quote", "quote", "student_story", "student_stories") if key in headers), None)
            if not quote_col:
                continue
            if len(headers) != len(set(headers)):
                raise ValueError("Story columns must have unique names.")
            name_col = next((key for key in ("student_name", "story_name", "name") if key in headers), None)
            date_col = next((key for key in ("story_date", "date", "event_date") if key in headers), None)
            dept_col = next((key for key in ("story_department", "department") if key in headers), None)
            for number, values in populated[1:]:
                row = dict(zip(headers, values))
                quote = text(row.get(quote_col))
                if not quote:
                    continue
                student_name = text(row.get(name_col))
                department = text(row.get(dept_col))
                raw_date = row.get(date_col)
                if isinstance(raw_date, (date, datetime)):
                    raw_date = raw_date.strftime("%Y-%m-%d")
                raw_date = text(raw_date)
                if not student_name or not department:
                    raise ValueError(f"Row {number}: stories require student_name and department.")
                try:
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_date):
                        raise ValueError()
                    date.fromisoformat(raw_date)
                except ValueError:
                    raise ValueError(f"Row {number}: stories require a valid story_date (YYYY-MM-DD).") from None
                identity = json.dumps([student_name, raw_date, department, quote], ensure_ascii=False)
                story_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()
                stories[story_id] = {"id": story_id, "student_name": student_name,
                                     "date": raw_date, "department": department, "quote": quote}
    except ValueError:
        raise
    except Exception:
        raise ValueError("Unable to read student stories from this spreadsheet.") from None
    return list(stories.values())
