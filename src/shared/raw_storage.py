import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

def _resolve_path(filepath):
    """Resolve the path to the file."""
    path = Path(filepath)
    if path.is_absolute():
        return path

    return PROJECT_ROOT / filepath

def save_raw_json(data, filepath):
    """Save JSON data to a file."""

    # Resolve the path to the file
    path = _resolve_path(filepath)

    # Create the parent directory if it doesn't already exist. Also creates any missing
    # intermediate directories.
    path.parent.mkdir(parents=True, exist_ok=True)

    # Write the JSON data to the file
    with path.open('w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

def read_raw_json(filepath):
    """Read JSON data from a file."""

    # Resolve the path to the file
    path = _resolve_path(filepath)

    # Read the JSON data from the file
    with path.open('r', encoding='utf-8') as f:
        return json.load(f)
