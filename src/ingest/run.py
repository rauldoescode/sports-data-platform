from src.ingest.teams import (extract_teams, load_raw_team_data, transform_teams, load_teams, run_teams_pipeline)

from src.shared.logging_config import setup_logging

def main():
    # Run the teams' pipeline
    run_teams_pipeline()

if __name__ == '__main__':
    setup_logging()
    main()