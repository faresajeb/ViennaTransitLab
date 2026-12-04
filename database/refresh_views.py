
"""Refresh application-ready transport materialized views."""

import logging
from time import perf_counter

from psycopg import sql

from pipelines.load_database import connect_database


logger = logging.getLogger(__name__)


REFRESH_ORDER = (
    "stop_routes",
    "stops",
)


def refresh_transport_views():
    """Refresh and validate transport views atomically."""

    started = perf_counter()
    counts = {}

    with connect_database() as connection:

        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT COUNT(*)
                FROM gtfs.stops
            """)

            source_stops = cursor.fetchone()[0]

            if source_stops == 0:
                raise RuntimeError(
                    "GTFS source data is empty. "
                    "Load the dataset before refreshing views."
                )

            for view in REFRESH_ORDER:

                view_started = perf_counter()

                logger.info(
                    "Refreshing transport.%s",
                    view,
                )

                cursor.execute(
                    sql.SQL(
                        "REFRESH MATERIALIZED VIEW {}"
                    ).format(
                        sql.Identifier("transport", view)
                    )
                )

                cursor.execute(
                    sql.SQL(
                        "SELECT COUNT(*) FROM {}"
                    ).format(
                        sql.Identifier("transport", view)
                    )
                )

                count = cursor.fetchone()[0]

                counts[view] = count

                if count == 0:
                    raise RuntimeError(
                        f"Refreshed view {view} is empty."
                    )

                logger.info(
                    "Refreshed %s: %s records in %.2fs",
                    view,
                    f"{count:,}",
                    perf_counter() - view_started,
                )

            if counts["stops"] != source_stops:

                raise RuntimeError(
                    "Application stop count does not "
                    "match source stop count."
                )

            cursor.execute("""
                SELECT COUNT(*)
                FROM transport.stops
                WHERE modes IS NULL
                   OR route_ids IS NULL
            """)

            invalid_arrays = cursor.fetchone()[0]

            if invalid_arrays:
                raise RuntimeError(
                    f"Found {invalid_arrays} stops "
                    "with invalid arrays."
                )

            for view in REFRESH_ORDER:

                cursor.execute(
                    sql.SQL("ANALYZE {}").format(
                        sql.Identifier("transport", view)
                    )
                )

    print("\n=== TRANSPORT VIEW REFRESH SUMMARY ===\n")

    for view, count in counts.items():
        print(f"transport.{view}: {count:,} records")

    print(
        f"Elapsed time: "
        f"{perf_counter() - started:.2f}s"
    )

    print("Transaction: COMMITTED")
    print("View refresh: SUCCESS")

    return counts


if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    refresh_transport_views()
