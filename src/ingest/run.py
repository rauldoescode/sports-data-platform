import argparse

from src.ingest.teams import run_teams_pipeline
from src.ingest.players import run_players_pipeline
from src.ingest.games import run_games_pipeline
from src.shared.logging_config import setup_logging


def main():
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Run SportsPulse ingestion pipelines'
    )

    parser.add_argument(
        '--pipeline',
        choices=['teams', 'players', 'games'],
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
        '--season',
        type=str,
        metavar='YYYY-YY',
        help='NBA season to ingest (e.g., "2024-25")'
    )

    parser.add_argument(
        '--season-type',
        choices=['Regular Season', 'Playoffs'],
        default='Regular Season',
        help='NBA season type to ingest (default: Regular Season)'
    )

    parser.add_argument(
        '--refresh',
        action='store_true',
        help='Refetch existing cached data (requires --fetch)'
    )

    args = parser.parse_args()

    # Shared argument validation
    if args.refresh and not args.fetch:
        parser.error("--refresh requires --fetch")

    if args.player_ids is not None and args.pipeline != 'players':
        parser.error("--player-id is only valid for the 'players' pipeline")

    if args.season is not None and args.pipeline != 'games':
        parser.error("--season is only valid for the 'games' pipeline")

    if args.season_type is not None and args.pipeline != 'games':
        parser.error("--season-type is only valid for the 'games' pipeline")

    # Pipeline-specific argument validation
    if args.pipeline == 'teams':
        if args.refresh:
            parser.error("--refresh is only supported for the 'players' pipeline")
    elif args.pipeline == 'players':
        if not args.player_ids:
            parser.error("At least one --player-id is required")
    elif args.pipeline == 'games':
        if not args.season:
            parser.error("--season is required for the 'games' pipeline")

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
    elif args.pipeline == 'games':
        run_games_pipeline(
            season=args.season,
            season_type=args.season_type or 'Regular Season',
            fetch_new_data=args.fetch,
            refresh=args.refresh
        )


if __name__ == '__main__':
    main()