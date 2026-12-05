
"""Live integration tests for application-ready transport views."""

import os

import pytest

from pipelines.load_database import connect_database


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_INTEGRATION") != "1",
    reason="Requires a populated PostgreSQL database.",
)


@pytest.fixture(scope="module")
def cursor():

    with connect_database() as connection:

        with connection.cursor() as db_cursor:

            db_cursor.execute(
                "SET TRANSACTION READ ONLY"
            )

            db_cursor.execute(
                "SET LOCAL statement_timeout = '120s'"
            )

            yield db_cursor


def test_materialized_views_exist(cursor):

    cursor.execute("""
        SELECT matviewname, ispopulated, hasindexes
        FROM pg_matviews
        WHERE schemaname = 'transport'
          AND matviewname IN ('stops', 'stop_routes')
    """)

    result = {
        name: (populated, indexed)
        for name, populated, indexed in cursor.fetchall()
    }

    assert result == {
        "stop_routes": (True, True),
        "stops": (True, True),
    }


def test_all_source_stops_preserved(cursor):

    cursor.execute("""
        SELECT
            (SELECT COUNT(*) FROM gtfs.stops),
            (SELECT COUNT(*) FROM transport.stops)
    """)

    source_count, application_count = cursor.fetchone()

    assert source_count > 0
    assert application_count == source_count


def test_unique_stop_identifiers(cursor):

    cursor.execute("""
        SELECT COUNT(*), COUNT(DISTINCT stop_id)
        FROM transport.stops
    """)

    total, unique = cursor.fetchone()

    assert total == unique


def test_unique_stop_route_relationships(cursor):

    cursor.execute("""
        SELECT
            COUNT(*),
            COUNT(DISTINCT (stop_id, route_id))
        FROM transport.stop_routes
    """)

    total, unique = cursor.fetchone()

    assert total > 0
    assert total == unique


def test_stop_attributes_preserved(cursor):

    cursor.execute("""
        SELECT COUNT(*)
        FROM gtfs.stops s
        LEFT JOIN transport.stops ts
            ON s.stop_id = ts.stop_id
        WHERE ts.stop_id IS NULL
           OR ts.name IS DISTINCT FROM s.stop_name
           OR ts.lat IS DISTINCT FROM s.stop_lat
           OR ts.lon IS DISTINCT FROM s.stop_lon
    """)

    assert cursor.fetchone()[0] == 0


def test_no_null_arrays(cursor):

    cursor.execute("""
        SELECT COUNT(*)
        FROM transport.stops
        WHERE modes IS NULL
           OR route_ids IS NULL
    """)

    assert cursor.fetchone()[0] == 0


def test_transport_mode_vocabulary(cursor):

    cursor.execute("""
        SELECT DISTINCT mode
        FROM transport.stop_routes
    """)

    modes = {
        row[0]
        for row in cursor.fetchall()
    }

    assert modes == {"bus", "metro", "tram"}


def test_transport_mode_mapping(cursor):

    cursor.execute("""
        SELECT COUNT(*)
        FROM transport.stop_routes
        WHERE mode IS DISTINCT FROM
            CASE route_type
                WHEN 0 THEN 'tram'
                WHEN 1 THEN 'metro'
                WHEN 3 THEN 'bus'
                ELSE 'other'
            END
    """)

    assert cursor.fetchone()[0] == 0


def test_stop_mode_arrays_match_relationships(cursor):

    cursor.execute("""
        WITH expected AS (
            SELECT
                stop_id,
                ARRAY_AGG(
                    DISTINCT mode ORDER BY mode
                ) AS modes
            FROM transport.stop_routes
            GROUP BY stop_id
        )
        SELECT COUNT(*)
        FROM transport.stops s
        LEFT JOIN expected e
            ON s.stop_id = e.stop_id
        WHERE s.modes IS DISTINCT FROM
            COALESCE(e.modes, ARRAY[]::TEXT[])
    """)

    assert cursor.fetchone()[0] == 0


def test_stop_route_arrays_match_relationships(cursor):

    cursor.execute("""
        WITH expected AS (
            SELECT
                stop_id,
                ARRAY_AGG(
                    DISTINCT route_id ORDER BY route_id
                ) AS route_ids
            FROM transport.stop_routes
            GROUP BY stop_id
        )
        SELECT COUNT(*)
        FROM transport.stops s
        LEFT JOIN expected e
            ON s.stop_id = e.stop_id
        WHERE s.route_ids IS DISTINCT FROM
            COALESCE(e.route_ids, ARRAY[]::TEXT[])
    """)

    assert cursor.fetchone()[0] == 0


def test_valid_application_geometries(cursor):

    cursor.execute("""
        SELECT COUNT(*)
        FROM transport.stops
        WHERE geom IS NULL
           OR ST_SRID(geom) <> 4326
           OR ST_X(geom) IS DISTINCT FROM lon
           OR ST_Y(geom) IS DISTINCT FROM lat
    """)

    assert cursor.fetchone()[0] == 0


def test_initial_station_ids_are_nullable(cursor):

    cursor.execute("""
        SELECT COUNT(*)
        FROM transport.stops
        WHERE station_id IS NOT NULL
    """)

    assert cursor.fetchone()[0] == 0


def test_multimodal_stops_available(cursor):

    cursor.execute("""
        SELECT COUNT(*)
        FROM transport.stops
        WHERE CARDINALITY(modes) > 1
    """)

    assert cursor.fetchone()[0] > 0


def test_mode_filter(cursor):

    cursor.execute("""
        SELECT stop_id, modes
        FROM transport.stops
        WHERE modes @> ARRAY['metro']::TEXT[]
    """)

    rows = cursor.fetchall()

    assert len(rows) > 0

    assert all(
        "metro" in modes
        for _, modes in rows
    )


def test_case_insensitive_name_search(cursor):

    cursor.execute("""
        SELECT name
        FROM transport.stops
        WHERE name ILIKE '%karlsplatz%'
    """)

    rows = cursor.fetchall()

    assert len(rows) > 0

    assert all(
        "karlsplatz" in name.lower()
        for (name,) in rows
    )
