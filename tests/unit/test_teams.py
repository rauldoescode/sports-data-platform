import pytest
from src.ingest.teams import transform_teams


def test_transform_teams():
    static_teams = [
        {
            "id": 123,
            "full_name": "Team A",
            "abbreviation": "TA",
            "city": "Test City",
            "year_founded": 2000
        }
    ]

    team_details = {
        123: {
            "resultSets": [
                {
                    "name": "TeamBackground",
                    "headers": ["TEAM_ID", "ARENA"],
                    "rowSet": [[123, "Test Arena"]]
                }
            ]
        }
    }

    result = transform_teams(static_teams, team_details)

    assert len(result) == 1
    assert result[0]['team_id'] == 123
    assert result[0]['arena'] == "Test Arena"


def test_mismatched_team_ids():
    static_teams = [
        {
            "id": 123,
            "full_name": "Team A",
            "abbreviation": "TA",
            "city": "Test City",
            "year_founded": 2000
        }
    ]

    team_details = {
        123: {
            "resultSets": [
                {
                    "name": "TeamBackground",
                    "headers": ["TEAM_ID", "ARENA"],
                    "rowSet": [[999, "Test Arena"]]
                }
            ]
        }
    }

    # Expect ValueError because the team ID in the static data does not match the team ID in team details
    with pytest.raises(ValueError, match="Team ID mismatch"):
        transform_teams(static_teams, team_details)


def test_missing_arena():
    static_teams = [
        {
            "id": 123,
            "full_name": "Team A",
            "abbreviation": "TA",
            "city": "Test City",
            "year_founded": 2000
        }
    ]

    team_details_arena_null = {
        123: {
            "resultSets": [
                {
                    "name": "TeamBackground",
                    "headers": ["TEAM_ID", "ARENA"],
                    "rowSet": [[123, None]]
                }
            ]
        }
    }

    result_arena_null = transform_teams(static_teams, team_details_arena_null)
    assert result_arena_null[0]['arena'] is None

    team_details_arena_empty = {
        123: {
            "resultSets": [
                {
                    "name": "TeamBackground",
                    "headers": ["TEAM_ID", "ARENA"],
                    "rowSet": [[123, ""]]
                }
            ]
        }
    }

    result_arena_empty = transform_teams(static_teams, team_details_arena_empty)
    assert result_arena_empty[0]['arena'] is None

    team_details_arena_zero = {
         123: {
            "resultSets": [
                {
                    "name": "TeamBackground",
                    "headers": ["TEAM_ID", "ARENA"],
                    "rowSet": [[123, '0']]
                }
            ]
        }
    }

    result_arena_zero = transform_teams(static_teams, team_details_arena_zero)
    assert result_arena_zero[0]['arena'] is None


def test_duplicate_team_ids_rejected():
    static_teams = [
        {
            "id": 123,
            "full_name": "Team A",
            "abbreviation": "TA",
            "city": "Test City",
            "year_founded": 2000
        },
        {
            "id": 123,
            "full_name": "Team A",
            "abbreviation": "TA",
            "city": "Test City",
            "year_founded": 2000
        }
    ]

    team_details = {
        123: {
            "resultSets": [
                {
                    "name": "TeamBackground",
                    "headers": ["TEAM_ID", "ARENA"],
                    "rowSet": [[123, "Test Arena"]]
                }
            ]
        }
    }

    with pytest.raises(ValueError, match="Duplicate team ID"):
        transform_teams(static_teams, team_details)
