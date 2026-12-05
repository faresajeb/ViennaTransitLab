
# Database Performance

## Overview

Database performance was evaluated before and
after introducing relational and spatial indexes.

Application-ready materialized views were then
implemented to reduce the cost of recurring
backend queries.

## Development environment

- PostgreSQL 17.5
- PostGIS 3.5.2
- Docker Desktop on Windows
- Python 3.12.10
- Psycopg 3
- Alembic

The development dataset contains 10,734,558
records across eleven source tables.

## Initial bulk loading

The database was populated using PostgreSQL COPY.

| Metric | Result |
|---|---:|
| Loaded records | 10734558 |
| Source tables | 11 |
| Total loading duration | 3989.38 seconds |
| Stop-time loading duration | 3784.12 seconds |
| Initial database size | 2235 MB |

The initial import completed successfully
within one transaction.

Stop-time loading accounted for approximately
94.9% of the total measured loading duration.

PostgreSQL logs showed lengthy checkpoint
operations during the import.

Disk activity and checkpoint overhead may
have contributed to the loading duration,
but their exact impact was not isolated.

## Benchmark methodology

Representative SQL queries were executed using:

```sql
EXPLAIN (ANALYZE, BUFFERS)
```

Three operations were selected:

1. Retrieve routes serving Burgring.
2. Retrieve stops within 500 metres of a point.
3. Count scheduled trips on December 1, 2026.

The same SQL queries were executed before and
after introducing secondary indexes.

PostgreSQL statistics were updated using ANALYZE.

Reported values are database execution times.

They exclude query planning, client processing,
network communication and API serialization.

## Index optimization results

| Query | Before (ms) | After (ms) | Speedup |
|---|---:|---:|---:|
| Stop-route lookup | 30680.343 | 380.509 | 80.63x |
| Nearby stops | 1852.164 | 143.417 | 12.91x |
| Daily trips | 224.256 | 15.683 | 14.30x |

### Stop-route lookup

Before optimization, PostgreSQL performed
a parallel sequential scan over stop_times.

After creating the stop_id and trip_id index,
the query used a parallel index-only scan.

The plan reported zero heap fetches for the
stop_times index scan.

The query continued to return 88 route records.

### Nearby-stop lookup

Before optimization, PostgreSQL scanned
all source stop records.

After introducing a geography expression
GiST index, the query used a bitmap index scan.

Both executions returned 35 matching stops.

### Daily trip count

The initial plan used sequential scans
and a hash join.

The optimized plan used index-only scans
with a nested-loop join.

The query returned 35,501 scheduled trips.

## Materialized-view optimization

The initial multimodal-stop analysis required
joins involving nearly nine million stop-time
records and took 86.33 seconds.

To avoid repeating these computations during
normal backend requests, two materialized
views were implemented:

- transport.stop_routes
- transport.stops

The views contain:

| Metric | Records |
|---|---:|
| Stop-route relationships | 40361 |
| Application-ready stops | 4348 |
| Multimodal stops | 384 |

The materialized views provide precomputed
route associations and transport mode arrays.

## Application-facing query performance

| Operation | Execution time | Returned records |
|---|---:|---:|
| Individual stop lookup | 0.193 ms | 1 |
| Metro filtering | 10.252 ms | 220 |
| Karlsplatz name search | 3.031 ms | 27 |

Individual stop retrieval used a unique
B-tree index.

Mode filtering used a GIN bitmap index scan.

The case-insensitive name search used
a sequential scan.

A trigram index was not introduced because
the observed name-search execution time was
already sufficiently low for the current
dataset size.

## Database storage

| Stage | Database size |
|---|---:|
| Initial populated database | 2235 MB |
| After source indexes | 2802 MB |
| After application-ready views | 2812 MB |

The eight source indexes increased storage
by approximately 567 MB.

The largest index was ix_stop_times_stop_trip,
with a reported size of 507 MB.

The application-ready views and their indexes
required the following storage:

| Materialized view | Total size |
|---|---:|
| transport.stop_routes | 7736 kB |
| transport.stops | 2456 kB |
| Combined | 10192 kB |

The application-ready layer therefore requires
approximately 9.95 MiB of additional storage.

## Materialized-view refresh performance

The complete live refresh was executed
successfully on December 4, 2026.

| Operation | Duration |
|---|---:|
| Refresh transport.stop_routes | 462.76 seconds |
| Refresh transport.stops | 14.31 seconds |
| Total refresh duration | 480.58 seconds |

Both views were refreshed within one
database transaction.

The final record counts remained unchanged.

All 176 automated tests passed after the
refresh completed.

The refresh is an offline maintenance
operation and is not executed during
normal API requests.

## Testing and validation

The completed database integration passed:

- 161 standard automated tests.
- 15 live application-view integration tests.
- 10 additional manual database loading checks.
- Full database row-count recovery verification.
- Spatial geometry validation.
- Service calendar validation.
- Live materialized-view refresh verification.

## Benchmark limitations

The reported timings are individual observed
measurements rather than averages from a
controlled repeated benchmark.

Performance differences can also be influenced by:

- PostgreSQL and operating-system caching.
- Updated planner statistics.
- Docker resource allocation.
- Disk activity.
- Background processes.

The reported speedup factors should therefore
be interpreted as observed improvements under
the development conditions.

Application-facing queries are not identical
to all original source-table benchmark queries,
so their timings should not be presented as
direct like-for-like speedup measurements.

## Future optimization opportunities

- Profile PostgreSQL COPY loading performance.
- Investigate checkpoint and WAL overhead.
- Evaluate stop-route refresh query strategies.
- Conduct repeated warm-cache and cold-cache tests.
- Measure API response and serialization latency.
- Evaluate indexes against future workloads.
- Consider concurrent refresh strategies
  before production deployment.
- Implement incremental dataset update workflows.
