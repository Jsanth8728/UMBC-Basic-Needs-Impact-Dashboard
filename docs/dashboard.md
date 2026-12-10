# Impact dashboard

The dashboard requests `GET /api/dashboard` on load and on Refresh. Vite proxies `/api` to localhost:8000 during development;
the existing Nginx configuration proxies it to the backend in Docker.

The authenticated backend reads original spreadsheet bytes from PostgreSQL's
existing `files` table and returns `configured: true`. Stories are stored in the
`student_stories` table. Startup creates this table in existing databases and
backfills supported stories from saved spreadsheets. No re-upload is needed.
Missing records are not treated as real zeroes.

## Spreadsheet mapping

CSV UTF-8, XLS, and XLSX use the first populated row of each sheet as headers.
Headers are trimmed and case insensitive. Include `department` and either
`report_month` (`YYYY-MM`) for monthly totals or `event_date` (`YYYY-MM-DD`)
for event rows. Excel date cells also work. Supported additive metric columns:

| Column | Display unit |
| --- | --- |
| `service_visits` | visits |
| `food_distributed_lb` | lb |
| `volunteer_hours` | hours |
| `meal_vouchers_issued` | vouchers |
| `emergency_grants_usd` | USD |
| `attendance_count` | attendances |

The metric CSVs in `demo-data` use these formats. Unknown columns never appear
in the dashboard. Blank metric cells are
unreported; explicit zeroes are reported. Negative, nonfinite, and invalid metric
values are rejected before upload. Duplicate monthly metrics or event IDs within
a workbook are rejected. Event rows are summed into monthly totals within a file.
Event attendance and service visits remain separate measures.

### Complete UMBC sample CSVs

The four `demo-data/umbc_sample_*_2026.csv` files can be imported together:

| File | Months | Monthly rows | Student stories |
| --- | --- | ---: | ---: |
| `umbc_sample_winter_2026.csv` | January–March 2026 | 24 | 8 |
| `umbc_sample_spring_2026.csv` | April–June 2026 | 24 | 8 |
| `umbc_sample_summer_2026.csv` | July–August 2026 | 16 | 8 |
| `umbc_sample_fall_2026.csv` | September–November 2026 | 24 | 8 |

Each file includes `report_month`, `department`, all six supported metric
columns above, and `student_name`, `story_date`, `quote`, and `notes`. Stories
appear in the final month of each file, one per department. Other rows have
blank story fields. Numeric zeroes represent explicitly reported zero activity.
Counts are whole numbers, food is in pounds, time is in hours, and grants are
in USD. `notes` is preserved in the source file but is not a dashboard metric.
`event_id`, `event_date`, and `event_name` belong to the alternative event-row
format demonstrated by `community_events.csv`; these files use monthly totals.

All values and student stories are fictional demonstration data, not UMBC
operational statistics or real testimonials. Here, `department` identifies the
student's academic affiliation for comparison, not the unit delivering services.
These samples do not assert that the academic departments operate basic-needs
programs. Months do not overlap across the four files.

The eight department names were verified on December 9, 2026 against
[UMBC's Department Chairs and Program Directors listing](https://facultyaffairs.umbc.edu/academic-leaders/):
Computer Science and Electrical Engineering; Information Systems; Mechanical
Engineering; Chemistry and Biochemistry; Mathematics and Statistics; Economics;
Psychology; and Sociology, Anthropology, and Public Health. Spelling is consistent
across all four files. The older demo files and intentionally invalid CSVs are
retained as existing examples.

Newest upload wins per exact department name, month, and metric across files;
filename ascending breaks timestamp ties. Older files can still supply other
months or metrics. Event files must contain a complete monthly snapshot for each
reported metric, rather than incremental batches. This prevents uploading another
version from doubling totals. Use consistent department spelling across sources.
The API includes source diagnostics; the dashboard does not display source files.
Unrelated files remain available for download/export and contribute no metrics.
Invalid legacy files are skipped without hiding valid sources.

Returning Home after an upload remounts and fetches the dashboard; Refresh fetches
again. The frontend sends the login bearer token. Access currently matches the
file API: all current approved accounts can read all saved files and aggregates.
There is no department-specific access model in the existing file storage.

## Student stories

Upload a story CSV with `student_name,story_date,department,quote` headers.
Each nonblank quote requires a name, a valid full date (`YYYY-MM-DD`), and a
department. Blank quotes are skipped. Headers are case insensitive; spaces and
hyphens are treated as underscores. Aliases: `name`/`story_name`, `date`,
`story_department`, and `story_quote`/`student_story`/`student_stories`.
`event_date` can also provide the date in event files.

Stories can be included as columns alongside metrics, in a separate Excel
worksheet, or in a separate CSV section introduced by a standalone
`Student stories` row followed by story headers. CSV sections can have different
column counts, but rows within each section must match that section's header.
See `demo-data/student_stories.csv` and `demo-data/metrics_with_stories.csv`.

Uploads save the source file and story records in one transaction. Startup runs
`backend/migrations/001_student_stories.sql` and backfills existing saved stories
idempotently. Names, dates, departments, and quotes are queryable columns in
`student_stories`, linked to the original filename. Identical story content is
deduplicated across uploads and displayed newest story date first. Importing
a populated story publishes it to signed-in dashboard users without a separate
approval step. Names are displayed exactly as imported.

The dashboard shows the quote, name, department, and full date on a horizontal
row of cards. Swipe, scroll, use the previous/next buttons, or focus the row and
use keyboard scrolling. Department and inclusive month filters apply to stories,
including departments with stories and no numeric metrics.

## Response contract

The department comparison section uses the global month range and its own
department checkboxes; the Overview department selector applies to the
overview cards and charts. Only measures reported by two or more departments
in at least one common month are offered for comparison. Each department has
its own overlaid line and can be selected in the checklist beside the graph.
No departments are selected initially. Selecting one department shows its line;
checking additional departments adds their lines. The checklist scrolls vertically
and appears above the graph on narrow screens. The expandable table
shows exact values, including explicit zeroes and unreported values.

Shared measure IDs must represent identical definitions, units, and reporting
granularity across sources. Different units or meanings must have separate IDs,
even when source labels are the same. No automatic unit conversions or label
matching are performed. Missing monthly records break the line instead of
implying zero or interpolating through missing periods. The backend must only
return departments and aggregates the current user is authorized to compare.

```json
{
  "configured": true,
  "updatedAt": "2026-10-23T16:00:00Z",
  "departments": [{ "id": "example", "name": "Example office" }],
  "measures": [{ "id": "visits", "label": "Service visits", "unit": "visits" }],
  "records": [{ "departmentId": "example", "month": "2026-10", "measureId": "visits", "value": 120 }],
  "stories": [{ "id": "story-1", "departmentId": "example", "month": "2026-10", "date": "2026-10-23", "quote": "The support helped me focus on classes.", "attribution": "Alex Example" }]
}
```

Metric cards and chart titles use the measure labels in the response. No sample
metric cards are shown when the response contains no measures.

Measures and departments come from the response; the UI does not require fixed
office names or a fixed number of metrics. `USD` units use currency formatting.
Missing records display a dash, while explicit zero values display zero.
From and Through are inclusive reporting months; all cards, charts, and stories
follow the same date and department filters. Blank dates include all months.
Records must represent additive monthly aggregates. Do not send overlapping
totals, student-level rows, or non-additive distinct-student counts. Deduplication
and source mapping belong in the backend after departmental formats are approved.

The endpoint enforces existing account authentication, approval, and expiry checks.
Department-specific restrictions require a future file ownership/permissions model;
client filters do not provide access control. Uploaded stories follow the same
authenticated account access as metrics and files.

## References reviewed

- [SRS v2](https://docs.google.com/document/d/1xkzzrA1lFRJjvdki9CWNtpO8dBv2_TloXRgDHYw4fd4/edit)
- [SDD](https://docs.google.com/document/d/1M1-e4AUjfAxXnYA3L8qJd0mHoPcSSziSeA9DNruzHVI/edit)
- [Meeting notes](https://docs.google.com/document/d/1kKXOPf11-XLBkQlpzniyBlqzNdKA-wEQQYaIJgCNpj0/edit)
- [UMBC colors](https://styleguide.umbc.edu/umbc-colors/): black #000000,
  gold #fdb515, secondary teal #007176 and gray #636466.

Run `npm test` and `npm run build` in `Front End`.
