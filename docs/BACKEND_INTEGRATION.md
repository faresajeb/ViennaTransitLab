
# Backend Database Integration

## Overview

The transport schema provides an application-ready
representation of the underlying GTFS dataset.

The FastAPI backend should use this schema for
ordinary transportation data retrieval instead
of repeatedly joining the large GTFS source tables.

## Responsibility boundaries

Database engineering maintains:

- PostgreSQL and PostGIS infrastructure
- Shared Docker Compose configuration
- Database schemas
- Alembic migrations
- Data ingestion and bulk loading
- Database indexes
- Application-ready and analytical views

Backend engineering maintains:

- SQLAlchemy connectivity and sessions
- Backend models and repositories
- Application services
- FastAPI endpoints
- Pydantic response schemas
- Frontend integration

The project uses one shared migration history
and one shared database configuration.

## Database connection

The local development connection defaults are:

| Parameter | Value |
|---|---|
| Host | 127.0.0.1 |
| Port | 5432 |
| Database | viennatransitlab |
| Username | transitlab |
| Password | Local environment variable |
| SQLAlchemy driver | postgresql+psycopg |

The password must be obtained from the local
environment configuration.

The shared database connection template is
provided in `.env.example`.

SQLAlchemy models for materialized views should
declare their logical primary keys for ORM mapping.

Do not use ORM table creation or independent
migrations to create these database objects.

## Application-ready materialized views

### transport.stops

Provides one record per original GTFS stop ID.

| Column | Type | Description |
|---|---|---|
| stop_id | TEXT | Unique GTFS stop identifier |
| station_id | TEXT | Nullable physical station ID |
| name | TEXT | Stop name |
| lat | DOUBLE PRECISION | Latitude |
| lon | DOUBLE PRECISION | Longitude |
| modes | TEXT[] | Associated transport modes |
| route_ids | TEXT[] | Associated GTFS routes |
| geom | geometry(Point,4326) | Spatial geometry |

The logical primary key is `stop_id`.

The current implementation preserves all GTFS
boarding locations. Physical station grouping
has not yet been implemented.

Consequently, `station_id` is initially NULL.

The `modes` and `route_ids` arrays are sorted,
deduplicated and never NULL.

The `geom` column is intended for database spatial
operations and is not required in the standard
stop API response.

### transport.stop_routes

Provides unique relationships between stops
and GTFS routes.

| Column | Type |
|---|---|
| stop_id | TEXT |
| route_id | TEXT |
| route_short_name | TEXT |
| route_long_name | TEXT |
| route_type | BIGINT |
| transport_type | TEXT |
| mode | TEXT |

The logical composite primary key is:

```text
(stop_id, route_id)
```

This view can be used to retrieve route information
for an individual stop.

## Transport mode vocabulary

| GTFS route_type | Source label | API mode |
|---|---|---|
| 0 | Tram / Light rail | tram |
| 1 | Subway / U-Bahn | metro |
| 3 | Bus | bus |

The current source dataset contains only these
three route types.

The SQL mapping includes `other` as a defensive
fallback for future unsupported route types.

The frontend and backend should use the
standardized lowercase mode values.

## Recommended queries

The following SQL examples demonstrate the
expected repository operations.

Use parameterized SQLAlchemy queries in the
backend rather than interpolating user input.

### Retrieve all stops

```sql
SELECT
    stop_id,
    station_id,
    name,
    lat,
    lon,
    modes,
    route_ids
FROM transport.stops
ORDER BY name, stop_id;
```

### Retrieve an individual stop

```sql
SELECT
    stop_id,
    station_id,
    name,
    lat,
    lon,
    modes,
    route_ids
FROM transport.stops
WHERE stop_id = 'at:49:190:0:1';
```

### Filter by transport mode

```sql
SELECT
    stop_id,
    station_id,
    name,
    lat,
    lon,
    modes,
    route_ids
FROM transport.stops
WHERE modes @> ARRAY['metro']::TEXT[]
ORDER BY name, stop_id;
```

### Case-insensitive name search

```sql
SELECT
    stop_id,
    station_id,
    name,
    lat,
    lon,
    modes,
    route_ids
FROM transport.stops
WHERE name ILIKE '%Karlsplatz%'
ORDER BY name, stop_id;
```

### Retrieve routes serving a stop

```sql
SELECT
    route_id,
    route_short_name,
    route_long_name,
    route_type,
    mode
FROM transport.stop_routes
WHERE stop_id = 'at:49:190:0:1'
ORDER BY route_short_name, route_id;
```

### Geographic bounding-box filter

```sql
SELECT
    stop_id,
    name,
    lat,
    lon,
    modes
FROM transport.stops
WHERE geom && ST_MakeEnvelope(
    16.30,
    48.15,
    16.45,
    48.25,
    4326
);
```

Bounding-box coordinates are supplied in the order:

```text
min_lon, min_lat, max_lon, max_lat
```

### Nearby stops within 500 metres

```sql
SELECT
    stop_id,
    name,
    lat,
    lon,
    modes,
    ST_Distance(
        geom::geography,
        ST_SetSRID(
            ST_MakePoint(16.3738, 48.2082),
            4326
        )::geography
    ) AS distance_m

FROM transport.stops

WHERE ST_DWithin(
    geom::geography,
    ST_SetSRID(
        ST_MakePoint(16.3738, 48.2082),
        4326
    )::geography,
    500
)

ORDER BY distance_m, stop_id;
```

Geography calculations return distances in metres.

## Verified sample records

The following records were extracted from the
development database.

| Stop ID | Name | Latitude | Longitude | Modes | Route count |
|---|---|---|---|---|---|
| at:49:463:0:1 | 11. Haidequerstraße | 48.17539456 | 16.46270556 | bus | 11 |
| at:49:1858:0:1 | Aderklaaer Straße | 48.26342025 | 16.45167425 | metro | 12 |
| at:49:1910:0:1 | Absberggasse | 48.1756222 | 16.39047203 | bus, tram | 23 |
| at:49:190:0:1 | Burgring | 48.20376341 | 16.36416936 | bus, tram | 88 |

The complete Burgring API-compatible JSON record
can be retrieved using:

```sql
SELECT jsonb_pretty(to_jsonb(s) - 'geom')
FROM transport.stops s
WHERE stop_id = 'at:49:190:0:1';
```

This includes all 88 actual route identifiers.

## Network summary

The original development snapshot contains:

| Metric | Value |
|---|---:|
| GTFS stop records | 4348 |
| GTFS route records | 942 |
| Stop-route relationships | 40361 |
| Single-mode stops | 3964 |
| Multimodal stops | 384 |
| Bus-associated stops | 3507 |
| Tram-associated stops | 1005 |
| Metro-associated stops | 220 |

Mode-specific stop counts overlap because some
stops serve multiple transport modes.

The backend should calculate these values
from the database rather than hardcoding them.

## Observed database performance

| Operation | Execution time |
|---|---:|
| Individual stop retrieval | 0.193 ms |
| Metro mode filtering | 10.252 ms |
| Karlsplatz name search | 3.031 ms |

These measurements were collected using
PostgreSQL EXPLAIN ANALYZE.

They exclude query planning, network communication,
application processing and JSON serialization.

## Integration limitations

- Stop records are not necessarily unique physical stations.
- Station grouping has not yet been implemented.
- Route IDs are not necessarily distinct public line names.
- Relationships describe the loaded GTFS snapshot.
- Mode and route associations are not date-filtered.
- Scheduled services do not represent real-time vehicle movement.
- The current dataset contains no S-Bahn route records.
- Materialized views require refreshes after source changes.
- Frequency, accessibility and departure analytics
  will be developed separately.

## API compatibility

The existing stop response contract can be preserved:

- stop_id
- station_id
- name
- lat
- lon
- modes
- route_ids

The backend can retrieve these fields directly
from `transport.stops`.

Pagination, geographic filtering and additional
endpoints should be coordinated between the
database and backend developers.
