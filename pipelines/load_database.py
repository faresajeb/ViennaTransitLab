
"""Load processed GTFS Parquet datasets into PostgreSQL."""

from datetime import datetime
from pathlib import Path
from time import perf_counter
import logging

import psycopg
from psycopg import sql

import pyarrow.parquet as pq

from database.connection import get_database_config


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

BATCH_SIZE = 100_000

logger = logging.getLogger(__name__)


# Explicit column definitions prevent accidental insertion
# into generated spatial geometry columns.

TABLE_COLUMNS = {
    "agency": (
        "agency_id",
        "agency_name",
        "agency_url",
        "agency_timezone",
        "agency_lang",
        "agency_fare_url",
    ),

    "stops": (
        "stop_id",
        "stop_name",
        "stop_lat",
        "stop_lon",
        "zone_id",
    ),

    "routes": (
        "route_id",
        "agency_id",
        "route_short_name",
        "route_long_name",
        "route_type",
        "route_color",
        "route_text_color",
        "transport_type",
    ),

    "calendar": (
        "service_id",
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
        "start_date",
        "end_date",
    ),

    "calendar_dates": (
        "service_id",
        "date",
        "exception_type",
    ),

    "service_dates": (
        "service_id",
        "service_date",
    ),

    "shapes": (
        "shape_id",
        "shape_pt_lat",
        "shape_pt_lon",
        "shape_pt_sequence",
        "shape_dist_traveled",
    ),

    "trips": (
        "route_id",
        "service_id",
        "trip_id",
        "shape_id",
        "trip_headsign",
        "direction_id",
        "block_id",
    ),

    "stop_times": (
        "trip_id",
        "arrival_time",
        "departure_time",
        "stop_id",
        "stop_sequence",
        "pickup_type",
        "drop_off_type",
        "shape_dist_traveled",
        "arrival_seconds",
        "departure_seconds",
    ),
}


DATE_COLUMNS = {
    "calendar": {"start_date", "end_date"},
    "calendar_dates": {"date"},
    "service_dates": {"service_date"},
}


LOAD_ORDER = (
    "agency",
    "services",
    "shape_ids",
    "stops",
    "routes",
    "calendar",
    "calendar_dates",
    "service_dates",
    "shapes",
    "trips",
    "stop_times",
)


def connect_database():
    """Create a direct Psycopg database connection."""

    config = get_database_config()

    return psycopg.connect(
        host=config["host"],
        port=config["port"],
        dbname=config["database"],
        user=config["username"],
        password=config["password"],
        connect_timeout=10,
    )


def validate_input_files(processed_dir):
    """Verify all required Parquet files and columns."""

    processed_dir = Path(processed_dir)
    expected_counts = {}

    for table, columns in TABLE_COLUMNS.items():

        path = processed_dir / f"{table}.parquet"

        if not path.is_file():
            raise FileNotFoundError(
                f"Required Parquet file not found: {path}"
            )

        parquet = pq.ParquetFile(path)

        actual_columns = set(
            parquet.schema_arrow.names
        )

        expected_columns = set(columns)

        if actual_columns != expected_columns:

            missing = expected_columns - actual_columns
            extra = actual_columns - expected_columns

            raise ValueError(
                f"Schema mismatch in {table}: "
                f"missing={sorted(missing)}, "
                f"extra={sorted(extra)}"
            )

        rows = parquet.metadata.num_rows

        if rows == 0:
            raise ValueError(
                f"Parquet file is empty: {path}"
            )

        expected_counts[table] = rows

    return expected_counts


def convert_value(value, is_date=False):
    """Convert Parquet values into SQL-compatible values."""

    if value is None:
        return None

    if is_date and isinstance(value, datetime):

        if (
            value.hour
            or value.minute
            or value.second
            or value.microsecond
        ):
            raise ValueError(
                f"Cannot convert non-midnight timestamp "
                f"to DATE: {value}"
            )

        return value.date()

    return value


def collect_unique_ids(
    processed_dir,
    table_names,
    column_name,
):
    """Collect distinct non-null identifiers in batches."""

    processed_dir = Path(processed_dir)

    identifiers = set()

    for table in table_names:

        path = processed_dir / f"{table}.parquet"

        parquet = pq.ParquetFile(path)

        for batch in parquet.iter_batches(
            batch_size=BATCH_SIZE,
            columns=[column_name],
        ):

            values = batch.column(0).to_pylist()

            for value in values:

                if value is not None:

                    if not isinstance(value, str):
                        raise TypeError(
                            f"Expected text identifier in "
                            f"{table}.{column_name}"
                        )

                    if not value.strip():
                        raise ValueError(
                            f"Empty identifier in "
                            f"{table}.{column_name}"
                        )

                    identifiers.add(value)

    return sorted(identifiers)


def build_registries(processed_dir):
    """Build service and shape identifier registries."""

    service_ids = collect_unique_ids(
        processed_dir,
        (
            "calendar",
            "calendar_dates",
            "service_dates",
        ),
        "service_id",
    )

    shape_ids = collect_unique_ids(
        processed_dir,
        ("shapes",),
        "shape_id",
    )

    if not service_ids:
        raise ValueError("No service identifiers found.")

    if not shape_ids:
        raise ValueError("No shape identifiers found.")

    return {
        "services": ("service_id", service_ids),
        "shape_ids": ("shape_id", shape_ids),
    }


def build_copy_statement(table, columns):
    """Build a safely quoted PostgreSQL COPY statement."""

    return sql.SQL(
        "COPY {} ({}) FROM STDIN"
    ).format(
        sql.Identifier("gtfs", table),
        sql.SQL(", ").join(
            sql.Identifier(column)
            for column in columns
        ),
    )


def lock_target_tables(cursor):
    """Prevent concurrent modifications during loading."""

    tables = sql.SQL(", ").join(
        sql.Identifier("gtfs", table)
        for table in LOAD_ORDER
    )

    cursor.execute(
        sql.SQL(
            "LOCK TABLE {} "
            "IN SHARE ROW EXCLUSIVE MODE"
        ).format(tables)
    )


def ensure_empty_database(cursor):
    """Reject loading into already populated tables."""

    populated = []

    for table in LOAD_ORDER:

        cursor.execute(
            sql.SQL(
                "SELECT EXISTS (SELECT 1 FROM {})"
            ).format(
                sql.Identifier("gtfs", table)
            )
        )

        if cursor.fetchone()[0]:
            populated.append(table)

    if populated:

        raise RuntimeError(
            "Database is not empty. "
            "Loading cancelled to prevent duplicates. "
            f"Populated tables: {populated}"
        )


def load_registry(
    cursor,
    table,
    column,
    identifiers,
):
    """Load a derived identifier registry."""

    statement = build_copy_statement(
        table,
        (column,),
    )

    with cursor.copy(statement) as copy:

        for identifier in identifiers:
            copy.write_row((identifier,))

    return len(identifiers)


def load_parquet_table(
    cursor,
    table,
    processed_dir,
):
    """Stream a Parquet table into PostgreSQL."""

    path = (
        Path(processed_dir)
        / f"{table}.parquet"
    )

    columns = TABLE_COLUMNS[table]

    date_columns = DATE_COLUMNS.get(
        table,
        set(),
    )

    date_positions = [
        index
        for index, name in enumerate(columns)
        if name in date_columns
    ]

    parquet = pq.ParquetFile(path)

    expected_rows = parquet.metadata.num_rows

    statement = build_copy_statement(
        table,
        columns,
    )

    loaded_rows = 0

    with cursor.copy(statement) as copy:

        for batch in parquet.iter_batches(
            batch_size=BATCH_SIZE,
            columns=list(columns),
        ):

            # Explicitly preserve our SQL column order.
            arrays = [
                batch.column(
                    batch.schema.get_field_index(column)
                ).to_pylist()
                for column in columns
            ]

            for row in zip(*arrays):

                if date_positions:

                    row = list(row)

                    for position in date_positions:

                        row[position] = convert_value(
                            row[position],
                            is_date=True,
                        )

                copy.write_row(row)

            loaded_rows += batch.num_rows

            if (
                loaded_rows % 1_000_000 == 0
                or loaded_rows == expected_rows
            ):

                logger.info(
                    "%s: %s / %s rows streamed",
                    table,
                    f"{loaded_rows:,}",
                    f"{expected_rows:,}",
                )

    if loaded_rows != expected_rows:

        raise RuntimeError(
            f"Row count mismatch for {table}: "
            f"expected={expected_rows}, "
            f"loaded={loaded_rows}"
        )

    return loaded_rows


def verify_row_counts(cursor, expected_counts):
    """Verify every database table before committing."""

    actual_counts = {}

    for table in LOAD_ORDER:

        cursor.execute(
            sql.SQL(
                "SELECT COUNT(*) FROM {}"
            ).format(
                sql.Identifier("gtfs", table)
            )
        )

        actual = cursor.fetchone()[0]
        expected = expected_counts[table]

        if actual != expected:

            raise RuntimeError(
                f"Database row count mismatch in "
                f"{table}: expected={expected}, "
                f"actual={actual}"
            )

        actual_counts[table] = actual

    return actual_counts


def run_database_loading(
    processed_dir=PROCESSED_DIR,
):
    """Execute the complete atomic database load."""

    started = perf_counter()

    expected_counts = validate_input_files(
        processed_dir
    )

    source_total = sum(
        expected_counts.values()
    )

    registries = build_registries(
        processed_dir
    )

    for table, (_, identifiers) in registries.items():

        expected_counts[table] = len(
            identifiers
        )

    print("\n=== GTFS DATABASE LOADING ===\n")

    print(
        f"Source records: {source_total:,}"
    )

    print(
        f"Service identifiers: "
        f"{expected_counts['services']:,}"
    )

    print(
        f"Shape identifiers: "
        f"{expected_counts['shape_ids']:,}"
    )

    print(
        f"Expected database records: "
        f"{sum(expected_counts.values()):,}"
    )

    durations = {}

    # All loading and validation takes place in one
    # transaction. An exception rolls back the load.

    with connect_database() as connection:

        with connection.cursor() as cursor:

            lock_target_tables(cursor)

            ensure_empty_database(cursor)

            for table in LOAD_ORDER:

                table_started = perf_counter()

                logger.info(
                    "Loading table: %s",
                    table,
                )

                if table in registries:

                    column, identifiers = registries[table]

                    rows = load_registry(
                        cursor,
                        table,
                        column,
                        identifiers,
                    )

                else:

                    rows = load_parquet_table(
                        cursor,
                        table,
                        processed_dir,
                    )

                duration = (
                    perf_counter() - table_started
                )

                durations[table] = duration

                logger.info(
                    "Completed %s: %s rows in %.2fs "
                    "(pending commit)",
                    table,
                    f"{rows:,}",
                    duration,
                )

            logger.info(
                "Verifying database row counts..."
            )

            actual_counts = verify_row_counts(
                cursor,
                expected_counts,
            )

    # Reaching this point means the transaction
    # completed successfully.

    elapsed = perf_counter() - started

    print("\n=== DATABASE LOADING SUMMARY ===\n")

    print(
        f"{'Table':20} "
        f"{'Rows':>15} "
        f"{'Seconds':>12}"
    )

    print("-" * 50)

    for table in LOAD_ORDER:

        print(
            f"{table:20} "
            f"{actual_counts[table]:>15,} "
            f"{durations[table]:>12.2f}"
        )

    print("-" * 50)

    print(
        f"Total database records: "
        f"{sum(actual_counts.values()):,}"
    )

    print(
        f"Total elapsed time: {elapsed:.2f}s"
    )

    print("Transaction: COMMITTED")
    print("Database loading: SUCCESS")

    return actual_counts


if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(message)s"
        ),
    )

    run_database_loading()
