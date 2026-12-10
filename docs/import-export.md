# Spreadsheet import and export

Open **Menu → Import / Export** after signing in. Select a CSV UTF-8, Excel
`.xlsx`, or Excel `.xls` file (maximum 10 MB), inspect the preview, then select
**Confirm import**. The server validates the complete source and saves it in
the existing PostgreSQL `files` table. History survives page refreshes and
container restarts with the configured database volume. Duplicate names are
rejected; rename the source file to save another version.

Imports store source spreadsheets and map supported metric columns into dashboard
results on read. Existing supported uploads also appear without re-uploading.
Student story columns (`student_name,story_date,department,quote`) are saved to
the `student_stories` table and appear in the dashboard's horizontal story cards.
Use `YYYY-MM-DD` dates. See `demo-data/student_stories.csv` for an example or
`demo-data/metrics_with_stories.csv` to include a separate Student stories section.
See [dashboard mapping](dashboard.md#spreadsheet-mapping) for required headers,
units, and the newest-upload replacement rule. Other formats are saved for export
with a message explaining that they contain no dashboard metrics. Imports do not
create accounts, attendance, or meeting records.

Use **Export data** to select a saved file and download CSV or Excel `.xlsx`.
CSV includes the first worksheet; Excel includes every worksheet. Exports
include all rows, even though previews show only 10 rows and 12 columns.
**Download** in history retrieves the original source bytes. Conversion may
not preserve advanced Excel features such as charts or macros; use the original
download when those features matter.

Empty files, incorrect extensions, damaged or password protected workbooks,
invalid UTF-8, malformed CSV quotes, uneven CSV columns, oversized files,
duplicate filenames, and failed transfers show errors on the page. CSV uses
commas as separators and supports quoted commas, escaped quotes, and multiline
fields. All file API routes require a current approved account.

Run frontend checks with `npm test` and `npm run build` inside `Front End`.
Install `backend/requirements-dev.txt`, then run
`python -m unittest discover -s tests -v` inside `backend` for API and login
regression tests. Start the stack with `docker compose up -d --build` and open
<http://localhost:5173/HomePage.html#import-export>.
