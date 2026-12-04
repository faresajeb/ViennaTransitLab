
"""Live PostgreSQL integration checks for the GTFS loader.

Run against an empty, migrated development database.
All test inserts are rolled back.
"""

from datetime import date

from psycopg import errors

from pipelines.load_database import (
    connect_database,
    build_copy_statement,
    lock_target_tables,
    ensure_empty_database,
    load_registry,
)


def copy_rows(cursor, table, columns, rows):
    """Insert temporary records using PostgreSQL COPY."""

    statement = build_copy_statement(
        table,
        columns,
    )

    with cursor.copy(statement) as copy:
        for row in rows:
            copy.write_row(row)


def expect_database_error(
    connection,
    operation,
    expected_error,
):
    """Verify a constraint using a transaction savepoint."""

    try:
        with connection.transaction():
            operation()

    except expected_error:
        return

    raise AssertionError(
        f"Expected database error: "
        f"{expected_error.__name__}"
    )


def run_integration_checks():
    """Run live checks without retaining test records."""

    connection = connect_database()

    passed = 0

    print("\n=== LIVE DATABASE INTEGRATION TEST ===\n")

    try:
        with connection.cursor() as cursor:

            lock_target_tables(cursor)

            ensure_empty_database(cursor)

            print("[PASS] Database is empty")
            passed += 1

            # -----------------------------------------
            # 1. COPY, text identifiers and NULL values
            # -----------------------------------------

            copy_rows(
                cursor,
                "agency",
                (
                    "agency_id",
                    "agency_name",
                    "agency_url",
                    "agency_timezone",
                    "agency_lang",
                    "agency_fare_url",
                ),
                [
                    (
                        "0001",
                        "Test Operator",
                        "https://example.com",
                        "Europe/Vienna",
                        "de",
                        None,
                    ),
                ],
            )

            cursor.execute("""
                SELECT agency_id, agency_fare_url
                FROM gtfs.agency
                WHERE agency_id = '0001'
            """)

            result = cursor.fetchone()

            assert result == ("0001", None)

            print(
                "[PASS] COPY preserves text IDs "
                "and NULL values"
            )

            passed += 1

            # -----------------------------------------
            # 2. Service registry
            # -----------------------------------------

            rows = load_registry(
                cursor,
                "services",
                "service_id",
                ["TEST_SERVICE"],
            )

            assert rows == 1

            cursor.execute("""
                SELECT service_id
                FROM gtfs.services
            """)

            assert cursor.fetchone() == (
                "TEST_SERVICE",
            )

            print("[PASS] Service registry loading")
            passed += 1

            # -----------------------------------------
            # 3. Calendar DATE values
            # -----------------------------------------

            copy_rows(
                cursor,
                "service_dates",
                ("service_id", "service_date"),
                [
                    (
                        "TEST_SERVICE",
                        date(2026, 12, 1),
                    ),
                ],
            )

            cursor.execute("""
                SELECT service_date
                FROM gtfs.service_dates
                WHERE service_id = 'TEST_SERVICE'
            """)

            assert cursor.fetchone()[0] == date(
                2026, 12, 1
            )

            print("[PASS] PostgreSQL DATE handling")
            passed += 1

            # -----------------------------------------
            # 4. Generated PostGIS geometry
            # -----------------------------------------

            copy_rows(
                cursor,
                "stops",
                (
                    "stop_id",
                    "stop_name",
                    "stop_lat",
                    "stop_lon",
                    "zone_id",
                ),
                [
                    (
                        "TEST_STOP",
                        "Test Station",
                        48.2082,
                        16.3738,
                        None,
                    ),
                ],
            )

            cursor.execute("""
                SELECT
                    ST_AsText(geom),
                    ST_SRID(geom),
                    zone_id
                FROM gtfs.stops
                WHERE stop_id = 'TEST_STOP'
            """)

            assert cursor.fetchone() == (
                "POINT(16.3738 48.2082)",
                4326,
                None,
            )

            print("[PASS] Generated PostGIS geometry")
            passed += 1

            # -----------------------------------------
            # 5. Primary key enforcement
            # -----------------------------------------

            def insert_duplicate():

                load_registry(
                    cursor,
                    "services",
                    "service_id",
                    ["TEST_SERVICE"],
                )

            expect_database_error(
                connection,
                insert_duplicate,
                errors.UniqueViolation,
            )

            print("[PASS] Duplicate primary key rejected")
            passed += 1

            # -----------------------------------------
            # 6. Foreign key enforcement
            # -----------------------------------------

            def insert_invalid_service():

                copy_rows(
                    cursor,
                    "service_dates",
                    ("service_id", "service_date"),
                    [
                        (
                            "NON_EXISTENT_SERVICE",
                            date(2026, 12, 1),
                        ),
                    ],
                )

            expect_database_error(
                connection,
                insert_invalid_service,
                errors.ForeignKeyViolation,
            )

            print("[PASS] Invalid foreign key rejected")
            passed += 1

            # -----------------------------------------
            # 7. Geographic CHECK constraints
            # -----------------------------------------

            def insert_invalid_stop():

                copy_rows(
                    cursor,
                    "stops",
                    (
                        "stop_id",
                        "stop_name",
                        "stop_lat",
                        "stop_lon",
                        "zone_id",
                    ),
                    [
                        (
                            "INVALID_STOP",
                            "Invalid Stop",
                            100.0,
                            16.3738,
                            None,
                        ),
                    ],
                )

            expect_database_error(
                connection,
                insert_invalid_stop,
                errors.CheckViolation,
            )

            print("[PASS] Invalid latitude rejected")
            passed += 1

            # -----------------------------------------
            # 8. Duplicate-loading protection
            # -----------------------------------------

            try:
                ensure_empty_database(cursor)

            except RuntimeError as error:

                assert "Database is not empty" in str(
                    error
                )

            else:
                raise AssertionError(
                    "Populated database was not rejected"
                )

            print(
                "[PASS] Duplicate-loading "
                "protection works"
            )

            passed += 1

    finally:

        # Never retain the temporary test records,
        # even when an unexpected test failure occurs.

        try:
            connection.rollback()
        finally:
            connection.close()

        print("\nTest transaction rolled back.")

    # ---------------------------------------------
    # 9. Verify rollback using a fresh connection
    # ---------------------------------------------

    with connect_database() as connection:

        with connection.cursor() as cursor:

            ensure_empty_database(cursor)

    print(
        "[PASS] All 11 tables remain empty "
        "after rollback"
    )

    passed += 1

    print("\n=== INTEGRATION TEST SUMMARY ===\n")
    print(f"Checks passed: {passed}/10")
    print("Test records retained: 0")
    print("Database integration: SUCCESS")


if __name__ == "__main__":
    run_integration_checks()
