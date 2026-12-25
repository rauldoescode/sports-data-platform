import pytest
from src.ingest import players
from src.ingest.players import transform_players


def test_transform_players():
    static_players = [
        {
            'id': 123,
            'first_name': 'John',
            'last_name': 'Doe'
        }
    ]

    player_details = {
        123: {
            'resultSets': [
                {
                    'name': 'CommonPlayerInfo',
                    'headers': ['PERSON_ID', 'FIRST_NAME', 'LAST_NAME', 'COUNTRY'],
                    'rowSet': [[123, 'John', 'Doe', 'Test Country']]
                }
            ]
        }
    }

    result = transform_players(static_players, player_details)

    assert len(result) == 1
    assert result[0]['player_id'] == 123
    assert result[0]['first_name'] == 'John'
    assert result[0]['last_name'] == 'Doe'
    assert result[0]['country'] == 'Test Country'


def test_undrafted_player():
    static_players = [
        {
            'id': 123,
            'first_name': 'John',
            'last_name': 'Doe'
        }
    ]

    player_details = {
        123: {
            'resultSets': [
                {
                    'name': 'CommonPlayerInfo',
                    'headers': ['PERSON_ID', 'FIRST_NAME', 'LAST_NAME', 'DRAFT_YEAR', 'DRAFT_ROUND', 'DRAFT_NUMBER'],
                    'rowSet': [[123, 'John', 'Doe', 'Undrafted', 'Undrafted', 'Undrafted']]
                }
            ]
        }
    }

    result = transform_players(static_players, player_details)

    assert result[0]['draft_year'] is None
    assert result[0]['draft_round'] is None
    assert result[0]['draft_pick'] is None


def test_mismatched_player_ids():
    static_players = [
        {
            'id': 123,
            'first_name': 'John',
            'last_name': 'Doe'
        }
    ]

    player_details = {
        123: {
            'resultSets': [
                {
                    'name': 'CommonPlayerInfo',
                    'headers': ['PERSON_ID', 'FIRST_NAME', 'LAST_NAME'],
                    'rowSet': [[999, 'John', 'Doe']]
                }
            ]
        }
    }

    with pytest.raises(ValueError, match="Player ID mismatch"):
        transform_players(static_players, player_details)


def test_missing_player_fields():
    static_players = [
        {
            'id': 123,
            'first_name': 'John',
            'last_name': 'Doe'
        }
    ]

    player_details = {
        123: {
            'resultSets': [
                {
                    'name': 'CommonPlayerInfo',
                    'headers': ['PERSON_ID', 'FIRST_NAME', 'LAST_NAME'],
                    'rowSet': [[123, 'John', 'Doe']]
                }
            ]
        }
    }

    result = transform_players(static_players, player_details)

    assert result[0]['birthdate'] is None
    assert result[0]['country'] is None
    assert result[0]['school'] is None
    assert result[0]['height'] is None
    assert result[0]['weight'] is None
    assert result[0]['position'] is None
    assert result[0]['draft_year'] is None
    assert result[0]['draft_round'] is None
    assert result[0]['draft_pick'] is None


def test_duplicate_player_ids():
    static_players = [
        {
            'id': 123,
            'first_name': 'John',
            'last_name': 'Doe'
        },
        {
            'id': 123,
            'first_name': 'Jane',
            'last_name': 'Doe'
        }
    ]

    player_details = {
        123: {
            'resultSets': [
                {
                    'name': 'CommonPlayerInfo',
                    'headers': ['PERSON_ID', 'FIRST_NAME', 'LAST_NAME'],
                    'rowSet': [[123, 'John', 'Doe']]
                }
            ]
        }
    }

    with pytest.raises(ValueError, match="Duplicate player ID"):
        transform_players(static_players, player_details)


def test_common_player_info_not_found():
    static_players = [
        {
            'id': 123,
            'first_name': 'John',
            'last_name': 'Doe'
        }
    ]

    player_details = {
        123: {
            'resultSets': [ {'name': 'Test'} ]
        }
    }

    with pytest.raises(ValueError, match="CommonPlayerInfo not found"):
        transform_players(static_players, player_details)


def test_empty_common_player_info():
    static_players = [
        {
            'id': 123,
            'first_name': 'John',
            'last_name': 'Doe'
        }
    ]

    player_details = {
        123: {
            'resultSets': [
                {
                    'name': 'CommonPlayerInfo',
                    'headers': ['PERSON_ID', 'FIRST_NAME', 'LAST_NAME'],
                    'rowSet': []
                }
            ]
        }
    }

    with pytest.raises(ValueError, match="CommonPlayerInfo contains no rows"):
        transform_players(static_players, player_details)


@pytest.fixture
def player_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(players, "STATIC_PLAYERS_PATH", tmp_path / "players.json")
    monkeypatch.setattr(players, "PLAYER_DETAILS_DIR", tmp_path / "details")
    monkeypatch.setattr(players, "get_players", lambda: [{"id": 123}])
    return tmp_path / "details" / "1642926.json"


def player_response(rows):
    return {"resultSets": [{
        "name": "CommonPlayerInfo",
        "headers": ["PERSON_ID", "FIRST_NAME", "LAST_NAME"],
        "rowSet": rows,
    }]}


def test_unlisted_player_fetch_and_replay(player_cache, monkeypatch):
    calls = []
    loaded = []

    def fetch(player_id):
        calls.append(player_id)
        return player_response([[player_id, "Tamar", "Bates"]])

    monkeypatch.setattr(players, "get_player_details", fetch)
    monkeypatch.setattr(players, "load_players", loaded.extend)
    players.run_players_pipeline([1642926], fetch_new_data=True)
    players.run_players_pipeline([1642926], fetch_new_data=True)
    players.run_players_pipeline([1642926])

    assert calls == [1642926]
    assert players.read_raw_json(players.STATIC_PLAYERS_PATH) == [{"id": 123}]
    assert [row["player_id"] for row in loaded] == [1642926] * 3
    assert loaded[0]["last_name"] == "Bates"


@pytest.mark.parametrize("rows, message", [
    ([], "contains no rows"),
    ([[123, "Wrong", "Player"]], "Player ID mismatch"),
    ([[1642926, "Missing"]], "Malformed CommonPlayerInfo"),
    ([[1642926, "Tamar", None]], "Missing LAST_NAME"),
])
def test_invalid_unlisted_player_is_not_cached(player_cache, monkeypatch, rows, message):
    monkeypatch.setattr(players, "get_player_details", lambda _: player_response(rows))
    with pytest.raises(ValueError, match=message):
        players.extract_players([1642926])
    assert not player_cache.exists()


def test_unlisted_cached_player_must_match_requested_id(player_cache):
    players.save_raw_json([{"id": 123}], players.STATIC_PLAYERS_PATH)
    players.save_raw_json(player_response([[123, "Wrong", "Player"]]), player_cache)
    with pytest.raises(ValueError, match="Player ID mismatch"):
        transform_players(*players.load_raw_player_data([1642926]))
