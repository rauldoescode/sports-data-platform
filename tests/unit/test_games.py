import pytest
from datetime import date

from src.ingest import games

from src.ingest.games import (
    transform_games,
    _validate_season,
    _validate_season_type,
    _get_expected_season_id
)


@pytest.fixture
def sample_gamelog():
    return {
        'resultSets': [
            {
                'name': 'LeagueGameLog',
                'headers': [
                    'SEASON_ID',
                    'GAME_ID',
                    'GAME_DATE',
                    'TEAM_ID',
                    'TEAM_ABBREVIATION',
                    'MATCHUP',
                    'PTS'
                ],
                'rowSet': [
                    [
                        '22024',
                        '0022400001',
                        '2024-10-22',
                        1610612757,
                        'POR',
                        'POR vs. LAL',
                        115
                    ],
                    [
                        '22024',
                        '0022400001',
                        '2024-10-22',
                        1610612747,
                        'LAL',
                        'LAL @ POR',
                        108
                    ]
                ]
            }
        ]
    }


def test_transform_games(sample_gamelog):
    result = transform_games(
        sample_gamelog,
        '2024-25',
        'Regular Season'
    )

    assert len(result) == 1

    assert result[0] == {
        'game_id': '0022400001',
        'game_date': date(2024, 10, 22),
        'season': '2024-25',
        'season_type': 'Regular Season',
        'home_team_id': 1610612757,
        'away_team_id': 1610612747,
        'home_score': 115,
        'away_score': 108,
        'is_neutral_site': False
    }


def test_reversed_row_order(sample_gamelog):
    original_result = transform_games(
        sample_gamelog,
        '2024-25',
        'Regular Season'
    )

    sample_gamelog['resultSets'][0]['rowSet'].reverse()

    reversed_result = transform_games(
        sample_gamelog,
        '2024-25',
        'Regular Season'
    )

    assert original_result == reversed_result


def test_neutral_site_game(sample_gamelog):
    rows = sample_gamelog['resultSets'][0]['rowSet']
    rows[0][5] = "POR @ LAL"

    result = transform_games(sample_gamelog, "2024-25", "Regular Season")
    game, = result
    assert game["is_neutral_site"] is True
    assert (game['home_team_id'], game['home_score']) == (1610612747, 108)
    assert (game['away_team_id'], game['away_score']) == (1610612757, 115)

    rows.reverse()
    assert transform_games(sample_gamelog, "2024-25", "Regular Season") == result


def test_multiple_games(sample_gamelog):
    rows = sample_gamelog['resultSets'][0]['rowSet']

    boston_row = [
        '22024',
        '0022400002',
        '2024-10-22',
        1610612738,
        'BOS',
        'BOS vs. NYK',
        120
    ]

    new_york_row = [
        '22024',
        '0022400002',
        '2024-10-22',
        1610612752,
        'NYK',
        'NYK @ BOS',
        110
    ]

    rows.insert(1, boston_row)
    rows.append(new_york_row)

    result = transform_games(
        sample_gamelog,
        '2024-25',
        'Regular Season'
    )

    assert len(result) == 2

    games_by_id = {
        game['game_id']: game
        for game in result
    }

    assert set(games_by_id) == {'0022400001', '0022400002'}

    # Verify Portland vs. Los Angeles
    game1 = games_by_id['0022400001']

    assert game1['home_team_id'] == 1610612757
    assert game1['away_team_id'] == 1610612747
    assert game1['home_score'] == 115
    assert game1['away_score'] == 108

    # Verify Boston vs. New York
    game2 = games_by_id['0022400002']

    assert game2['home_team_id'] == 1610612738
    assert game2['away_team_id'] == 1610612752
    assert game2['home_score'] == 120
    assert game2['away_score'] == 110


@pytest.mark.parametrize(
    'season, expected',
    [
        ("2024-25", True),
        ("2026-27", True),
        ("1999-00", True),
        ("2024-99", False),
        ("2024-2025", False),
        ("24-25", False),
        ("2024/25", False),
        ("2024-25-26", False),
        ("", False),
        (None, False)
    ]
)
def test_validate_season(season, expected):
    assert _validate_season(season) == expected


@pytest.mark.parametrize(
    'season_type, expected',
    [
        ("Regular Season", True),
        ("Playoffs", True),
        ("Other", False),
        ("", False),
        (None, False)
    ]
)
def test_validate_season_type(season_type, expected):
    assert _validate_season_type(season_type) == expected


@pytest.mark.parametrize(
    'season, season_type, expected',
    [
        ("2024-25", "Regular Season", "22024"),
        ("2024-25", "Playoffs", "42024"),
        ("2025-26", "Regular Season", "22025"),
        ("2025-26", "Playoffs", "42025"),
        ("1999-00", "Regular Season", "21999")
    ]
)
def test_validate_get_expected_season_id(season, season_type, expected):
    assert _get_expected_season_id(season, season_type) == expected


def test_mismatched_season_id(sample_gamelog):
    rows = sample_gamelog['resultSets'][0]['rowSet']

    rows[0][0] = '22023'
    rows[1][0] = '22023'

    with pytest.raises(ValueError, match="Season ID mismatch"):
        transform_games(
            sample_gamelog, "2024-25", "Regular Season"
        )


def test_missing_league_game_log(sample_gamelog):
    sample_gamelog['resultSets'][0]['name'] = 'WrongName'

    with pytest.raises(ValueError, match="LeagueGameLog not found"):
        transform_games(
            sample_gamelog, "2024-25", "Regular Season"
        )


def test_missing_required_headers(sample_gamelog):
    headers = sample_gamelog['resultSets'][0]['headers']

    headers.remove('PTS')

    with pytest.raises(ValueError, match="missing required headers"):
        transform_games(
            sample_gamelog, "2024-25", "Regular Season"
        )


def test_mismatched_row_length(sample_gamelog):
    rows = sample_gamelog['resultSets'][0]['rowSet']

    rows[0].pop()

    with pytest.raises(ValueError, match="zip"):
        transform_games(
            sample_gamelog, "2024-25", "Regular Season"
        )


def test_incomplete_game(sample_gamelog):
    sample_gamelog['resultSets'][0]['rowSet'].pop()

    with pytest.raises(ValueError, match="expected 2"):
        transform_games(
            sample_gamelog, "2024-25", "Regular Season"
        )


@pytest.mark.parametrize(
    "home_matchup, away_matchup",
    [
        ("POR vs. LAL", "LAL vs. POR"),
        ("POR @ LAL", "LAL @ BOS"),
        ("POR @ LAL", "POR @ LAL"),
        ("BOS @ NYK", "NYK @ BOS"),
        ("POR vs. LAL", "BOS @ NYK"),
        ("POR vs. LAL", None),
        ("Invalid", "LAL @ POR"),
        ("", "")
    ]
)
def test_invalid_matchups(
        sample_gamelog,
        home_matchup,
        away_matchup
):
    rows = sample_gamelog['resultSets'][0]['rowSet']

    rows[0][5] = home_matchup
    rows[1][5] = away_matchup

    with pytest.raises(ValueError, match="(?i)matchup"):
        transform_games(
            sample_gamelog, "2024-25", "Regular Season"
        )


@pytest.mark.parametrize(
    "home_score, away_score",
    [
        (-1, 108),
        (115, -1),
        (None, 108),
        (115, None),
        ("115", 108),
        (115.5, 108),
        (True, 108),
        (108, 108)
    ]
)
def test_invalid_scores(sample_gamelog, home_score, away_score):
    rows = sample_gamelog['resultSets'][0]['rowSet']

    rows[0][6] = home_score
    rows[1][6] = away_score

    with pytest.raises(ValueError, match="invalid scores"):
        transform_games(
            sample_gamelog, "2024-25", "Regular Season"
        )


def test_extra_team_rows(sample_gamelog):
    rows = sample_gamelog['resultSets'][0]['rowSet']
    rows.append(rows[0].copy())

    with pytest.raises(ValueError, match="3 teams, expected 2"):
        transform_games(sample_gamelog, "2024-25", "Regular Season")


def test_duplicate_team_ids(sample_gamelog):
    rows = sample_gamelog['resultSets'][0]['rowSet']
    rows[1][3] = rows[0][3]

    with pytest.raises(ValueError, match="invalid team IDs"):
        transform_games(sample_gamelog, "2024-25", "Regular Season")


@pytest.mark.parametrize("team_index", [0, 1], ids=["home", "away"])
@pytest.mark.parametrize("team_id", [None, 0, -1, "1610612757", 1.5, True])
def test_invalid_team_ids(sample_gamelog, team_index, team_id):
    rows = sample_gamelog['resultSets'][0]['rowSet']
    rows[team_index][3] = team_id

    with pytest.raises(ValueError, match="invalid team IDs"):
        transform_games(sample_gamelog, "2024-25", "Regular Season")


def test_mismatched_game_dates(sample_gamelog):
    rows = sample_gamelog['resultSets'][0]['rowSet']
    rows[1][2] = "2024-10-23"

    with pytest.raises(ValueError, match="Game dates.*are different"):
        transform_games(sample_gamelog, "2024-25", "Regular Season")


@pytest.mark.parametrize("game_date", [None, "", "2024-02-30", "10/22/2024", 20241022])
def test_invalid_game_date(sample_gamelog, game_date):
    for row in sample_gamelog['resultSets'][0]['rowSet']:
        row[2] = game_date

    with pytest.raises(ValueError, match="invalid game date"):
        transform_games(sample_gamelog, "2024-25", "Regular Season")


@pytest.mark.parametrize(
    "game_id",
    [None, "", 22400001, "002240001", "00224000011", "002240000X", "0122400001"]
)
def test_invalid_game_id(sample_gamelog, game_id):
    for row in sample_gamelog['resultSets'][0]['rowSet']:
        row[1] = game_id

    with pytest.raises(ValueError, match="Invalid game ID"):
        transform_games(sample_gamelog, "2024-25", "Regular Season")


def test_empty_row_set(sample_gamelog):
    sample_gamelog['resultSets'][0]['rowSet'].clear()

    with pytest.raises(ValueError, match="LeagueGameLog contains no rows"):
        transform_games(sample_gamelog, "2024-25", "Regular Season")


def test_extract_games_saves_raw_data(sample_gamelog, tmp_path, monkeypatch):
    monkeypatch.setattr(games, 'GAMES_DIR', tmp_path)
    monkeypatch.setattr(games, 'get_games', lambda season, season_type: sample_gamelog)

    games.extract_games("2024-25", "Regular Season")
    filepath = tmp_path / '2024-25' / 'regular_season.json'

    assert filepath.exists()
    assert games.read_raw_json(filepath) == sample_gamelog


def test_extract_games_skips_cached_data(sample_gamelog, tmp_path, monkeypatch):
    monkeypatch.setattr(games, 'GAMES_DIR', tmp_path)

    filepath = games.get_games_filepath("2024-25", "Regular Season")
    games.save_raw_json(sample_gamelog, filepath)

    def unexpected_api_call(*args, **kwargs):
        pytest.fail('API should not be called when cached')

    monkeypatch.setattr(games, 'get_games', unexpected_api_call)

    games.extract_games('2024-25', 'Regular Season', False)

    assert games.read_raw_json(filepath) == sample_gamelog


def test_extract_games_refreshes_cache(sample_gamelog, tmp_path, monkeypatch):
    monkeypatch.setattr(games, 'GAMES_DIR', tmp_path)

    filepath = games.get_games_filepath("2024-25", "Regular Season")
    games.save_raw_json(sample_gamelog, filepath)

    sample_gamelog['resultSets'][0]['rowSet'][0][6] = 116
    monkeypatch.setattr(games, 'get_games', lambda season, season_type: sample_gamelog)

    games.extract_games("2024-25", "Regular Season", refresh=True)

    assert games.read_raw_json(filepath) == sample_gamelog
