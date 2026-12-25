import argparse

from src.ingest.teams import run_teams_pipeline
from src.ingest.players import run_players_pipeline
from src.ingest.games import run_games_pipeline
from src.ingest.player_game_stats import (
    run_player_game_stats_pipeline, run_season_player_game_stats_pipeline
)
from src.shared.logging_config import setup_logging


def main():
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Run SportsPulse ingestion pipelines'
    )

    parser.add_argument(
        '--pipeline',
        choices=['teams', 'players', 'games', 'player_game_stats'],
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
        help='NBA season type to ingest (default: Regular Season)'
    )

    parser.add_argument(
        '--refresh',
        action='store_true',
        help='Refetch existing cached data (requires --fetch)'
    )

    parser.add_argument(
        '--game-id',
        type=str,
        action='append',
        dest='game_ids',
        metavar='GAME_ID',
        help='Game ID to ingest (repeat for multiple games)'
    )

    parser.add_argument(
        '--batch-size',
        type=int,
        metavar='BATCH_SIZE',
        help='Number of games per batch (default: 25)'
    )

    parser.add_argument(
        '--resume',
        action='store_true',
        help='Skip games with existing player statistics'
    )

    args = parser.parse_args()

    # Shared argument validation
    if args.refresh and not args.fetch:
        parser.error("--refresh requires --fetch")

    if args.player_ids is not None and args.pipeline != 'players':
        parser.error("--player-id is only valid for the 'players' pipeline")

    if args.season is not None and args.pipeline not in ('games', 'player_game_stats'):
        parser.error("--season is only valid for the 'games' pipeline")

    if args.season_type is not None and args.pipeline not in ('games', 'player_game_stats'):
        parser.error("--season-type is only valid for the 'games' pipeline")

    if args.game_ids is not None and args.pipeline != 'player_game_stats':
        parser.error("--game-id is only valid for the 'player_game_stats' pipeline")

    if args.batch_size is not None and args.pipeline != 'player_game_stats':
        parser.error("--batch-size is only valid for the 'player_game_stats' pipeline")

    if args.resume and args.pipeline != 'player_game_stats':
        parser.error("--resume is only valid for the 'player_game_stats' pipeline")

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
    elif args.pipeline == 'player_game_stats':
        if not args.game_ids and not args.season:
            parser.error("Provide either --game-id or --season for the 'player_game_stats' pipeline")

        if args.game_ids and args.season:
            parser.error("Provide either --game-id or --season for the 'player_game_stats' pipeline, not both")

        if args.batch_size is not None:
            if args.batch_size < 1:
                parser.error("--batch-size must be greater than 0")

            if not args.season:
                parser.error("--batch-size is only supported for the 'player_game_stats' pipeline with --season")

        if args.resume and not args.season:
            parser.error("--resume is only supported for the 'player_game_stats' pipeline with --season")

        if args.season_type and not args.season:
            parser.error("--season-type is only supported for the 'player_game_stats' pipeline with --season")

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
    elif args.pipeline == 'player_game_stats':
        if args.game_ids:
            run_player_game_stats_pipeline(
                game_ids=list(dict.fromkeys(args.game_ids)),
                fetch_new_data=args.fetch,
                refresh=args.refresh
            )
        else:
            run_season_player_game_stats_pipeline(
                season=args.season,
                season_type=args.season_type or 'Regular Season',
                batch_size=args.batch_size or 25,
                fetch_new_data=args.fetch,
                refresh=args.refresh,
                resume=args.resume
            )


if __name__ == '__main__':
    main()