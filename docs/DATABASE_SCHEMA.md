
# Database Schema

## Overview

ViennaTransitLab uses PostgreSQL 17 and PostGIS 3.5.

The database is organized into three schemas:

| Schema | Responsibility |
|---|---|
| gtfs | Transformed source transportation data |
| transport | Application-ready transportation data |
| analytics | Future analytical results |

Schema changes are managed through Alembic.

The database schema documented here corresponds
to migration revision 0003.

## Source tables

The gtfs schema contains eleven tables.

### gtfs.agency

Stores transportation operators.

| Column | Type | Nullable |
|---|---|---|
| agency_id | TEXT | No |
| agency_name | TEXT | No |
| agency_url | TEXT | No |
| agency_timezone | TEXT | No |
| agency_lang | TEXT | Yes |
| agency_fare_url | TEXT | Yes |

Primary key: agency_id.

Development records: 2.

### gtfs.services

Registry of service identifiers.

| Column | Type | Nullable |
|---|---|---|
| service_id | TEXT | No |

Primary key: service_id.

Development records: 1,123.

The registry provides a common reference for
calendar records, calendar exceptions, expanded
service dates and trips.

### gtfs.shape_ids

Registry of unique geographic shape identifiers.

| Column | Type | Nullable |
|---|---|---|
| shape_id | TEXT | No |

Primary key: shape_id.

Development records: 6,632.

### gtfs.routes

Stores GTFS route definitions.

| Column | Type | Nullable |
|---|---|---|
| route_id | TEXT | No |
| agency_id | TEXT | No |
| route_short_name | TEXT | Yes |
| route_long_name | TEXT | Yes |
| route_type | BIGINT | No |
| route_color | TEXT | Yes |
| route_text_color | TEXT | Yes |
| transport_type | TEXT | No |

Primary key: route_id.

Foreign key:

- agency_id references gtfs.agency.agency_id.

Constraint:

- route_type must be non-negative.

Development records: 942.

### gtfs.stops

Stores original GTFS boarding locations.

| Column | Type | Nullable |
|---|---|---|
| stop_id | TEXT | No |
| stop_name | TEXT | No |
| stop_lat | DOUBLE PRECISION | No |
| stop_lon | DOUBLE PRECISION | No |
| zone_id | TEXT | Yes |
| geom | geometry(Point,4326) | Generated |

Primary key: stop_id.

Constraints:

- Latitude between -90 and 90.
- Longitude between -180 and 180.

The geometry is generated automatically using:

```sql
ST_SetSRID(
    ST_MakePoint(stop_lon, stop_lat),
    4326
)
```

Development records: 4,348.

Stop identifiers represent individual GTFS stop
records, not necessarily unique physical stations.

### gtfs.calendar

Stores recurring weekly service schedules.

| Column | Type | Nullable |
|---|---|---|
| service_id | TEXT | No |
| monday | BOOLEAN | No |
| tuesday | BOOLEAN | No |
| wednesday | BOOLEAN | No |
| thursday | BOOLEAN | No |
| friday | BOOLEAN | No |
| saturday | BOOLEAN | No |
| sunday | BOOLEAN | No |
| start_date | DATE | No |
| end_date | DATE | No |

Primary key: service_id.

Foreign key:

- service_id references gtfs.services.service_id.

Constraint:

- end_date must not precede start_date.

Development records: 1,123.

### gtfs.calendar_dates

Stores exceptions to recurring service schedules.

| Column | Type | Nullable |
|---|---|---|
| service_id | TEXT | No |
| date | DATE | No |
| exception_type | BIGINT | No |

Composite primary key:

- service_id
- date

Foreign key:

- service_id references gtfs.services.service_id.

The exception_type must be either:

- 1: service added.
- 2: service removed.

Development records: 28,076.

### gtfs.service_dates

Stores the expanded service calendar after
applying calendar exceptions.

| Column | Type | Nullable |
|---|---|---|
| service_id | TEXT | No |
| service_date | DATE | No |

Composite primary key:

- service_id
- service_date

Foreign key:

- service_id references gtfs.services.service_id.

Development records: 37,205.

### gtfs.shapes

Stores geographic points describing route paths.

| Column | Type | Nullable |
|---|---|---|
| shape_id | TEXT | No |
| shape_pt_lat | DOUBLE PRECISION | No |
| shape_pt_lon | DOUBLE PRECISION | No |
| shape_pt_sequence | BIGINT | No |
| shape_dist_traveled | DOUBLE PRECISION | Yes |
| geom | geometry(Point,4326) | Generated |

Composite primary key:

- shape_id
- shape_pt_sequence

Foreign key:

- shape_id references gtfs.shape_ids.shape_id.

Constraints:

- Valid latitude and longitude ranges.
- Non-negative point sequence.
- Distance must be finite and non-negative
  when supplied.

Geometry is generated automatically from
longitude and latitude.

Development records: 1,219,418.

### gtfs.trips

Stores scheduled trip definitions.

| Column | Type | Nullable |
|---|---|---|
| route_id | TEXT | No |
| service_id | TEXT | No |
| trip_id | TEXT | No |
| shape_id | TEXT | Yes |
| trip_headsign | TEXT | Yes |
| direction_id | BIGINT | Yes |
| block_id | TEXT | Yes |

Primary key: trip_id.

Foreign keys:

- route_id references gtfs.routes.route_id.
- service_id references gtfs.services.service_id.
- shape_id references gtfs.shape_ids.shape_id.

Constraint:

- direction_id must be 0 or 1 when supplied.

Development records: 469,823.

### gtfs.stop_times

Stores scheduled arrivals and departures
at individual stops.

| Column | Type | Nullable |
|---|---|---|
| trip_id | TEXT | No |
| arrival_time | TEXT | No |
| departure_time | TEXT | No |
| stop_id | TEXT | No |
| stop_sequence | BIGINT | No |
| pickup_type | BIGINT | Yes |
| drop_off_type | BIGINT | Yes |
| shape_dist_traveled | DOUBLE PRECISION | Yes |
| arrival_seconds | BIGINT | No |
| departure_seconds | BIGINT | No |

Composite primary key:

- trip_id
- stop_sequence

Foreign keys:

- trip_id references gtfs.trips.trip_id.
- stop_id references gtfs.stops.stop_id.

Constraints:

- Arrival seconds must be non-negative.
- Departure seconds must not precede arrival seconds.
- Stop sequence must be non-negative.
- Pickup and drop-off types must be between
  0 and 3 when supplied.
- Distance must be finite and non-negative
  when supplied.

Original GTFS time strings are preserved.

Numeric time columns support values beyond
86,400 seconds to represent services operating
after midnight within the original service day.

Development records: 8,965,866.

## Database relationships

```mermaid
erDiagram
    AGENCY ||--o{ ROUTES : operates
    ROUTES ||--o{ TRIPS : contains
    SERVICES ||--o{ TRIPS : schedules
    SERVICES ||--o| CALENDAR : defines
    SERVICES ||--o{ CALENDAR_DATES : modifies
    SERVICES ||--o{ SERVICE_DATES : expands
    SHAPE_IDS ||--o{ SHAPES : contains
    SHAPE_IDS o|--o{ TRIPS : describes
    TRIPS ||--o{ STOP_TIMES : contains
    STOPS ||--o{ STOP_TIMES : serves
```

## Source record counts

| Table | Records |
|---|---:|
| agency | 2 |
| services | 1123 |
| shape_ids | 6632 |
| routes | 942 |
| stops | 4348 |
| calendar | 1123 |
| calendar_dates | 28076 |
| service_dates | 37205 |
| shapes | 1219418 |
| trips | 469823 |
| stop_times | 8965866 |
| Total | 10734558 |

These counts describe the original development
snapshot and may change with newer GTFS releases.

## Application-ready materialized views

### transport.stop_routes

Stores unique stop-to-route relationships
derived from stop_times, trips and routes.

| Column | Type |
|---|---|
| stop_id | TEXT |
| route_id | TEXT |
| route_short_name | TEXT |
| route_long_name | TEXT |
| route_type | BIGINT |
| transport_type | TEXT |
| mode | TEXT |

Logical unique key:

- stop_id
- route_id

Mode mapping:

- 0: tram
- 1: metro
- 3: bus
- Other values: other

Development records: 40,361.

### transport.stops

Provides application-ready stop information.

| Column | Type |
|---|---|
| stop_id | TEXT |
| station_id | TEXT |
| name | TEXT |
| lat | DOUBLE PRECISION |
| lon | DOUBLE PRECISION |
| modes | TEXT[] |
| route_ids | TEXT[] |
| geom | geometry(Point,4326) |

Logical unique key: stop_id.

The view preserves all source GTFS stop records
using a left join with aggregated relationships.

Mode and route arrays are sorted, deduplicated
and never NULL.

The station_id column is initially NULL
because physical station grouping has not
yet been implemented.

Development records: 4,348.

These materialized views are derived from the
source tables and are refreshed after source
data changes.

## Source indexes

The initial schema contains primary key indexes.

Migration 0002 adds the following indexes:

| Index | Method | Columns |
|---|---|---|
| ix_stop_times_stop_trip | B-tree | stop_id, trip_id |
| ix_trips_service_id | B-tree | service_id |
| ix_trips_route_id | B-tree | route_id |
| ix_trips_shape_id | B-tree | shape_id |
| ix_service_dates_date_service | B-tree | service_date, service_id |
| ix_stops_geom | GiST | geom |
| ix_stops_geography | GiST | geom::geography |
| ix_shapes_geom | GiST | geom |

## Application indexes

Migration 0003 adds the following indexes:

| Index | Method | Columns |
|---|---|---|
| ix_transport_stop_routes_unique | Unique B-tree | stop_id, route_id |
| ix_transport_stop_routes_route_id | B-tree | route_id |
| ix_transport_stop_routes_mode | B-tree | mode |
| ix_transport_stops_stop_id | Unique B-tree | stop_id |
| ix_transport_stops_name | B-tree | name |
| ix_transport_stops_modes | GIN | modes |
| ix_transport_stops_route_ids | GIN | route_ids |
| ix_transport_stops_geom | GiST | geom |
| ix_transport_stops_geography | GiST | geom::geography |

## Schema integrity

The current database contains:

- 3 project schemas.
- 11 source tables.
- 11 primary key constraints.
- 10 foreign key constraints.
- 16 explicit CHECK constraints.
- 17 additional indexes.
- 2 generated geometry columns.
- 2 application-ready materialized views.

## Migration history

| Revision | Description |
|---|---|
| 0001 | Core GTFS schema |
| 0002 | Relational and spatial indexes |
| 0003 | Application-ready transport views |

Alembic migrations are the authoritative
definition of the project database.

## Analytics schema

The analytics schema is reserved for future
derived results, including:

- Network statistics.
- Scheduled service frequency.
- Geographic accessibility.
- Spatial coverage.
- Temporal transport patterns.

No analytical tables or views have been
implemented in this schema as of revision 0003.

## Limitations

GTFS route IDs do not necessarily correspond
to distinct public line names.

GTFS stops are not yet grouped into physical
stations.

Application-ready route relationships describe
the complete loaded snapshot and are not
filtered by service date.

Database constraints enforce important
structural rules but do not constitute full
validation of every GTFS specification rule.
