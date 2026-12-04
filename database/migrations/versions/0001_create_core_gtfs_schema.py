
"""Create core GTFS database schema.

Revision ID: 0001
Revises: None
"""

from alembic import op


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create database schemas and core GTFS tables."""

    # -------------------------------------------------
    # Database schemas
    # -------------------------------------------------

    op.execute("CREATE SCHEMA gtfs")
    op.execute("CREATE SCHEMA transport")
    op.execute("CREATE SCHEMA analytics")

    # -------------------------------------------------
    # 1. Agency
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.agency (
            agency_id TEXT PRIMARY KEY,
            agency_name TEXT NOT NULL,
            agency_url TEXT NOT NULL,
            agency_timezone TEXT NOT NULL,
            agency_lang TEXT,
            agency_fare_url TEXT
        )
    """)

    # -------------------------------------------------
    # 2. Service identifier registry
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.services (
            service_id TEXT PRIMARY KEY
        )
    """)

    # -------------------------------------------------
    # 3. Shape identifier registry
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.shape_ids (
            shape_id TEXT PRIMARY KEY
        )
    """)

    # -------------------------------------------------
    # 4. Routes
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.routes (
            route_id TEXT PRIMARY KEY,

            agency_id TEXT NOT NULL
                REFERENCES gtfs.agency(agency_id),

            route_short_name TEXT,
            route_long_name TEXT,
            route_type BIGINT NOT NULL,
            route_color TEXT,
            route_text_color TEXT,
            transport_type TEXT NOT NULL,

            CONSTRAINT routes_type_check
                CHECK (route_type >= 0)
        )
    """)

    # -------------------------------------------------
    # 5. Stops
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.stops (
            stop_id TEXT PRIMARY KEY,
            stop_name TEXT NOT NULL,
            stop_lat DOUBLE PRECISION NOT NULL,
            stop_lon DOUBLE PRECISION NOT NULL,
            zone_id TEXT,

            geom geometry(Point, 4326)
                GENERATED ALWAYS AS (
                    ST_SetSRID(
                        ST_MakePoint(stop_lon, stop_lat),
                        4326
                    )
                ) STORED,

            CONSTRAINT stops_latitude_check
                CHECK (stop_lat BETWEEN -90 AND 90),

            CONSTRAINT stops_longitude_check
                CHECK (stop_lon BETWEEN -180 AND 180)
        )
    """)

    # -------------------------------------------------
    # 6. Regular service calendar
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.calendar (
            service_id TEXT PRIMARY KEY
                REFERENCES gtfs.services(service_id),

            monday BOOLEAN NOT NULL,
            tuesday BOOLEAN NOT NULL,
            wednesday BOOLEAN NOT NULL,
            thursday BOOLEAN NOT NULL,
            friday BOOLEAN NOT NULL,
            saturday BOOLEAN NOT NULL,
            sunday BOOLEAN NOT NULL,

            start_date DATE NOT NULL,
            end_date DATE NOT NULL,

            CONSTRAINT calendar_date_range_check
                CHECK (end_date >= start_date)
        )
    """)

    # -------------------------------------------------
    # 7. Calendar exceptions
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.calendar_dates (
            service_id TEXT NOT NULL
                REFERENCES gtfs.services(service_id),

            date DATE NOT NULL,
            exception_type BIGINT NOT NULL,

            PRIMARY KEY (service_id, date),

            CONSTRAINT calendar_exception_type_check
                CHECK (exception_type IN (1, 2))
        )
    """)

    # -------------------------------------------------
    # 8. Expanded service dates
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.service_dates (
            service_id TEXT NOT NULL
                REFERENCES gtfs.services(service_id),

            service_date DATE NOT NULL,

            PRIMARY KEY (service_id, service_date)
        )
    """)

    # -------------------------------------------------
    # 9. Shape points
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.shapes (
            shape_id TEXT NOT NULL
                REFERENCES gtfs.shape_ids(shape_id),

            shape_pt_lat DOUBLE PRECISION NOT NULL,
            shape_pt_lon DOUBLE PRECISION NOT NULL,
            shape_pt_sequence BIGINT NOT NULL,
            shape_dist_traveled DOUBLE PRECISION,

            geom geometry(Point, 4326)
                GENERATED ALWAYS AS (
                    ST_SetSRID(
                        ST_MakePoint(
                            shape_pt_lon,
                            shape_pt_lat
                        ),
                        4326
                    )
                ) STORED,

            PRIMARY KEY (shape_id, shape_pt_sequence),

            CONSTRAINT shapes_latitude_check
                CHECK (shape_pt_lat BETWEEN -90 AND 90),

            CONSTRAINT shapes_longitude_check
                CHECK (shape_pt_lon BETWEEN -180 AND 180),

            CONSTRAINT shapes_sequence_check
                CHECK (shape_pt_sequence >= 0),

            CONSTRAINT shapes_distance_check
                CHECK (
                    shape_dist_traveled >= 0
                    AND shape_dist_traveled < 'Infinity'::double precision
                )
        )
    """)

    # -------------------------------------------------
    # 10. Trips
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.trips (
            route_id TEXT NOT NULL
                REFERENCES gtfs.routes(route_id),

            service_id TEXT NOT NULL
                REFERENCES gtfs.services(service_id),

            trip_id TEXT PRIMARY KEY,

            shape_id TEXT
                REFERENCES gtfs.shape_ids(shape_id),

            trip_headsign TEXT,
            direction_id BIGINT,
            block_id TEXT,

            CONSTRAINT trips_direction_check
                CHECK (direction_id IN (0, 1))
        )
    """)

    # -------------------------------------------------
    # 11. Stop times
    # -------------------------------------------------

    op.execute("""
        CREATE TABLE gtfs.stop_times (
            trip_id TEXT NOT NULL
                REFERENCES gtfs.trips(trip_id),

            arrival_time TEXT NOT NULL,
            departure_time TEXT NOT NULL,

            stop_id TEXT NOT NULL
                REFERENCES gtfs.stops(stop_id),

            stop_sequence BIGINT NOT NULL,
            pickup_type BIGINT,
            drop_off_type BIGINT,
            shape_dist_traveled DOUBLE PRECISION,

            arrival_seconds BIGINT NOT NULL,
            departure_seconds BIGINT NOT NULL,

            PRIMARY KEY (trip_id, stop_sequence),

            CONSTRAINT stop_times_sequence_check
                CHECK (stop_sequence >= 0),

            CONSTRAINT stop_times_arrival_check
                CHECK (arrival_seconds >= 0),

            CONSTRAINT stop_times_departure_check
                CHECK (
                    departure_seconds >= arrival_seconds
                ),

            CONSTRAINT stop_times_pickup_check
                CHECK (pickup_type IN (0, 1, 2, 3)),

            CONSTRAINT stop_times_dropoff_check
                CHECK (drop_off_type IN (0, 1, 2, 3)),

            CONSTRAINT stop_times_distance_check
                CHECK (
                    shape_dist_traveled >= 0
                    AND shape_dist_traveled < 'Infinity'::double precision
                )
        )
    """)


def downgrade() -> None:
    """Remove core GTFS tables and database schemas."""

    # Drop dependent tables before their parent tables.

    op.execute("DROP TABLE gtfs.stop_times")
    op.execute("DROP TABLE gtfs.trips")
    op.execute("DROP TABLE gtfs.shapes")
    op.execute("DROP TABLE gtfs.service_dates")
    op.execute("DROP TABLE gtfs.calendar_dates")
    op.execute("DROP TABLE gtfs.calendar")
    op.execute("DROP TABLE gtfs.stops")
    op.execute("DROP TABLE gtfs.routes")
    op.execute("DROP TABLE gtfs.shape_ids")
    op.execute("DROP TABLE gtfs.services")
    op.execute("DROP TABLE gtfs.agency")

    op.execute("DROP SCHEMA analytics")
    op.execute("DROP SCHEMA transport")
    op.execute("DROP SCHEMA gtfs")
