import argparse

from src.ingest.teams import (extract_teams, load_raw_team_data, transform_teams, load_teams, run_teams_pipeline)
from src.shared.logging_config import setup_logging

def main():
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Run SportsPulse ingestion pipelines'
    )

    parser.add_argument(
        '--fetch',
        action='store_true',
        help='Fetch new data from the API'
    )

    args = parser.parse_args()

    # Set up logging
    setup_logging()

    # Run the teams' pipeline
    run_teams_pipeline(fetch_new_data=args.fetch)

if __name__ == '__main__':
    main()