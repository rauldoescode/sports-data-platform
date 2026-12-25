from contextlib import nullcontext
from unittest.mock import Mock

import pytest

from src.ingest import player_game_stats as stats


def insert_player(conn, player_id):
    conn.execute(
        "INSERT INTO players (player_id, first_name, last_name) VALUES (%s, %s, %s)",
        (player_id, "Test", "Player"),
    )


def test_get_missing_player_ids(test_conn):
    insert_player(test_conn, 101)
    assert stats.get_missing_player_ids([], test_conn) == []
    assert stats.get_missing_player_ids({101}, test_conn) == []
    assert stats.get_missing_player_ids([103, 102, 101, 103], test_conn) == [102, 103]


@pytest.fixture
def pipeline(test_conn, monkeypatch):
    # Keep every database operation inside the rollback fixture
    monkeypatch.setattr(stats, "get_connection", lambda: nullcontext(test_conn))
    monkeypatch.setattr(stats, "load_raw_player_game_data", Mock(return_value=[{}]))
    insert_player(test_conn, 101)
    test_conn.execute("""
        INSERT INTO teams (team_id, name, abbreviation, city, year_founded)
        VALUES (11, 'Team A', 'AAA', 'City A', 2000),
               (22, 'Team B', 'BBB', 'City B', 2000)
    """)
    test_conn.execute("""
        INSERT INTO games (game_id, game_date, season, season_type, home_team_id,
                           away_team_id, home_score, away_score, is_neutral_site)
        VALUES ('0022500001', '2025-11-01', '2025-26', 'Regular Season', 11, 22, 100, 90, false)
    """)
    active = dict.fromkeys(stats.STAT_FIELDS, 0)
    active.update(game_id="0022500001", team_id=11, player_id=101,
                  played=True, minutes_seconds=300, assists=2, comment=None)
    inactive = dict.fromkeys(stats.STAT_FIELDS)
    inactive.update(game_id="0022500001", team_id=22, player_id=102,
                    played=False, minutes_seconds=None, comment="DNP")
    monkeypatch.setattr(stats, "transform_player_game_stats", Mock(return_value=[active, inactive]))
    fetch = Mock()
    monkeypatch.setattr(stats, "run_players_pipeline", fetch)
    return active, fetch


def test_pipeline_backfills_only_missing_players_and_upserts(pipeline, test_conn):
    active, fetch = pipeline

    def backfill(player_ids, fetch_new_data):
        for player_id in player_ids:
            insert_player(test_conn, player_id)

    fetch.side_effect = backfill
    query = "SELECT player_id, assists FROM player_game_stats WHERE game_id = %s ORDER BY player_id"
    game_id = active["game_id"]
    stats.run_player_game_stats_pipeline([game_id])
    assert test_conn.execute(query, (game_id,)).fetchall() == [(101, 2), (102, None)]

    active["assists"] = 4
    stats.run_player_game_stats_pipeline([game_id])
    assert test_conn.execute(query, (game_id,)).fetchall() == [(101, 4), (102, None)]
    fetch.assert_called_once_with([102], fetch_new_data=True)


def test_pipeline_stops_if_player_still_missing(pipeline, test_conn):
    active, fetch = pipeline
    with pytest.raises(ValueError, match="Missing players after fetching.*102"):
        stats.run_player_game_stats_pipeline([active["game_id"]])
    fetch.assert_called_once_with([102], fetch_new_data=True)
    assert test_conn.execute(
        "SELECT count(*) FROM player_game_stats WHERE game_id = %s", (active["game_id"],)
    ).fetchone() == (0,)


def test_resume_filters_loaded_games_by_season_and_type(pipeline, test_conn):
    active, fetch = pipeline
    insert_player(test_conn, 102)
    test_conn.execute("""
        INSERT INTO games (game_id, game_date, season, season_type, home_team_id,
                           away_team_id, home_score, away_score, is_neutral_site)
        VALUES ('0022500002', '2025-10-31', '2025-26', 'Regular Season', 11, 22, 90, 80, false),
               ('0042500003', '2026-04-30', '2025-26', 'Playoffs', 11, 22, 95, 80, false),
               ('0022400004', '2024-11-01', '2024-25', 'Regular Season', 11, 22, 90, 80, false)
    """)
    args = ("2025-26", "Regular Season", test_conn)
    assert stats.get_game_ids(*args) == ["0022500002", active["game_id"]]
    stats.run_player_game_stats_pipeline([active["game_id"]])
    assert stats.get_game_ids(*args, only_missing=True) == ["0022500002"]
    fetch.assert_not_called()


def test_resume_skips_partial_game_and_explicit_replay_restores_rows(pipeline, test_conn):
    active, fetch = pipeline
    insert_player(test_conn, 102)
    stats.load_player_game_stats([active], conn=test_conn)
    query = "SELECT player_id FROM player_game_stats WHERE game_id = %s ORDER BY player_id"
    params = (active["game_id"],)

    stats.run_season_player_game_stats_pipeline("2025-26", resume=True)
    stats.load_raw_player_game_data.assert_not_called()
    assert test_conn.execute(query, params).fetchall() == [(101,)]

    stats.run_player_game_stats_pipeline([active["game_id"]])
    assert test_conn.execute(query, params).fetchall() == [(101,), (102,)]
    fetch.assert_not_called()
