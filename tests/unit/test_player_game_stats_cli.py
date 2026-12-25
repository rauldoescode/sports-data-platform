import sys
from unittest.mock import Mock

import pytest

from src.ingest import run


@pytest.fixture
def cli(monkeypatch):
    games = Mock()
    season = Mock()
    monkeypatch.setattr(run, "setup_logging", Mock())
    monkeypatch.setattr(run, "run_player_game_stats_pipeline", games)
    monkeypatch.setattr(run, "run_season_player_game_stats_pipeline", season)
    monkeypatch.setattr(sys, "argv", ["run", "--pipeline", "player_game_stats"])
    return games, season


def test_game_ids_keep_leading_zeros_and_request_order(cli):
    games, season = cli
    sys.argv.extend(["--game-id", "0022500002", "--game-id", "0022500001",
                     "--game-id", "0022500002", "--fetch", "--refresh"])
    run.main()
    games.assert_called_once_with(
        game_ids=["0022500002", "0022500001"], fetch_new_data=True, refresh=True
    )
    season.assert_not_called()


@pytest.mark.parametrize("flags, season_type, size, fetch, resume", [
    ([], "Regular Season", 25, False, False),
    (["--season-type", "Playoffs", "--batch-size", "5", "--fetch", "--resume"],
     "Playoffs", 5, True, True),
])
def test_season_options(cli, flags, season_type, size, fetch, resume):
    games, season = cli
    sys.argv.extend(["--season", "2025-26", *flags])
    run.main()
    season.assert_called_once_with(
        season="2025-26", season_type=season_type, batch_size=size,
        fetch_new_data=fetch, refresh=False, resume=resume
    )
    games.assert_not_called()


@pytest.mark.parametrize("flags, message", [
    ([], "either --game-id or --season"),
    (["--game-id", "0022500001", "--season", "2025-26"], "not both"),
    (["--game-id", "0022500001", "--resume"], "--resume is only supported"),
    (["--game-id", "0022500001", "--batch-size", "5"], "--batch-size is only supported"),
    (["--game-id", "0022500001", "--season-type", "Playoffs"], "--season-type is only supported"),
    (["--season", "2025-26", "--batch-size", "0"], "--batch-size must be greater"),
    (["--season", "2025-26", "--refresh"], "--refresh requires --fetch"),
])
def test_invalid_options_stop_before_ingestion(cli, capsys, flags, message):
    games, season = cli
    sys.argv.extend(flags)
    with pytest.raises(SystemExit) as error:
        run.main()
    assert error.value.code == 2
    assert message in capsys.readouterr().err
    games.assert_not_called()
    season.assert_not_called()
