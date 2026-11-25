from src.ingest.teams import load_teams


def test_load_teams_is_idempotent(test_conn):
    teams = [
        {
            "team_id": 123,
            "name": "Test Team",
            "abbreviation": "TST",
            "city": "Test City",
            "year_founded": 2000,
            "arena": "Test Arena"
        }
    ]

    # First load
    load_teams(teams, conn=test_conn)

    # Second load
    load_teams(teams, conn=test_conn)

    result = test_conn.execute(
        """
        SELECT team_id, name, arena
        FROM teams
        WHERE team_id = 123
        """
    ).fetchall()

    assert result == [
        (123, "Test Team", "Test Arena")
    ]

    # Verify if upsert works
    updated_teams = [
        {
            "team_id": 123,
            "name": "Test Team",
            "abbreviation": "TST",
            "city": "Test City",
            "year_founded": 2000,
            "arena": "New Arena"
        }
    ]

    load_teams(updated_teams, conn=test_conn)

    result = test_conn.execute(
        """
        SELECT arena
        FROM teams
        WHERE team_id = 123
        """
    ).fetchone()

    assert result[0] == "New Arena"
