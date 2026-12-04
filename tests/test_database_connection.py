
import pytest

from database.connection import (
    get_database_config,
    get_database_url,
    get_engine,
)


@pytest.fixture
def database_env(monkeypatch):
    """Provide isolated database settings for testing."""

    settings = {
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PORT": "5432",
        "POSTGRES_DB": "test_database",
        "POSTGRES_USER": "test_user",
        "POSTGRES_PASSWORD": "test_password",
    }

    for key, value in settings.items():
        monkeypatch.setenv(key, value)

    return settings


def test_database_config(database_env):
    """Verify that database settings are loaded correctly."""

    config = get_database_config()

    assert config["host"] == "127.0.0.1"
    assert config["port"] == 5432
    assert config["database"] == "test_database"
    assert config["username"] == "test_user"
    assert config["password"] == "test_password"


def test_default_host(database_env, monkeypatch):
    """Verify the default database host."""

    monkeypatch.delenv("POSTGRES_HOST")

    config = get_database_config()

    assert config["host"] == "127.0.0.1"


def test_default_port(database_env, monkeypatch):
    """Verify the default PostgreSQL port."""

    monkeypatch.delenv("POSTGRES_PORT")

    config = get_database_config()

    assert config["port"] == 5432


@pytest.mark.parametrize(
    "variable",
    [
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    ],
)
def test_missing_required_config(
    database_env, monkeypatch, variable
):
    """Reject missing required database settings."""

    monkeypatch.delenv(variable)

    with pytest.raises(
        ValueError,
        match="Missing database configuration",
    ):
        get_database_config()


def test_placeholder_password(database_env, monkeypatch):
    """Reject the example password."""

    monkeypatch.setenv(
        "POSTGRES_PASSWORD",
        "replace_with_local_password",
    )

    with pytest.raises(
        ValueError,
        match="Replace the placeholder database password",
    ):
        get_database_config()


def test_invalid_port(database_env, monkeypatch):
    """Reject non-numeric database ports."""

    monkeypatch.setenv("POSTGRES_PORT", "invalid")

    with pytest.raises(ValueError):
        get_database_config()


def test_database_url(database_env):
    """Verify the SQLAlchemy connection URL."""

    url = get_database_url()

    assert url.drivername == "postgresql+psycopg"
    assert url.host == "127.0.0.1"
    assert url.port == 5432
    assert url.database == "test_database"
    assert url.username == "test_user"


def test_special_character_password(
    database_env, monkeypatch
):
    """Support passwords containing special characters."""

    password = "test@password:#123!"

    monkeypatch.setenv("POSTGRES_PASSWORD", password)

    url = get_database_url()

    assert url.password == password


def test_password_hidden_in_url(database_env):
    """Ensure passwords are hidden in standard URL output."""

    url = get_database_url()

    assert "test_password" not in str(url)


def test_engine_creation(database_env):
    """Verify SQLAlchemy engine initialization."""

    engine = get_engine()

    try:
        assert engine.dialect.name == "postgresql"
        assert engine.dialect.driver == "psycopg"
        assert engine.pool.size() == 5
    finally:
        engine.dispose()
