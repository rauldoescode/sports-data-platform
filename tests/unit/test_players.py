import pytest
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
