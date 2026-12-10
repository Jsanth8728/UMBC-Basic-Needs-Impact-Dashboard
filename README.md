# UMBC Basic Needs Impact Dashboard

The UMBC Basic Needs Impact Dashboard is a web application developed as part of our **CMSC 447 course at the University of Maryland, Baltimore County (UMBC)**. The project brings basic-needs reporting into one place so users can explore service activity, compare departmental data, and see student stories alongside measurable outcomes.

## Features

- **Impact overview:** View metric cards and monthly trends, with filters for department and reporting month.
- **Department comparisons:** Compare reported measures across selected departments and view exact values in a table.
- **Student stories:** Browse imported testimonials with student names, dates, and departmental affiliations.
- **Spreadsheet import:** Preview and upload CSV, XLS, and XLSX files up to 10 MB, with validation and persistent upload history.
- **Data export:** Export saved spreadsheets as CSV or XLSX, or download the original uploaded file.
- **Account access:** Sign in with an email address, username, or campus ID. Access requires an approved, unexpired account.
- **User management:** Administrators can create and edit accounts, assign roles, manage approval status, and set expiration dates.

The application supports `admin`, `staff`, `dean`, and `student` roles. All approved, unexpired accounts can access the dashboard and import/export features; account management is restricted to administrators.

## Technology

| Layer | Tools |
| --- | --- |
| Frontend | React 18, JavaScript, CSS, Vite, SheetJS |
| Backend | Python 3.12, FastAPI, Uvicorn, PyJWT |
| Database | PostgreSQL 17, psycopg2 |
| Spreadsheet processing | openpyxl, xlrd, SheetJS |
| Local deployment | Docker Compose, Nginx |
| Tests | Node.js test runner, Python unittest, FastAPI TestClient |

## Run with Docker

Install Docker with Docker Compose support, then run the following steps from the repository root.

1. Create or update the root `.env` file with your local configuration:

   ```dotenv
   POSTGRES_DB=basic_needs
   POSTGRES_USER=basic_needs_user
   POSTGRES_PASSWORD=replace_with_a_local_database_password
   JWT_SECRET_KEY=replace_with_a_long_random_secret
   ```

   Replace the example values before starting the application. Keep your local secrets private.

2. Build and start the services:

   ```sh
   docker compose up -d --build
   ```

3. Open the application at [http://localhost:5173/HomePage.html](http://localhost:5173/HomePage.html).

   The backend also exposes [interactive API documentation](http://localhost:8000/docs) and a [health endpoint](http://localhost:8000/health).

On the first database initialization, Docker runs `database.sql` to create the schema and load seed records. PostgreSQL data persists in the `postgres_data` volume between container restarts. Changes to `database.sql` are not automatically applied to an existing volume. The backend separately initializes the student stories table and backfills supported stories from existing uploads at startup.

To view service logs or stop the stack:

```sh
docker compose logs -f
docker compose down
```

### Demo login

A newly initialized database includes this administrator account:

| Field | Value |
| --- | --- |
| Campus ID | `A001` |
| Username | `john_smith` |
| Password | `admin123` |

These credentials come from the repository's seed data and are intended for local course demonstrations. Sign-in also checks account approval and expiration, so an expired seed account must be updated before it can be used.

## Try the dashboard

1. Sign in and open **Menu > Import / Export**.
2. Select a valid spreadsheet from `demo-data/`, review its preview, and choose **Confirm import**.
3. Return to **Home** to view the imported metrics and stories.
4. Adjust the department and month filters, then select departments in the comparison section.
5. Return to **Import / Export** to export a saved file or download its original contents.

The four `umbc_sample_*_2026.csv` files provide monthly metrics and student stories spanning January through November 2026. All sample values and testimonials are fictional demonstration data. In these samples, department names represent students' academic affiliations.

### Supported spreadsheet data

Metric spreadsheets need a `department` column and either `report_month` (`YYYY-MM`) for monthly totals or `event_date` (`YYYY-MM-DD`) for event records. Supported metric columns are:

| Column | Unit |
| --- | --- |
| `service_visits` | Visits |
| `food_distributed_lb` | Pounds |
| `volunteer_hours` | Hours |
| `meal_vouchers_issued` | Vouchers |
| `emergency_grants_usd` | US dollars |
| `attendance_count` | Attendances |

Blank metrics remain unreported; explicit zeroes are displayed as zero. For overlapping department, month, and metric combinations, the newest uploaded file takes precedence. Duplicate filenames are rejected, so rename a revised file before uploading it.

Student stories use `student_name`, `story_date`, `department`, and `quote` columns. They can appear alongside metrics or in a separate supported story section or worksheet. Imports save source files and supported stories; they do not create accounts, meetings, or attendance records.

See [dashboard data formats and behavior](docs/dashboard.md) and [spreadsheet import/export details](docs/import-export.md) for the full mapping and validation rules.

## Frontend development

To work on the frontend with Vite, use Node.js 22.12 or later in the Node 22 release line, matching the Docker image's major version. With the Docker backend and database running, stop the Docker frontend to free port 5173, then start Vite:

```sh
docker compose stop frontend
cd "Front End"
npm install
npm run dev
```

Vite opens `/HomePage.html` and proxies API requests to the backend at `http://localhost:8000`.

## Tests and build

Run the frontend tests and production build from `Front End/`:

```sh
npm install
npm test
npm run build
```

Run backend regression tests from `backend/` using a Python environment with the development dependencies installed:

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

The test suites cover spreadsheet transfers, dashboard data processing, login behavior, and student stories.

## Project structure

```text
Front End/
  src/
    components/       Shared dashboard and file-transfer components
    pages/            Login, dashboard, import/export, and user management
    styles/           Shared styling
    utils/            API and spreadsheet utilities
    main.js           React application entry point
  tests/              Frontend regression tests
  Dockerfile          Frontend build and Nginx runtime
backend/
  main.py             FastAPI application entry point
  database.py         PostgreSQL connection and query helpers
  login.py            Authentication and token validation
  role_management.py  Account administration and permissions
  dashboard.py        Dashboard API
  dashboard_data.py   Spreadsheet-to-dashboard mapping
  import_export.py    File upload, history, and download API
  student_stories.py  Story storage and backfill
  migrations/         Student stories database migration
  tests/              Backend regression tests
demo-data/            Sample spreadsheets and validation examples
docs/                 Detailed feature documentation
compose.yaml          Frontend, backend, and database services
database.sql          Initial database schema and seed data
```

## Current scope

This repository is a CMSC 447 course project. Authentication currently compares passwords directly with stored values. Approved users share access to uploaded files, dashboard aggregates, and imported stories; department filters control the display and do not enforce department-specific permissions. Imported story names and quotes are visible to signed-in users immediately after import.
