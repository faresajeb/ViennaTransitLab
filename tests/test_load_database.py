
"""Unit tests for the GTFS database loading pipeline."""

from datetime import date, datetime
from unittest.mock import MagicMock

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pipelines import load_database as loader


# -------------------------------------------------
# Value conversion tests
# -------------------------------------------------


def test_convert_null():
    assert loader.convert_value(None) is None


def test_convert_string():
    assert loader.convert_value("03") == "03"


def test_convert_integer():
    assert loader.convert_value(88800) == 88800


def test_convert_float():
    assert loader.convert_value(48.2082) == 48.2082


def test_convert_boolean():
    assert loader.convert_value(True) is True


def test_convert_midnight_timestamp():
    value = datetime(2026, 12, 1)

    result = loader.convert_value(
        value,
        is_date=True,
    )

    assert result == date(2026, 12, 1)
    assert type(result) is date


def test_reject_non_midnight_timestamp():
    value = datetime(2026, 12, 1, 12, 30)

    with pytest.raises(
        ValueError,
        match="non-midnight",
    ):
        loader.convert_value(
            value,
            is_date=True,
        )


# -------------------------------------------------
# Input file validation tests
# -------------------------------------------------


@pytest.fixture
def sample_parquet_files(tmp_path, monkeypatch):
    """Create small isolated Parquet datasets."""

    columns = {
        "agency": (
            "agency_id",
            "agency_name",
        ),
        "stops": (
            "stop_id",
            "stop_name",
        ),
    }

    monkeypatch.setattr(
        loader,
        "TABLE_COLUMNS",
        columns,
    )

    agency = pa.table({
        "agency_id": ["03", "04"],
        "agency_name": ["Operator A", "Operator B"],
    })

    stops = pa.table({
        "stop_id": ["001", "002", "003"],
        "stop_name": ["Stop A", "Stop B", "Stop C"],
    })

    pq.write_table(
        agency,
        tmp_path / "agency.parquet",
    )

    pq.write_table(
        stops,
        tmp_path / "stops.parquet",
    )

    return tmp_path


def test_validate_input_files(sample_parquet_files):
    result = loader.validate_input_files(
        sample_parquet_files
    )

    assert result == {
        "agency": 2,
        "stops": 3,
    }


def test_missing_input_file(sample_parquet_files):
    path = sample_parquet_files / "stops.parquet"
    path.unlink()

    with pytest.raises(FileNotFoundError):
        loader.validate_input_files(
            sample_parquet_files
        )


def test_schema_mismatch(sample_parquet_files):
    table = pa.table({
        "incorrect_column": ["001"],
    })

    pq.write_table(
        table,
        sample_parquet_files / "stops.parquet",
    )

    with pytest.raises(
        ValueError,
        match="Schema mismatch",
    ):
        loader.validate_input_files(
            sample_parquet_files
        )


def test_empty_input_file(sample_parquet_files):
    table = pa.table({
        "stop_id": pa.array([], type=pa.string()),
        "stop_name": pa.array([], type=pa.string()),
    })

    pq.write_table(
        table,
        sample_parquet_files / "stops.parquet",
    )

    with pytest.raises(
        ValueError,
        match="empty",
    ):
        loader.validate_input_files(
            sample_parquet_files
        )


# -------------------------------------------------
# Identifier registry tests
# -------------------------------------------------


def test_collect_unique_identifiers(tmp_path):
    table = pa.table({
        "service_id": [
            "T2",
            "T1",
            "T2",
            None,
            "T3",
        ],
    })

    pq.write_table(
        table,
        tmp_path / "calendar.parquet",
    )

    result = loader.collect_unique_ids(
        tmp_path,
        ("calendar",),
        "service_id",
    )

    assert result == ["T1", "T2", "T3"]


def test_collect_identifiers_across_files(tmp_path):
    pq.write_table(
        pa.table({
            "service_id": ["T1", "T2"],
        }),
        tmp_path / "calendar.parquet",
    )

    pq.write_table(
        pa.table({
            "service_id": ["T2", "T3"],
        }),
        tmp_path / "calendar_dates.parquet",
    )

    result = loader.collect_unique_ids(
        tmp_path,
        ("calendar", "calendar_dates"),
        "service_id",
    )

    assert result == ["T1", "T2", "T3"]


def test_reject_empty_identifier(tmp_path):
    pq.write_table(
        pa.table({
            "service_id": ["T1", "   "],
        }),
        tmp_path / "calendar.parquet",
    )

    with pytest.raises(
        ValueError,
        match="Empty identifier",
    ):
        loader.collect_unique_ids(
            tmp_path,
            ("calendar",),
            "service_id",
        )


def test_reject_numeric_identifier(tmp_path):
    pq.write_table(
        pa.table({
            "service_id": [1, 2, 3],
        }),
        tmp_path / "calendar.parquet",
    )

    with pytest.raises(
        TypeError,
        match="Expected text identifier",
    ):
        loader.collect_unique_ids(
            tmp_path,
            ("calendar",),
            "service_id",
        )


def test_build_registries(tmp_path):
    datasets = {
        "calendar": {
            "service_id": ["T1", "T2"],
        },
        "calendar_dates": {
            "service_id": ["T2", "T3"],
        },
        "service_dates": {
            "service_id": ["T1"],
        },
        "shapes": {
            "shape_id": ["S1", "S2", "S1"],
        },
    }

    for name, data in datasets.items():

        pq.write_table(
            pa.table(data),
            tmp_path / f"{name}.parquet",
        )

    result = loader.build_registries(tmp_path)

    assert result["services"] == (
        "service_id",
        ["T1", "T2", "T3"],
    )

    assert result["shape_ids"] == (
        "shape_id",
        ["S1", "S2"],
    )


# -------------------------------------------------
# SQL construction tests
# -------------------------------------------------


def test_build_copy_statement():
    statement = loader.build_copy_statement(
        "stops",
        ("stop_id", "stop_name"),
    )

    result = statement.as_string()

    assert result == (
        'COPY "gtfs"."stops" '
        '("stop_id", "stop_name") FROM STDIN'
    )


def test_generated_geometry_excluded():
    assert "geom" not in loader.TABLE_COLUMNS["stops"]
    assert "geom" not in loader.TABLE_COLUMNS["shapes"]


def test_load_dependency_order():
    order = loader.LOAD_ORDER

    assert order.index("agency") < order.index("routes")

    assert order.index("services") < order.index("trips")

    assert order.index("shape_ids") < order.index("shapes")

    assert order.index("shape_ids") < order.index("trips")

    assert order.index("routes") < order.index("trips")

    assert order.index("trips") < order.index("stop_times")

    assert order.index("stops") < order.index("stop_times")

    for table in (
        "calendar",
        "calendar_dates",
        "service_dates",
    ):
        assert order.index("services") < order.index(table)


# -------------------------------------------------
# Duplicate loading protection
# -------------------------------------------------


def test_empty_database():
    cursor = MagicMock()

    cursor.fetchone.return_value = (False,)

    loader.ensure_empty_database(cursor)

    assert cursor.execute.call_count == len(
        loader.LOAD_ORDER
    )


def test_reject_populated_database():
    cursor = MagicMock()

    results = [
        (True,),
        *[(False,)] * (len(loader.LOAD_ORDER) - 1),
    ]

    cursor.fetchone.side_effect = results

    with pytest.raises(
        RuntimeError,
        match="Database is not empty",
    ):
        loader.ensure_empty_database(cursor)


# -------------------------------------------------
# COPY loading tests
# -------------------------------------------------


def test_load_registry():
    cursor = MagicMock()

    copy = cursor.copy.return_value.__enter__.return_value

    rows = loader.load_registry(
        cursor,
        "services",
        "service_id",
        ["T1", "T2"],
    )

    assert rows == 2

    assert copy.write_row.call_count == 2

    copy.write_row.assert_any_call(("T1",))
    copy.write_row.assert_any_call(("T2",))


def test_load_parquet_table(sample_parquet_files):
    cursor = MagicMock()

    copy = cursor.copy.return_value.__enter__.return_value

    rows = loader.load_parquet_table(
        cursor,
        "agency",
        sample_parquet_files,
    )

    assert rows == 2

    copy.write_row.assert_any_call(
        ("03", "Operator A")
    )

    copy.write_row.assert_any_call(
        ("04", "Operator B")
    )


def test_load_parquet_with_null(tmp_path, monkeypatch):
    monkeypatch.setattr(
        loader,
        "TABLE_COLUMNS",
        {
            "stops": ("stop_id", "zone_id"),
        },
    )

    pq.write_table(
        pa.table({
            "stop_id": ["001", "002"],
            "zone_id": [None, "Z1"],
        }),
        tmp_path / "stops.parquet",
    )

    cursor = MagicMock()

    copy = cursor.copy.return_value.__enter__.return_value

    rows = loader.load_parquet_table(
        cursor,
        "stops",
        tmp_path,
    )

    assert rows == 2

    copy.write_row.assert_any_call(
        ("001", None)
    )


def test_load_parquet_with_dates(tmp_path, monkeypatch):
    monkeypatch.setattr(
        loader,
        "TABLE_COLUMNS",
        {
            "service_dates": (
                "service_id",
                "service_date",
            ),
        },
    )

    pq.write_table(
        pa.table({
            "service_id": ["T1"],
            "service_date": [
                datetime(2026, 12, 1)
            ],
        }),
        tmp_path / "service_dates.parquet",
    )

    cursor = MagicMock()

    copy = cursor.copy.return_value.__enter__.return_value

    rows = loader.load_parquet_table(
        cursor,
        "service_dates",
        tmp_path,
    )

    assert rows == 1

    copy.write_row.assert_called_once_with(
        ["T1", date(2026, 12, 1)]
    )


# -------------------------------------------------
# Row count validation tests
# -------------------------------------------------


def test_verify_row_counts(monkeypatch):
    monkeypatch.setattr(
        loader,
        "LOAD_ORDER",
        ("agency", "stops"),
    )

    cursor = MagicMock()

    cursor.fetchone.side_effect = [
        (2,),
        (3,),
    ]

    expected = {
        "agency": 2,
        "stops": 3,
    }

    result = loader.verify_row_counts(
        cursor,
        expected,
    )

    assert result == expected


def test_reject_row_count_mismatch(monkeypatch):
    monkeypatch.setattr(
        loader,
        "LOAD_ORDER",
        ("agency",),
    )

    cursor = MagicMock()

    cursor.fetchone.return_value = (1,)

    with pytest.raises(
        RuntimeError,
        match="Database row count mismatch",
    ):
        loader.verify_row_counts(
            cursor,
            {"agency": 2},
        )


# -------------------------------------------------
# Loading orchestration tests
# -------------------------------------------------


@pytest.fixture
def mocked_loading(monkeypatch):
    """Isolate loading orchestration from PostgreSQL."""

    monkeypatch.setattr(
        loader,
        "LOAD_ORDER",
        ("agency", "services", "shape_ids"),
    )

    connection = MagicMock()

    monkeypatch.setattr(
        loader,
        "connect_database",
        lambda: connection,
    )

    monkeypatch.setattr(
        loader,
        "validate_input_files",
        lambda path: {"agency": 2},
    )

    monkeypatch.setattr(
        loader,
        "build_registries",
        lambda path: {
            "services": ("service_id", ["T1"]),
            "shape_ids": ("shape_id", ["S1"]),
        },
    )

    monkeypatch.setattr(
        loader,
        "lock_target_tables",
        MagicMock(),
    )

    monkeypatch.setattr(
        loader,
        "ensure_empty_database",
        MagicMock(),
    )

    monkeypatch.setattr(
        loader,
        "load_parquet_table",
        MagicMock(return_value=2),
    )

    monkeypatch.setattr(
        loader,
        "load_registry",
        MagicMock(return_value=1),
    )

    monkeypatch.setattr(
        loader,
        "verify_row_counts",
        MagicMock(
            return_value={
                "agency": 2,
                "services": 1,
                "shape_ids": 1,
            }
        ),
    )

    return connection


def test_successful_loading_orchestration(
    mocked_loading,
    tmp_path,
    capsys,
):
    result = loader.run_database_loading(tmp_path)

    assert result == {
        "agency": 2,
        "services": 1,
        "shape_ids": 1,
    }

    loader.lock_target_tables.assert_called_once()

    loader.ensure_empty_database.assert_called_once()

    assert loader.load_registry.call_count == 2

    loader.verify_row_counts.assert_called_once()

    mocked_loading.__exit__.assert_called_once_with(
        None,
        None,
        None,
    )

    output = capsys.readouterr().out

    assert "Transaction: COMMITTED" in output


def test_loading_failure_propagates(
    mocked_loading,
    tmp_path,
    capsys,
):
    loader.load_parquet_table.side_effect = RuntimeError(
        "Simulated loading failure"
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated loading failure",
    ):
        loader.run_database_loading(tmp_path)

    loader.verify_row_counts.assert_not_called()

    exit_args = mocked_loading.__exit__.call_args.args

    assert exit_args[0] is RuntimeError

    output = capsys.readouterr().out

    assert "Transaction: COMMITTED" not in output
