import logging
from copy import deepcopy
from unittest.mock import MagicMock, Mock, call

import pytest

from src.ingest import player_game_stats
from src.shared.raw_storage import save_raw_json


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(player_game_stats, "GAME_STATS_DIR", tmp_path)
    return tmp_path


def test_load_preserves_raw_data_and_request_order(cache):
    ids = ["0022500002", "0022500001"]
    responses = []
    for game_id in ids:
        data = {"boxScoreTraditional": {"gameId": game_id}, "meta": {"code": 200}}
        save_raw_json(data, cache / f"{game_id}.json")
        responses.append(data)

    assert player_game_stats.load_raw_player_game_data(ids + ids[:1]) == [
        *responses, responses[0]
    ]


def test_load_empty_request(cache):
    assert player_game_stats.load_raw_player_game_data([]) == []


def test_load_invalid_id(cache):
    with pytest.raises(ValueError, match="Invalid game ID"):
        player_game_stats.load_raw_player_game_data([22500001])


def test_load_missing_file(cache):
    with pytest.raises(FileNotFoundError, match="0022500001"):
        player_game_stats.load_raw_player_game_data(["0022500001"])


def test_load_invalid_json(cache):
    (cache / "0022500001.json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON.*0022500001"):
        player_game_stats.load_raw_player_game_data(["0022500001"])


@pytest.mark.parametrize("data", [[], {}, {"boxScoreTraditional": None},
                                  {"boxScoreTraditional": {}}])
def test_load_missing_game_id(cache, data):
    save_raw_json(data, cache / "0022500001.json")
    with pytest.raises(ValueError, match="Missing boxScoreTraditional.gameId"):
        player_game_stats.load_raw_player_game_data(["0022500001"])


def test_load_wrong_game(cache):
    data = {"boxScoreTraditional": {"gameId": "0022500002"}}
    save_raw_json(data, cache / "0022500001.json")
    with pytest.raises(ValueError, match="expected 0022500001, found '0022500002'"):
        player_game_stats.load_raw_player_game_data(["0022500001"])


@pytest.fixture
def game():
    stats = {
        "minutes": "30:50", "points": 6, "assists": 2, "reboundsOffensive": 1,
        "reboundsDefensive": 3, "steals": 0, "blocks": 1, "turnovers": 2,
        "foulsPersonal": 3, "fieldGoalsMade": 2, "fieldGoalsAttempted": 5,
        "threePointersMade": 1, "threePointersAttempted": 2,
        "freeThrowsMade": 1, "freeThrowsAttempted": 1, "plusMinusPoints": -7,
    }
    team = {
        "teamId": 10,
        "players": [
            {"personId": 1, "statistics": stats, "comment": ""},
            {"personId": 2, "statistics": {"minutes": "", "points": 0},
             "comment": "DNP - Coach's Decision"},
        ],
        "statistics": stats.copy(),
    }
    away = deepcopy(team)
    away["teamId"] = 20
    away["players"][0]["personId"] = 3
    away["players"][1]["personId"] = 4
    return {
        "gameId": "0022500001", "homeTeamId": 10, "awayTeamId": 20,
        "homeTeam": team, "awayTeam": away,
    }


def transform(*games):
    return player_game_stats.transform_player_game_stats(
        [{"boxScoreTraditional": game} for game in games]
    )


def test_transform_preserves_source_and_historical_teams(game):
    later = deepcopy(game)
    later["gameId"] = "0022500002"
    later["homeTeam"]["players"][0]["personId"] = 3
    later["awayTeam"]["players"][0]["personId"] = 1
    original = deepcopy(game)
    rows = transform(game, later)
    assert game == original
    assert len(rows) == 8
    assert [(r["game_id"], r["team_id"]) for r in rows if r["player_id"] == 1] == [
        ("0022500001", 10), ("0022500002", 20)
    ]
    assert rows[0] == {
        "game_id": "0022500001", "team_id": 10, "player_id": 1,
        "played": True, "comment": None, "minutes_seconds": 1850,
        "points": 6, "assists": 2, "off_rebounds": 1, "def_rebounds": 3,
        "steals": 0, "blocks": 1, "turnovers": 2, "personal_fouls": 3,
        "field_goals_made": 2, "field_goals_attempted": 5,
        "three_pointers_made": 1, "three_pointers_attempted": 2,
        "free_throws_made": 1, "free_throws_attempted": 1,
    }
    assert rows[1]["played"] is False
    assert rows[1]["comment"] == "DNP - Coach's Decision"
    assert rows[1]["minutes_seconds"] is None
    assert all(rows[1][field] is None for field in player_game_stats.STAT_FIELDS)


def test_multiple_players_and_zero_minutes(game):
    team = game["homeTeam"]
    stats = dict.fromkeys(player_game_stats.STAT_FIELDS.values(), 0)
    stats.update(minutes="0:00", assists=1)
    team["players"].append({"personId": 5, "statistics": stats})
    team["statistics"].update(assists=3, minutes="30:51")
    row = transform(game)[2]
    assert row["played"] is True
    assert row["minutes_seconds"] == row["points"] == 0


@pytest.mark.parametrize("minutes, team_minutes, expected", [
    ("30:60", "31:00", 1860),
    ("0:60", "1:00", 60),
])
def test_sixty_seconds_carry_into_next_minute(game, minutes, team_minutes, expected):
    team = game["homeTeam"]
    stats = team["players"][0]["statistics"]
    stats["minutes"] = minutes
    team["statistics"]["minutes"] = team_minutes

    row = transform(game)[0]
    assert row["minutes_seconds"] == expected
    assert stats["minutes"] == minutes


@pytest.mark.parametrize("field", player_game_stats.STAT_FIELDS.values())
def test_reconcile_each_team_independently(game, field):
    game["homeTeam"]["statistics"][field] += 1
    with pytest.raises(ValueError, match=f"homeTeam 10: {field} mismatch"):
        transform(game)


@pytest.mark.parametrize("changes, message", [
    ({"minutes": "2:61"}, "invalid minutes"),
    ({"minutes": "2:6"}, "invalid minutes"),
    ({"minutes": ""}, "without a nonparticipation reason"),
    ({"points": 7}, "shooting totals"),
    ({"assists": None}, "assists"),
    ({"blocks": True}, "blocks"),
    ({"steals": -1}, "steals"),
    ({"turnovers": 1.5}, "turnovers"),
    ({"fieldGoalsMade": 6}, "exceeds attempts"),
    ({"threePointersAttempted": 5}, "inconsistent"),
])
def test_invalid_player_stats(game, changes, message):
    game["homeTeam"]["players"][0]["statistics"].update(changes)
    with pytest.raises(ValueError, match=message):
        transform(game)


def test_dnp_conflicts(game):
    stats = game["homeTeam"]["players"][1]["statistics"]
    stats["points"] = 1
    with pytest.raises(ValueError, match="nonparticipant"):
        transform(game)
    stats.update(points=0, minutes="1:00")
    with pytest.raises(ValueError, match="conflicts"):
        transform(game)


def test_invalid_rosters(game):
    with pytest.raises(ValueError, match="Duplicate game"):
        transform(game, game)
    game["awayTeam"]["players"][0]["personId"] = 1
    with pytest.raises(ValueError, match="duplicate player"):
        transform(game)
    game["awayTeam"]["teamId"] = 10
    with pytest.raises(ValueError, match="mismatched teamId"):
        transform(game)


def test_team_time_and_missing_totals(game):
    game["awayTeam"]["statistics"]["minutes"] = "31:00"
    with pytest.raises(ValueError, match="seconds mismatch"):
        transform(game)
    del game["awayTeam"]["statistics"]
    with pytest.raises(ValueError, match="missing team statistics"):
        transform(game)


@pytest.mark.parametrize("responses", [[], [None], [{}], [{"boxScoreTraditional": {}}]])
def test_invalid_responses(responses):
    with pytest.raises(ValueError):
        player_game_stats.transform_player_game_stats(responses)


@pytest.fixture
def season_pipeline(monkeypatch):
    connection = MagicMock()
    lookup = Mock()
    run_batch = Mock()
    sleep = Mock()
    monkeypatch.setattr(player_game_stats, "get_connection", connection)
    monkeypatch.setattr(player_game_stats, "get_game_ids", lookup)
    monkeypatch.setattr(player_game_stats, "run_player_game_stats_pipeline", run_batch)
    monkeypatch.setattr(player_game_stats.time, "sleep", sleep)
    return lookup, run_batch, sleep


def test_season_batches_and_refresh(season_pipeline, caplog):
    lookup, run_batch, sleep = season_pipeline
    ids = [f"00225{i:05d}" for i in range(53)]
    lookup.return_value = ids
    with caplog.at_level(logging.INFO):
        player_game_stats.run_season_player_game_stats_pipeline(
            "2025-26", "Playoffs", fetch_new_data=True, refresh=True
        )
    assert run_batch.call_args_list == [
        call(batch, fetch_new_data=True, refresh=True)
        for batch in (ids[:25], ids[25:50], ids[50:])
    ]
    assert sleep.call_args_list == [call(1), call(1)]
    assert "53/53 games (100.00%)" in caplog.text


def test_season_stops_and_resumes(season_pipeline, caplog):
    lookup, run_batch, sleep = season_pipeline
    ids = ["0022500001", "0022500002", "0022500003"]
    lookup.side_effect = [ids, ids, ids[1:]]
    run_batch.side_effect = [None, RuntimeError("failed load"), None]
    with caplog.at_level(logging.INFO):
        with pytest.raises(RuntimeError, match="failed load"):
            player_game_stats.run_season_player_game_stats_pipeline("2025-26", batch_size=1)
        assert run_batch.call_count == 2
        assert "1/3 games" in caplog.text
        assert "2/3 games" not in caplog.text
        assert "0022500002" in caplog.text
        player_game_stats.run_season_player_game_stats_pipeline("2025-26", resume=True)
    assert lookup.call_args.kwargs == {"only_missing": True}
    run_batch.assert_called_with(ids[1:], fetch_new_data=False, refresh=False)
    assert "3/3 games" in caplog.text
    sleep.assert_not_called()


def test_empty_and_completed_seasons(season_pipeline):
    lookup, run_batch, _ = season_pipeline
    lookup.side_effect = [[], ["0022500001"], []]
    with pytest.raises(ValueError, match="Run the games pipeline"):
        player_game_stats.run_season_player_game_stats_pipeline("2025-26", resume=True)
    player_game_stats.run_season_player_game_stats_pipeline("2025-26", resume=True)
    run_batch.assert_not_called()


@pytest.mark.parametrize("options", [
    {"batch_size": 0}, {"batch_size": -1}, {"batch_size": True},
    {"refresh": True}, {"fetch_new_data": True, "refresh": True, "resume": True},
])
def test_invalid_season_options(season_pipeline, options):
    lookup, run_batch, _ = season_pipeline
    with pytest.raises(ValueError):
        player_game_stats.run_season_player_game_stats_pipeline("2025-26", **options)
    lookup.assert_not_called()
    run_batch.assert_not_called()


def test_retry_reuses_completed_downloads_and_refresh_replaces_cache(cache, monkeypatch):
    first, second = "0022500001", "0022500002"
    original = {"boxScoreTraditional": {"gameId": first}, "meta": {"version": 1}}
    other = {"boxScoreTraditional": {"gameId": second}}
    updated = {"boxScoreTraditional": {"gameId": first}, "meta": {"version": 2}}
    fetch = Mock(side_effect=[original, TimeoutError("NBA timeout"), other, updated])
    sleep = Mock()
    monkeypatch.setattr(player_game_stats, "get_player_game_stats", fetch)
    monkeypatch.setattr(player_game_stats.time, "sleep", sleep)

    with pytest.raises(TimeoutError, match="NBA timeout"):
        player_game_stats.extract_player_game_stats([first, second])
    assert not (cache / f"{second}.json").exists()

    player_game_stats.extract_player_game_stats([first, second, second])
    assert player_game_stats.load_raw_player_game_data([first, second]) == [original, other]
    player_game_stats.extract_player_game_stats([first, first], refresh=True)
    assert player_game_stats.load_raw_player_game_data([first]) == [updated]
    assert fetch.call_args_list == [call(first), call(second), call(second), call(first)]
    sleep.assert_called_once_with(1)


@pytest.mark.parametrize("ids", [[], ["22500001"], [22500001], ["002250000x"]])
def test_invalid_extraction_request_never_calls_api(cache, monkeypatch, ids):
    fetch = Mock()
    monkeypatch.setattr(player_game_stats, "get_player_game_stats", fetch)
    with pytest.raises(ValueError):
        player_game_stats.extract_player_game_stats(ids)
    fetch.assert_not_called()
