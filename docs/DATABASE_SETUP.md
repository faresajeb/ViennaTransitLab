
# Database Setup

## Overview

ViennaTransitLab uses PostgreSQL 17 and PostGIS 3.5
to store, process and serve Vienna public transport
data obtained from the Wiener Linien GTFS dataset.

The project maintains a single shared database
with three schemas:

- `gtfs`: transformed source transportation data.
- `transport`: application-ready transportation data.
- `analytics`: analytical results and derived metrics.

Database infrastructure and schema changes are
managed centrally through Docker Compose and Alembic.

## Prerequisites

- Python 3.12
- Git
- Docker Desktop or a compatible Docker environment
- Docker Compose
- Sufficient disk space for GTFS files, PostgreSQL,
  indexes and temporary database operations

The initial database integration was developed and
tested on Windows using PowerShell.

## 1. Python environment

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If the virtual environment already exists,
activate it instead of recreating it.

## 2. Environment configuration

Create the local environment file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace the placeholder password
with a secure local password.

The configuration template contains:

```dotenv
POSTGRES_DB=viennatransitlab
POSTGRES_USER=transitlab
POSTGRES_PASSWORD=replace_with_local_password
POSTGRES_PORT=5432
```

The database host defaults to `127.0.0.1`.

Never commit the local `.env` file or real
database credentials.

## 3. Start PostgreSQL and PostGIS

Start Docker Desktop, then execute:

```powershell
docker compose up -d db
docker compose ps
```

Wait until the database container reports a healthy
status before continuing.

Verify database connectivity:

```powershell
python -m database.connection
```

The connection test verifies PostgreSQL,
PostGIS and basic spatial functionality.

## 4. Prepare the GTFS dataset

If the processed dataset is not already available,
run the data ingestion and transformation pipelines:

```powershell
python -m pipelines.download_gtfs
python -m pipelines.validate_gtfs
python -m pipelines.run_transformation
```

The transformed Parquet files are stored in:

```text
data/processed/
```

Raw and processed datasets are excluded from Git.

The original development snapshot was downloaded
on November 27, 2026.

Downloading the current GTFS archive may produce
different record counts and service dates.

## 5. Initialize the database

For a fresh, empty database, apply the initial
schema migration:

```powershell
python -m alembic upgrade 0001
```

Load the transformed GTFS records:

```powershell
python -m pipelines.load_database
```

The loading pipeline uses PostgreSQL COPY and
performs the import within a single transaction.

It refuses to load into populated target tables
to prevent accidental duplicate imports.

After the initial loading completes, apply the
remaining migrations:

```powershell
python -m alembic upgrade head
```

This creates the secondary indexes and
application-ready materialized views.

Loading before creating secondary indexes avoids
maintaining those indexes during the initial import.

Verify the migration revision:

```powershell
python -m alembic current
```

The expected revision for Phase 4 is:

```text
0003 (head)
```

## 6. Update database statistics

After initialization:

```powershell
docker compose exec db psql -U transitlab -d viennatransitlab -c "ANALYZE;"
```

This updates the statistics used by the
PostgreSQL query planner.

The command assumes the default database name
and username from `.env.example`.

## 7. Existing database installations

Do not repeat the bulk loading pipeline when
the database already contains GTFS records.

For routine startup:

```powershell
docker compose up -d db
python -m database.connection
python -m alembic current
```

The named Docker volume preserves the database
between normal container restarts.

If an existing installation was migrated to
revision 0003 before loading its source data,
refresh the application views after loading.

## 8. Refresh application-ready views

When the underlying source data changes:

```powershell
python -m database.refresh_views
```

The refresh pipeline updates the materialized
views in dependency order:

1. `transport.stop_routes`
2. `transport.stops`

Both refreshes execute within one transaction.

Ordinary materialized-view refreshes can temporarily
block application queries. Run them during an
appropriate maintenance window.

Refreshing views does not download or replace
the underlying GTFS dataset.

## 9. Execute tests

Run the standard automated test suite:

```powershell
python -m pytest tests/ -q
```

Run the live database integration tests:

```powershell
$env:RUN_DB_INTEGRATION = "1"
python -m pytest tests/ -q
Remove-Item Env:RUN_DB_INTEGRATION
```

Live tests require a populated database and the
application-ready views.

The development snapshot passed 176 automated
tests, including 15 live application-view tests.

Some live tests depend on the original dataset's
transport modes and available stop names.

## 10. Stop the database safely

```powershell
docker compose stop -t 120 db
```

Verify the container status:

```powershell
docker compose ps -a
```

Allow PostgreSQL to complete its shutdown
before closing Docker Desktop.

Do not remove the named database volume unless
a complete database reset is explicitly intended.

## Development reference

Original development environment:

- PostgreSQL: 17.5
- PostGIS: 3.5.2
- GTFS source tables and registries: 11
- Loaded records: 10,734,558
- Application-ready stops: 4,348
- Stop-route relationships: 40,361
- Database size: approximately 2,812 MB

The initial bulk import took approximately
66 minutes on the development machine.

Import duration and database size will vary
depending on hardware and dataset version.
