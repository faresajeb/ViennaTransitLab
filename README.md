
# ViennaTransitLab

![Python](https://img.shields.io/badge/Python-3.12-blue)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-336791)
![PostGIS](https://img.shields.io/badge/PostGIS-3.5-green)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6)
![Docker](https://img.shields.io/badge/Docker-Infrastructure-2496ED)
![Tests](https://img.shields.io/badge/Tests-176_passed-brightgreen)
![Status](https://img.shields.io/badge/Status-In_Development-orange)

## Overview

ViennaTransitLab is a data engineering, spatial analytics
and full-stack application project focused on Vienna's
public transportation network.

The project transforms official GTFS transportation data
into a structured spatial database and provides the
foundation for interactive network exploration,
scheduled service analysis and geographic accessibility
assessment.

It is developed collaboratively by two developers,
combining data engineering, data science, backend
development and frontend visualization.

## Key Features

### Data Engineering

- Automated GTFS data ingestion and validation.
- Scalable, chunk-based data transformation.
- Compressed Apache Parquet storage.
- GTFS time conversion supporting overnight services.
- Service calendar expansion and exception handling.
- Transactional PostgreSQL bulk loading.
- Automated data quality and integrity checks.

### Database and Spatial Infrastructure

- PostgreSQL 17 and PostGIS 3.5.
- Version-controlled Alembic migrations.
- Relational and spatial database indexes.
- Automatically generated spatial geometries.
- Materialized stop-to-route relationships.
- Application-ready transportation views.
- Reusable materialized-view refresh pipeline.
- Docker-based database infrastructure.

### Application and Analytics Roadmap

- FastAPI REST API.
- Interactive React and TypeScript dashboard.
- Leaflet-based transportation network explorer.
- Stop searching and transport mode filtering.
- Geographic and nearby-stop queries.
- Scheduled service frequency analysis.
- Accessibility and spatial coverage analysis.
- Scheduled departure exploration.

The database and application-ready data layer are
implemented. Backend integration and analytical
features are under active development.

## Development Dataset

The original development snapshot was obtained
from the official Wiener Linien GTFS dataset.

| Metric | Value |
|---|---:|
| Loaded database records | 10,734,558 |
| GTFS stop records | 4,348 |
| GTFS route records | 942 |
| Trip records | 469,823 |
| Stop-time records | 8,965,866 |
| Geographic shape points | 1,219,418 |
| Stop-route relationships | 40,361 |
| Multimodal stop records | 384 |
| Active service identifiers | 1,115 |

### Transport Modes

| Mode | Route records | Associated stops |
|---|---:|---:|
| Bus | 604 | 3,507 |
| Tram | 272 | 1,005 |
| Metro | 66 | 220 |

Mode-specific stop counts overlap because some
stops serve multiple transport modes.

The dataset represents scheduled transportation
services, not real-time vehicle movement or
passenger demand.

GTFS stop records do not necessarily correspond
to unique physical stations, and route records
do not necessarily represent distinct public
transport lines.

## System Architecture

```mermaid
flowchart TD
    A[Official GTFS Dataset] --> B[Data Ingestion]
    B --> C[Data Validation]
    C --> D[Transformation Pipeline]
    D --> E[Apache Parquet]
    E --> F[PostgreSQL Bulk Loading]

    subgraph DB[PostgreSQL and PostGIS]
        F --> G[gtfs schema]
        G --> H[transport schema]
        G --> I[analytics schema - planned]
    end

    H -.-> J[FastAPI Backend]
    I -.-> J
    J -.-> K[React and TypeScript Frontend]
    K -.-> L[Interactive Map and Analytics Dashboard]
```

Solid connections represent the implemented
database pipeline. Dashed connections represent
ongoing or planned application integration.

## Database Architecture

A single shared database is organized into
three schemas.

| Schema | Responsibility |
|---|---|
| gtfs | Transformed source data and relational constraints |
| transport | Application-ready transportation data |
| analytics | Future analytical results |

The transport schema currently exposes two
materialized views:

- `transport.stop_routes`
- `transport.stops`

These provide precomputed transportation
relationships and preserve the existing
stop API response structure.

## Performance Results

### Data Transformation

| Metric | Result |
|---|---:|
| Original extracted data size | 864.32 MiB |
| Processed Parquet size | 71.92 MiB |
| Storage reduction | 91.68% |
| Transformation duration | 160.83 seconds |

### Database Query Optimization

| Operation | Before | After | Observed speedup |
|---|---:|---:|---:|
| Stop-route lookup | 30,680.343 ms | 380.509 ms | 80.63x |
| Nearby-stop lookup | 1,852.164 ms | 143.417 ms | 12.91x |
| Daily scheduled trips | 224.256 ms | 15.683 ms | 14.30x |

### Application-Ready Query Performance

| Operation | Execution time |
|---|---:|
| Individual stop retrieval | 0.193 ms |
| Metro filtering | 10.252 ms |
| Case-insensitive stop search | 3.031 ms |

These are observed PostgreSQL execution times
from the development environment.

The measurements are individual observations,
not controlled repeated benchmark averages.

Database execution times exclude network
communication, API processing and serialization.

Further details are available in the
[performance documentation](docs/DATABASE_PERFORMANCE.md).

## Technology Stack

| Layer | Technologies |
|---|---|
| Data processing | Python, pandas, PyArrow |
| Data storage | Apache Parquet |
| Database | PostgreSQL, PostGIS |
| Database integration | SQLAlchemy, Psycopg, GeoAlchemy2 |
| Database migrations | Alembic |
| Backend | FastAPI |
| Frontend | React, TypeScript |
| Mapping | Leaflet |
| Infrastructure | Docker, Docker Compose |
| Testing | pytest |
| Version control | Git, GitHub |

## Repository Structure

```text
ViennaTransitLab/
├── analytics/
├── data/
│   ├── raw/
│   └── processed/
├── database/
│   ├── migrations/
│   │   └── versions/
│   ├── connection.py
│   ├── refresh_views.py
│   └── verify_loading.py
├── docs/
├── notebooks/
├── pipelines/
├── tests/
├── .env.example
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── requirements.txt
└── README.md
```

Backend and frontend development is maintained
on a separate feature branch until integration.

Raw datasets, processed datasets, local credentials
and virtual environments are excluded from Git.

## Getting Started

### Prerequisites

- Python 3.12
- Git
- Docker and Docker Compose

The original development environment uses
Windows and PowerShell.

### 1. Clone the Repository

```powershell
git clone https://github.com/faresajeb/ViennaTransitLab.git
cd ViennaTransitLab
git switch develop
```

The database integration changes must be
available on the checked-out branch before
running the following commands.

### 2. Configure the Python Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Configure the Database

```powershell
Copy-Item .env.example .env
```

Replace the placeholder password in `.env`
with a secure local password.

Never commit the local environment file.

Start the database:

```powershell
docker compose up -d db
docker compose ps
```

Once the database is healthy:

```powershell
python -m database.connection
```

### 4. Prepare the Dataset

```powershell
python -m pipelines.download_gtfs
python -m pipelines.validate_gtfs
python -m pipelines.run_transformation
```

### 5. Initialize a Fresh Database

```powershell
python -m alembic upgrade 0001
python -m pipelines.load_database
python -m alembic upgrade head
```

The database loading operation may take
considerable time depending on the dataset,
hardware and Docker configuration.

Do not repeat bulk loading when the database
already contains source records.

For detailed setup and existing database
instructions, see the
[database setup guide](docs/DATABASE_SETUP.md).

### 6. Run Tests

Standard automated tests:

```powershell
python -m pytest tests/ -q
```

Include live database integration tests:

```powershell
$env:RUN_DB_INTEGRATION = "1"
python -m pytest tests/ -q
Remove-Item Env:RUN_DB_INTEGRATION
```

The development snapshot passed 176 automated
tests, including 15 live database tests.

An additional 10 manual database loading
integration checks were completed successfully.

## Documentation

| Document | Description |
|---|---|
| [Data Sources](docs/DATA_SOURCES.md) | Dataset origin and limitations |
| [Data Transformation](docs/DATA_TRANSFORMATION.md) | Processing pipeline and transformations |
| [Database Setup](docs/DATABASE_SETUP.md) | Installation and initialization |
| [Database Schema](docs/DATABASE_SCHEMA.md) | Tables, relationships and constraints |
| [Database Performance](docs/DATABASE_PERFORMANCE.md) | Benchmarks and optimization |
| [Backend Integration](docs/BACKEND_INTEGRATION.md) | Application-ready data contract and SQL examples |

## Project Roadmap

- [x] Project initialization and repository structure
- [x] GTFS ingestion and data validation
- [x] Scalable data transformation
- [x] PostgreSQL and PostGIS integration
- [x] Relational and spatial indexing
- [x] Application-ready materialized views
- [ ] Backend database integration
- [ ] Network statistics and service frequency analysis
- [ ] Geospatial accessibility analysis
- [ ] Physical station grouping
- [ ] Interactive analytics integration
- [ ] Deployment and production optimization

## Contributors

| Contributor | Responsibilities |
|---|---|
| [Hani Esreb](https://github.com/Haniesreb312) | Data engineering, data science, database architecture, spatial analytics |
| [Fares Ajeb](https://github.com/faresajeb) | Backend engineering, frontend development, API architecture, application integration |

## Data Source

The project uses the official Wiener Linien
GTFS dataset.

[Official GTFS archive](https://www.wienerlinien.at/ogd_realtime/doku/ogd/gtfs/gtfs.zip)

Refer to the data source documentation for
dataset attribution, usage conditions and
known limitations.

ViennaTransitLab is an independent development
project and is not affiliated with Wiener Linien.
