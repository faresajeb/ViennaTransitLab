
"""Create application-ready transport views.

Revision ID: 0003
Revises: 0002
"""

from alembic import op


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create materialized transport views and indexes."""

    # -------------------------------------------------
    # 1. Materialized stop-to-route relationships
    # -------------------------------------------------

    op.execute("""
        CREATE MATERIALIZED VIEW transport.stop_routes AS

        SELECT DISTINCT
            st.stop_id,
            r.route_id,
            r.route_short_name,
            r.route_long_name,
            r.route_type,
            r.transport_type,

            CASE r.route_type
                WHEN 0 THEN 'tram'
                WHEN 1 THEN 'metro'
                WHEN 3 THEN 'bus'
                ELSE 'other'
            END AS mode

        FROM gtfs.stop_times st

        JOIN gtfs.trips t
            ON st.trip_id = t.trip_id

        JOIN gtfs.routes r
            ON t.route_id = r.route_id

        WITH DATA
    """)

    # Each stop-route pair must be unique.
    op.execute("""
        CREATE UNIQUE INDEX ix_transport_stop_routes_unique
        ON transport.stop_routes (
            stop_id,
            route_id
        )
    """)

    op.execute("""
        CREATE INDEX ix_transport_stop_routes_route_id
        ON transport.stop_routes (route_id)
    """)

    op.execute("""
        CREATE INDEX ix_transport_stop_routes_mode
        ON transport.stop_routes (mode)
    """)

    # -------------------------------------------------
    # 2. Application-ready stop records
    # -------------------------------------------------

    op.execute("""
        CREATE MATERIALIZED VIEW transport.stops AS

        WITH stop_relationships AS (

            SELECT
                stop_id,

                ARRAY_AGG(
                    DISTINCT mode
                    ORDER BY mode
                ) AS modes,

                ARRAY_AGG(
                    DISTINCT route_id
                    ORDER BY route_id
                ) AS route_ids

            FROM transport.stop_routes

            GROUP BY stop_id
        )

        SELECT
            s.stop_id,

            NULL::TEXT AS station_id,

            s.stop_name AS name,

            s.stop_lat AS lat,
            s.stop_lon AS lon,

            COALESCE(
                sr.modes,
                ARRAY[]::TEXT[]
            ) AS modes,

            COALESCE(
                sr.route_ids,
                ARRAY[]::TEXT[]
            ) AS route_ids,

            s.geom

        FROM gtfs.stops s

        LEFT JOIN stop_relationships sr
            ON s.stop_id = sr.stop_id

        WITH DATA
    """)

    # -------------------------------------------------
    # 3. Application-facing indexes
    # -------------------------------------------------

    op.execute("""
        CREATE UNIQUE INDEX ix_transport_stops_stop_id
        ON transport.stops (stop_id)
    """)

    op.execute("""
        CREATE INDEX ix_transport_stops_name
        ON transport.stops (name)
    """)

    # Efficient array containment for mode filtering.
    op.execute("""
        CREATE INDEX ix_transport_stops_modes
        ON transport.stops
        USING GIN (modes)
    """)

    op.execute("""
        CREATE INDEX ix_transport_stops_route_ids
        ON transport.stops
        USING GIN (route_ids)
    """)

    # Geographic bounding-box queries.
    op.execute("""
        CREATE INDEX ix_transport_stops_geom
        ON transport.stops
        USING GIST (geom)
    """)

    # Nearby-stop searches in metres.
    op.execute("""
        CREATE INDEX ix_transport_stops_geography
        ON transport.stops
        USING GIST ((geom::geography))
    """)


def downgrade() -> None:
    """Remove application-ready materialized views."""

    op.execute("""
        DROP MATERIALIZED VIEW transport.stops
    """)

    op.execute("""
        DROP MATERIALIZED VIEW transport.stop_routes
    """)
