
from pathlib import Path
import logging
import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def get_database_config():
    """Load database configuration from environment variables."""

    config = {
        "host": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "database": os.getenv("POSTGRES_DB"),
        "username": os.getenv("POSTGRES_USER"),
        "password": os.getenv("POSTGRES_PASSWORD"),
    }

    required = ["database", "username", "password"]

    missing = [
        key for key in required
        if not config[key]
    ]

    if missing:
        raise ValueError(
            f"Missing database configuration: {missing}"
        )

    if config["password"] == "replace_with_local_password":
        raise ValueError(
            "Replace the placeholder database password."
        )

    return config


def get_database_url():
    """Construct a SQLAlchemy database connection URL."""

    config = get_database_config()

    return URL.create(
        drivername="postgresql+psycopg",
        username=config["username"],
        password=config["password"],
        host=config["host"],
        port=config["port"],
        database=config["database"],
    )


def get_engine() -> Engine:
    """Create a reusable SQLAlchemy database engine."""

    return create_engine(
        get_database_url(),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        connect_args={
            "connect_timeout": 10
        },
    )


def test_connection():
    """Verify PostgreSQL and PostGIS connectivity."""

    engine = get_engine()

    try:
        with engine.connect() as connection:

            database_info = connection.execute(
                text("""
                    SELECT
                        current_database() AS database,
                        current_user AS username,
                        current_setting(
                            'server_version'
                        ) AS postgresql_version,
                        PostGIS_Lib_Version()
                            AS postgis_version
                """)
            ).mappings().one()

            spatial_result = connection.execute(
                text("""
                    SELECT ST_AsText(
                        ST_SetSRID(
                            ST_MakePoint(
                                16.3738,
                                48.2082
                            ),
                            4326
                        )
                    )
                """)
            ).scalar_one()

            print("\n=== DATABASE CONNECTION TEST ===\n")

            print("Connection: SUCCESS")
            print(
                f"Database: "
                f"{database_info['database']}"
            )
            print(
                f"Username: "
                f"{database_info['username']}"
            )
            print(
                f"PostgreSQL version: "
                f"{database_info['postgresql_version']}"
            )
            print(
                f"PostGIS version: "
                f"{database_info['postgis_version']}"
            )
            print(f"Spatial query: {spatial_result}")

            logger.info(
                "Database connection test completed."
            )

    finally:
        engine.dispose()


if __name__ == "__main__":
    test_connection()
