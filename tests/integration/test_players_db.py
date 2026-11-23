import datetime

from src.ingest.players import load_players

def test_load_players_is_idempotent(test_conn):
    players = [
        {
            'player_id': 123,
            'first_name': 'John',
            'last_name': 'Doe',
            'birthdate': '1990-01-01',
            'country': 'Test Country',
            'school': 'Test School',
            'height': '7-0',
            'weight': 300,
            'position': 'Center',
            'draft_year': 2023,
            'draft_round': 1,
            'draft_pick': 1
        }
    ]

    # First load
    load_players(players, conn=test_conn)

    # Second load
    load_players(players, conn=test_conn)

    result = test_conn.execute(
        """
        SELECT * FROM players
            WHERE player_id = 123
        """
    ).fetchall()

    assert result == [
        (123, 'John', 'Doe', datetime.date(1990, 1, 1), 'Test Country', 'Test School', '7-0', 300, 'Center', 2023, 1, 1)
    ]

    # Verify if upsert works
    updated_players = [
        {
            'player_id': 123,
            'first_name': 'John',
            'last_name': 'Doe',
            'birthdate': '1990-01-01',
            'country': 'Test Country',
            'school': 'Test School',
            'height': '7-0',
            'weight': 300,
            'position': 'Forward',
            'draft_year': 2023,
            'draft_round': 1,
            'draft_pick': 1
        }
    ]

    load_players(updated_players, conn=test_conn)

    result = test_conn.execute(
        """
        SELECT position FROM players
            WHERE player_id = 123
        """
    ).fetchone()

    assert result[0] == 'Forward'
