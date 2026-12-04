
"""Add relational and spatial indexes.

Revision ID: 0002
Revises: 0001
"""

from alembic import op


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create indexes for application and analytical queries."""

    # -------------------------------------------------
    # Relational indexes
    # -------------------------------------------------

    # Find trips and routes associated with a stop.
    op.execute("""
        CREATE INDEX ix_stop_times_stop_trip
        ON gtfs.stop_times (stop_id, trip_id)
    """)

    # Find trips associated with a service.
    op.execute("""
        CREATE INDEX ix_trips_service_id
        ON gtfs.trips (service_id)
    """)

    # Find trips associated with a route.
    op.execute("""
        CREATE INDEX ix_trips_route_id
        ON gtfs.trips (route_id)
    """)

    # Find trips associated with a geographic shape.
    op.execute("""
        CREATE INDEX ix_trips_shape_id
        ON gtfs.trips (shape_id)
    """)

    # Find active services on a specific date.
    op.execute("""
        CREATE INDEX ix_service_dates_date_service
        ON gtfs.service_dates (
            service_date,
            service_id
        )
    """)

    # -------------------------------------------------
    # Spatial indexes
    # -------------------------------------------------

    # Geographic bounding-box and map queries.
    op.execute("""
        CREATE INDEX ix_stops_geom
        ON gtfs.stops
        USING GIST (geom)
    """)

    # Distance and nearby-stop queries in metres.
    op.execute("""
        CREATE INDEX ix_stops_geography
        ON gtfs.stops
        USING GIST ((geom::geography))
    """)

    # Spatial queries involving geographic shape points.
    op.execute("""
        CREATE INDEX ix_shapes_geom
        ON gtfs.shapes
        USING GIST (geom)
    """)


def downgrade() -> None:
    """Remove secondary indexes in reverse order."""

    op.execute("DROP INDEX gtfs.ix_shapes_geom")
    op.execute("DROP INDEX gtfs.ix_stops_geography")
    op.execute("DROP INDEX gtfs.ix_stops_geom")

    op.execute(
        "DROP INDEX gtfs.ix_service_dates_date_service"
    )

    op.execute("DROP INDEX gtfs.ix_trips_shape_id")
    op.execute("DROP INDEX gtfs.ix_trips_route_id")
    op.execute("DROP INDEX gtfs.ix_trips_service_id")
    op.execute("DROP INDEX gtfs.ix_stop_times_stop_trip")
