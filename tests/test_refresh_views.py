
"""Unit tests for the transport view refresh pipeline."""

from unittest.mock import MagicMock, patch

import pytest

from database.refresh_views import (
    REFRESH_ORDER,
    refresh_transport_views,
)


@pytest.fixture
def mocked_database():

    with patch(
        "database.refresh_views.connect_database"
    ) as connect:

        connection = MagicMock()
        cursor = MagicMock()

        connect.return_value.__enter__.return_value = (
            connection
        )

        connection.cursor.return_value.__enter__.return_value = (
            cursor
        )

        yield connect, connection, cursor


def executed_statements(cursor):
    """Return executed SQL statements as strings."""

    return [
        str(call.args[0])
        for call in cursor.execute.call_args_list
    ]


def test_refresh_order():

    assert REFRESH_ORDER == (
        "stop_routes",
        "stops",
    )


def test_successful_refresh(mocked_database):

    connect, connection, cursor = mocked_database

    cursor.fetchone.side_effect = [
        (4348,),
        (40361,),
        (4348,),
        (0,),
    ]

    result = refresh_transport_views()

    assert result == {
        "stop_routes": 40361,
        "stops": 4348,
    }

    connect.assert_called_once()

    connect.return_value.__exit__.assert_called_once_with(
        None, None, None
    )


def test_refreshes_views_in_dependency_order(
    mocked_database,
):

    _, _, cursor = mocked_database

    cursor.fetchone.side_effect = [
        (4348,),
        (40361,),
        (4348,),
        (0,),
    ]

    refresh_transport_views()

    refreshes = [
        statement
        for statement in executed_statements(cursor)
        if "REFRESH MATERIALIZED VIEW" in statement
    ]

    assert len(refreshes) == 2
    assert "stop_routes" in refreshes[0]
    assert "stops" in refreshes[1]


def test_empty_source_database(mocked_database):

    _, _, cursor = mocked_database

    cursor.fetchone.return_value = (0,)

    with pytest.raises(
        RuntimeError,
        match="GTFS source data is empty",
    ):
        refresh_transport_views()

    statements = executed_statements(cursor)

    assert not any(
        "REFRESH MATERIALIZED VIEW" in statement
        for statement in statements
    )


def test_empty_stop_routes(mocked_database):

    _, _, cursor = mocked_database

    cursor.fetchone.side_effect = [
        (4348,),
        (0,),
    ]

    with pytest.raises(
        RuntimeError,
        match="stop_routes is empty",
    ):
        refresh_transport_views()


def test_empty_application_stops(mocked_database):

    _, _, cursor = mocked_database

    cursor.fetchone.side_effect = [
        (4348,),
        (40361,),
        (0,),
    ]

    with pytest.raises(
        RuntimeError,
        match="stops is empty",
    ):
        refresh_transport_views()


def test_stop_count_mismatch(mocked_database):

    _, _, cursor = mocked_database

    cursor.fetchone.side_effect = [
        (4348,),
        (40361,),
        (4300,),
    ]

    with pytest.raises(
        RuntimeError,
        match="does not match source stop count",
    ):
        refresh_transport_views()


def test_invalid_arrays(mocked_database):

    _, _, cursor = mocked_database

    cursor.fetchone.side_effect = [
        (4348,),
        (40361,),
        (4348,),
        (5,),
    ]

    with pytest.raises(
        RuntimeError,
        match="5 stops with invalid arrays",
    ):
        refresh_transport_views()


def test_analyzes_both_views(mocked_database):

    _, _, cursor = mocked_database

    cursor.fetchone.side_effect = [
        (4348,),
        (40361,),
        (4348,),
        (0,),
    ]

    refresh_transport_views()

    analyze_statements = [
        statement
        for statement in executed_statements(cursor)
        if "ANALYZE" in statement
    ]

    assert len(analyze_statements) == 2
    assert "stop_routes" in analyze_statements[0]
    assert "stops" in analyze_statements[1]


def test_database_error_propagates(mocked_database):

    connect, _, cursor = mocked_database

    cursor.execute.side_effect = RuntimeError(
        "Simulated database error"
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated database error",
    ):
        refresh_transport_views()

    exit_arguments = (
        connect.return_value.__exit__.call_args.args
    )

    assert exit_arguments[0] is RuntimeError
