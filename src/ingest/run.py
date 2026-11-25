import argparse

from src.ingest.teams import run_teams_pipeline
from src.ingest.players import run_players_pipeline
from src.shared.logging_config import setup_logging


def main():
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Run SportsPulse ingestion pipelines'
    )

    parser.add_argument(
        '--pipeline',
        choices=['teams', 'players'],
        default='teams',
        help='The pipeline to run (default: teams)'
    )

    parser.add_argument(
        '--fetch',
        action='store_true',
        help='Fetch missing data from the API'
    )

    parser.add_argument(
        '--player-id',
        type=int,
        action='append',
        dest='player_ids',
        metavar='PLAYER_ID',
        help='Player ID to ingest (repeat for multiple players)'
    )

    parser.add_argument(
        '--refresh',
        action='store_true',
        help='Refetch selected players even if cached (requires --fetch)'
    )

    args = parser.parse_args()

    # Validate command-line arguments
    if args.pipeline == 'teams':
        if args.player_ids:
            parser.error("--player-id is only valid for the 'players' pipeline")

        if args.refresh:
            parser.error("--refresh is only supported for the 'players' pipeline")
    elif args.pipeline == 'players':
        if not args.player_ids:
            parser.error("At least one --player-id is required")

        if args.refresh and not args.fetch:
            parser.error("--refresh requires --fetch")

    # Set up logging
    setup_logging()

    # Run the specified pipeline
    if args.pipeline == 'teams':
        run_teams_pipeline(fetch_new_data=args.fetch)
    elif args.pipeline == 'players':
        run_players_pipeline(
            player_ids=list(dict.fromkeys(args.player_ids)),
            fetch_new_data=args.fetch,
            refresh=args.refresh
        )


if __name__ == '__main__':
    main()