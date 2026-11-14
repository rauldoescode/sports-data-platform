import os
import pytest
import psycopg

from dotenv import load_dotenv

load_dotenv()


@pytest.fixture
def test_conn():
    test_db_name = os.environ["TEST_POSTGRES_DB"]
    dev_db_name = os.environ["POSTGRES_DB"]

    # Prevent obvious misconfigurations
    if test_db_name == dev_db_name:
        raise RuntimeError(
            "Test database cannot be the development database"
        )

    if not test_db_name.endswith("_test"):
        raise RuntimeError(
            "Test database name must end with '_test'"
        )

    conn = psycopg.connect(
        os.environ["TEST_DATABASE_URL"],
        autocommit=False
    )

    # Check the database we actually connected to
    if conn.info.dbname != test_db_name:
        conn.close()
        raise RuntimeError(
            "TEST_DATABASE_URL points to the wrong database"
        )

    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()