import json
from pathlib import Path

def save_raw_json(data, filepath):
    """Save JSON data to a file."""

    # Get the absolute path of this script and move back to the root directory
    root_directory = Path(__file__).resolve().parents[2]

    # Append the filepath to the root directory
    path = root_directory / filepath

    # Create the parent directory if it doesn't already exist. Also creates any missing
    # intermediate directories.
    path.parent.mkdir(parents=True, exist_ok=True)

    # Write the JSON data to the file
    with path.open('w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

def read_raw_json(filepath):
    """Read JSON data from a file."""

    # Create a Path object from the filepath
    path = Path(filepath)

    # Read the JSON data from the file
    with path.open('r', encoding='utf-8') as f:
        return json.load(f)
