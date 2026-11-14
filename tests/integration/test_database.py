def test_database_connection(test_conn):
    result = test_conn.execute(
        "SELECT 1"
    ).fetchone()

    assert result == (1,)