def test_rollback(test_conn):
    test_conn.execute("""
                      INSERT INTO teams (
                          team_id, name, abbreviation, city, year_founded, arena
                      )
                      VALUES (
                                 999999, 'Test Team', 'TST',
                                 'Test City', 2000, 'Test Arena'
                             )
                      """)

    result = test_conn.execute(
        "SELECT team_id FROM teams WHERE team_id = 999999"
    ).fetchone()

    assert result is not None