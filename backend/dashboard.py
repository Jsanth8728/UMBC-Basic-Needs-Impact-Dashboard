"""Dashboard aggregates from source spreadsheets stored in PostgreSQL."""
import psycopg2
from fastapi import APIRouter, Depends, HTTPException
from database import get_db
from login import get_current_user
from dashboard_data import MEASURES, parse_metrics

router = APIRouter(prefix="/api/dashboard", dependencies=[Depends(get_current_user)])


@router.get("")
def dashboard(db=Depends(get_db)):
    # Same access boundary as source files: current approved accounts.
    try:
        db.cursor.execute("SELECT file_name, contents, up_dte FROM files WHERE contents IS NOT NULL ORDER BY up_dte DESC NULLS LAST, file_name")
        files = db.cursor.fetchall()
        db.cursor.execute("""
            SELECT s.story_id, s.student_name, s.story_date, s.department, s.quote, f.up_dte, s.source_file
            FROM student_stories s JOIN files f ON f.file_name = s.source_file
            ORDER BY s.story_date DESC, f.up_dte DESC NULLS LAST, s.story_id, s.source_file
        """)
        story_rows = db.cursor.fetchall()
    except psycopg2.Error:
        db.connect.rollback()
        raise HTTPException(503, "Unable to load dashboard data. Please try again.") from None
    records, sources = {}, []
    updated = None
    stories = {}
    story_counts = {}
    for story_id, student_name, story_date, department, quote, uploaded, source_file in story_rows:
        story_counts[source_file] = story_counts.get(source_file, 0) + 1
        stories.setdefault(story_id, {"id": story_id, "attribution": student_name,
            "date": story_date.isoformat(), "month": story_date.strftime("%Y-%m"),
            "departmentId": department, "quote": quote})
        if uploaded and (updated is None or uploaded > updated):
            updated = uploaded
    for name, contents, uploaded in files:
        try:
            rows = parse_metrics(name, bytes(contents))
        except ValueError as exc:
            sources.append({"name": name, "status": "invalid", "message": str(exc)})
            continue
        story_count = story_counts.get(name, 0)
        if not rows and not story_count:
            sources.append({"name": name, "status": "unsupported", "message": "No supported dashboard rows. Use department, report_month (or event_date), and supported metric columns."})
            continue
        count = 0
        for row in rows:
            key = (row["departmentId"], row["month"], row["measureId"])
            if key not in records:
                records[key] = row
                count += 1
        sources.append({"name": name, "status": "included" if count or story_count else "superseded", "records": count, "stories": story_count})
        if count and uploaded and (updated is None or uploaded > updated):
            updated = uploaded
    rows = sorted(records.values(), key=lambda row: (row["month"], row["departmentId"], row["measureId"]))
    departments = sorted({row["departmentId"] for row in rows} | {row["departmentId"] for row in stories.values()})
    used = {row["measureId"] for row in rows}
    return {
        "configured": True, "updatedAt": updated.isoformat() if updated else None,
        "departments": [{"id": name, "name": name} for name in departments],
        "measures": [{"id": key, "label": label, "unit": unit} for key, (label, unit) in MEASURES.items() if key in used],
        "records": rows, "stories": list(stories.values()), "sources": sources,
    }
