from datetime import date

import pytest
from psycopg.errors import (ForeignKeyViolation, CheckViolation)

from src.ingest.teams import load_teams
from src.ingest.games import load_games


@pytest.fixture
def sample_teams():
    return [
        {
            "team_id": 123,
            "name": "Test Team 1",
            "abbreviation": "TS1",
            "city": "Test City 1",
            "year_founded": 2000,
            "arena": "Test 1 Arena"
        },
        {
            "team_id": 456,
            "name": "Test Team 2",
            "abbreviation": "TS2",
            "city": "Test City 2",
            "year_founded": 2001,
            "arena": "Test 2 Arena"
        }
    ]


def test_load_games_is_idempotent(sample_teams, test_conn):
    load_teams(sample_teams, conn=test_conn)

    game = [
        {
            'game_id': '0000000001',
            'game_date': date(2023, 1, 1),
            'season': '2023-24',
            'season_type': 'Regular Season',
            'home_team_id': 123,
            'away_team_id': 456,
            'home_score': 10,
            'away_score': 5,
            'is_neutral_site': False
        }
    ]

    load_games(game, conn=test_conn)
    load_games(game, conn=test_conn)

    result = test_conn.execute(
        """
        SELECT game_id, game_date, season, season_type,
               home_team_id, away_team_id, home_score, away_score, is_neutral_site
        FROM games
        WHERE game_id = %s
        """,
        (game[0]['game_id'],)
    ).fetchall()

    assert result == [
        ('0000000001', date(2023, 1, 1), '2023-24', 'Regular Season', 123, 456, 10, 5, False)
    ]


def test_load_games_upsert(sample_teams, test_conn):
    load_teams(sample_teams, conn=test_conn)

    game = [
        {
            'game_id': '0000000001',
            'game_date': date(2023, 1, 1),
            'season': '2023-24',
            'season_type': 'Regular Season',
            'home_team_id': 123,
            'away_team_id': 456,
            'home_score': 10,
            'away_score': 5,
            'is_neutral_site': False
        }
    ]

    load_games(game, conn=test_conn)

    game[0]['home_score'] = 15
    game[0]['is_neutral_site'] = True

    load_games(game, conn=test_conn)

    result = test_conn.execute(
        """
        SELECT game_id, home_team_id, away_team_id, home_score, away_score, is_neutral_site
        FROM games
        WHERE game_id = %s
        """,
        (game[0]["game_id"],)
    ).fetchall()

    assert len(result) == 1
    assert result == [
        ('0000000001', 123, 456, 15, 5, True)
    ]


def test_unknown_team_rejected(sample_teams, test_conn):
    load_teams(sample_teams, conn=test_conn)

    game = [
        {
            'game_id': '0000000001',
            'game_date': date(2023, 1, 1),
            'season': '2023-24',
            'season_type': 'Regular Season',
            'home_team_id': 123,
            'away_team_id': 457,
            'home_score': 10,
            'away_score': 5,
            'is_neutral_site': False
        }
    ]

    with pytest.raises(ForeignKeyViolation):
        with test_conn.transaction():
            load_games(game, conn=test_conn)


def test_same_team_rejected(sample_teams, test_conn):
    load_teams(sample_teams, conn=test_conn)
    team_id = sample_teams[0]['team_id']

    game = [
        {
            'game_id': '0000000001',
            'game_date': date(2023, 1, 1),
            'season': '2023-24',
            'season_type': 'Regular Season',
            'home_team_id': team_id,
            'away_team_id': team_id,
            'home_score': 10,
            'away_score': 5,
            'is_neutral_site': False
        }
    ]

    with pytest.raises(CheckViolation):
        with test_conn.transaction():
            load_games(game, conn=test_conn)
