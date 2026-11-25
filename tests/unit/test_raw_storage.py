from src.shared.raw_storage import (save_raw_json, read_raw_json)


def test_json_round_trip(tmp_path):
    sample = {
        "team_id": 1610612757,
        "name": "Portland Trail Blazers"
    }

    filepath = tmp_path / "blazers.json"

    save_raw_json(sample, filepath)
    loaded = read_raw_json(filepath)

    assert loaded == sample
    assert filepath.exists()