from datetime import date
import logging
import re
from collections import defaultdict

from nba_api.stats.endpoints import leaguegamelog

from src.shared.database import get_connection

from src.shared.raw_storage import (save_raw_json, read_raw_json, PROJECT_ROOT)

GAMES_DIR = PROJECT_ROOT / 'data/raw/nba/games'

# Set up logging
logger = logging.getLogger(__name__)


def get_games(season, season_type):
    """
    Retrieve a list of games for a specific season and season type.

    More info: https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/leaguegamelog.md

    :param season: The season to extract games for (e.g., "2026-27")
    :param season_type: The season type (e.g., "Regular Season", "Playoffs")
    :return: Dictionary containing game information of every game in the specified season and season type
    """
    return leaguegamelog.LeagueGameLog(
        league_id="00",
        season=season,
        season_type_all_star=season_type,
        player_or_team_abbreviation="T",
        timeout=30
    ).get_dict()


def get_games_filepath(season, season_type):
    """
    Retrieve the filepath of the games JSON file for a specific season and season type.

    :param season: The season to extract games for (e.g., "2026-27")
    :param season_type: The season type (e.g., "Regular Season", "Playoffs")
    :return: Path object pointing to the games JSON file
    """
    if not _validate_season(season):
        raise ValueError("Invalid season. Must be in YYYY-YY format.")

    if not _validate_season_type(season_type):
        raise ValueError("Invalid season type.")

    filenames = {
        'Regular Season': 'regular_season.json',
        'Playoffs': 'playoffs.json'
    }

    return GAMES_DIR / season / filenames[season_type]


def _validate_season(season):
    """
    Determine if a given string is a valid season format.

    :param season: The season string to validate (e.g., "2026-27")
    :return: True if the season string is valid, False otherwise
    """
    if not isinstance(season, str):
        return False

    start, separator, end = season.partition('-')

    if (
            separator != '-'
            or len(start) != 4
            or len(end) != 2
            or not start.isdigit()
            or not end.isdigit()
    ):
        return False

    return (int(start) + 1) % 100 == int(end) # e.g., '1999-00'


def _validate_season_type(season_type):
    """
    Determine if a given season type is valid.

    :param season_type: The season type to validate (e.g., "Regular Season", "Playoffs")
    :return: True if the season type is valid, False otherwise
    """
    return season_type in ('Regular Season', 'Playoffs')


def extract_games(season, season_type, refresh=False):
    """
    Extract game data from the NBA API and save it to JSON files.

    :param season: The season to extract games for (e.g., "2026-27")
    :param season_type: The season type (e.g., "Regular Season", "Playoffs")
    :param refresh: Whether to refresh existing data (default: False)
    :return: None
    """

    logger.info(f"Starting NBA games extraction for {season} {season_type}")

    # Retrieve the filepath of the games JSON file
    filepath = get_games_filepath(season, season_type)

    # Determine if the file already exists and should be refreshed
    if filepath.exists() and not refresh:
        logger.info(f"Skipping existing games file: {filepath}")
        return

    # Retrieve and save game data
    games = get_games(season, season_type)

    _get_league_game_log(games)

    save_raw_json(games, filepath)

    logger.info(f"Saved NBA games data to: {filepath}")


def _get_league_game_log(gamelog):
    """
    Determine if a given gamelog contains a 'LeagueGameLog' result set.

    :param gamelog: The gamelog to check
    :return: The league game log result set if it exists, otherwise an error will be raised
    """
    league_game_log = next(
        (
            result
            for result in gamelog.get('resultSets', [])
            if result.get('name') == 'LeagueGameLog'
        ),
        None
    )

    if league_game_log is None:
        raise ValueError("LeagueGameLog not found.")

    if not league_game_log.get('headers'):
        raise ValueError("LeagueGameLog contains no headers.")

    if not league_game_log.get('rowSet'):
        raise ValueError("LeagueGameLog contains no rows.")

    return league_game_log


def load_raw_game_data(season, season_type):
    """
    Read the raw game data from the JSON files.

    :param season: The season to load games for (e.g., "2026-27")
    :param season_type: The season type to load games for (e.g., "Regular Season", "Playoffs")
    :return: Dictionary containing game information of every game in the specified season and season type
    """
    filepath = get_games_filepath(season, season_type)
    if not filepath.exists():
        raise FileNotFoundError(
            f"Missing cached games data for {season} {season_type}. "
            f"Run extraction first."
        )

    return read_raw_json(filepath)


def _parse_matchup(team, game_id):
    """
    Parse a team's matchup of a given game.

    :param team: The team to parse the matchup for
    :param game_id: The game ID of the team
    :return A tuple containing the team's abbreviation, venue marker and opponent
    """
    matchup = team['MATCHUP']
    if not isinstance(matchup, str):
        raise ValueError(f"Game {game_id} contains an invalid matchup value.")

    match = re.fullmatch(r'(\w+) (vs\.|@) (\w+)', matchup)
    if not match:
        raise ValueError(f"Game {game_id} has an invalid matchup: {matchup}")

    abbreviation, marker, opponent = match.groups()
    if 'TEAM_ABBREVIATION' in team and team['TEAM_ABBREVIATION'] != abbreviation:
        raise ValueError(f"Game {game_id} has a matchup inconsistent with the team.")
    return abbreviation, marker, opponent


def transform_games(gamelog, season, season_type):
    """
    Combine and validate game information.

    :param gamelog: Dictionary containing game information of every game in the specified season and season type
    :param season: The season to load games for (e.g., "2026-27")
    :param season_type: The season type to load games for (e.g., "Regular Season", "Playoffs")
    :return: List of dictionaries containing game information
    """

    # Get the 'LeagueGameLog' result set and determine if it has the expected structure
    league_game_log = _get_league_game_log(gamelog)

    headers = league_game_log['headers']
    required_headers = {
        'GAME_ID', 'GAME_DATE', 'SEASON_ID', 'TEAM_ID', 'MATCHUP', 'PTS'
    }
    missing_headers = required_headers - set(headers)
    if missing_headers:
        raise ValueError(
            f"LeagueGameLog is missing required headers: "
            f"{sorted(missing_headers)}"
        )

    row_set = league_game_log['rowSet']

    # Convert each row in rowset into a dict
    rows = [
        dict(zip(headers, row, strict=True)) # e.g., [{'SEASON_ID': '22024', 'GAME_ID': '0024000061'}, ...]
        for row in row_set
    ]

    # Group rows by game ID
    expected_season_id = _get_expected_season_id(season, season_type)
    games_by_id = defaultdict(list)
    for row in rows:
        game_id = row['GAME_ID']
        if (
            not isinstance(game_id, str)
            or len(game_id) != 10
            or not game_id.isdigit()
            or not game_id.startswith('00')
        ):
            raise ValueError(f"Invalid game ID: {game_id}")

        # Validate season ID
        if row['SEASON_ID'] != expected_season_id:
            raise ValueError(
                f"Season ID mismatch for game {game_id}: "
                f"expected {expected_season_id}, "
                f"received {row['SEASON_ID']}"
            )

        games_by_id[game_id].append(row) # e.g., {'0022400061': [{Team 1}, {Team 2}], ...}


    # Initialize transformed_games list and iterate over each game
    transformed_games = []
    for game_id, teams in games_by_id.items():
        # Check if the game has exactly 2 teams
        if len(teams) != 2:
            raise ValueError(f"Game {game_id} has {len(teams)} teams, expected 2.")

        # Validate the data structure of each team
        team1, team2 = teams

        # Validate team IDs
        team1_id, team2_id = team1['TEAM_ID'], team2['TEAM_ID']
        if (
            type(team1_id) is not int
            or type(team2_id) is not int
            or team1_id <= 0
            or team2_id <= 0
            or team1_id == team2_id
        ):
            raise ValueError(
                f"Game {game_id} has invalid team IDs: "
                f"{team1_id}, {team2_id}"
            )

        first, first_marker, first_opponent = _parse_matchup(team1, game_id)
        second, second_marker, second_opponent = _parse_matchup(team2, game_id)
        if first != second_opponent or second != first_opponent or first == second:
            raise ValueError(f"Game {game_id} has non-reciprocal matchups.")

        is_neutral_site = first_marker == second_marker == '@'
        if is_neutral_site:
            # Both teams are listed away. Use stable storage slots across reruns.
            home_team, away_team = (team1, team2) if team1_id < team2_id else (team2, team1)
            logger.info("Treating game %s as neutral based on both matchups", game_id)
        elif first_marker == second_marker:
            raise ValueError(f"Game {game_id} has two home matchups.")
        elif first_marker == 'vs.':
            home_team, away_team = team1, team2
        else:
            home_team, away_team = team2, team1

        home_team_id, away_team_id = home_team['TEAM_ID'], away_team['TEAM_ID']

        # Validate game date
        home_team_game_date, away_team_game_date = home_team['GAME_DATE'], away_team['GAME_DATE']
        if home_team_game_date != away_team_game_date:
            raise ValueError(f"Game dates for teams in game ID {game_id} are different.")

        try:
            game_date = date.fromisoformat(home_team_game_date)
        except (ValueError, TypeError) as e:
            raise ValueError(
                f"Game {game_id} has an invalid game date: "
                f"{home_team_game_date}"
            ) from e

        # Validate scores
        home_team_score, away_team_score = home_team['PTS'], away_team['PTS']
        if (
            type(home_team_score) is not int
            or type(away_team_score) is not int
            or home_team_score < 0
            or away_team_score < 0
            or home_team_score == away_team_score
        ):
            raise ValueError(
                f"Game {game_id} has invalid scores: "
                f"{home_team_score}, {away_team_score}"
            )

        # Create database-ready record
        transformed_game = {
            'game_id': game_id,
            'game_date': game_date,
            'season': season,
            'season_type': season_type,
            'home_team_id': home_team_id,
            'away_team_id': away_team_id,
            'home_score': home_team_score,
            'away_score': away_team_score,
            'is_neutral_site': is_neutral_site,
        }

        transformed_games.append(transformed_game)

    return transformed_games


def _get_expected_season_id(season, season_type):
    """
    Generate the expected NBA season ID for a given season and season type.

    :param season: The season to generate the season ID for (e.g., "2026-27")
    :param season_type: The season type to generate the season ID for (e.g., "Regular Season", "Playoffs")
    :return: The expected NBA season ID as a string
    """

    if not _validate_season(season) or not _validate_season_type(season_type):
        raise ValueError("Invalid season or season type.")

    prefixes = {
        'Regular Season': '2',
        'Playoffs': '4'
    }

    start_year = season.partition('-')[0]

    return prefixes[season_type] + start_year


def load_games(transformed_games, conn=None):
    """
    Insert or update NBA games in the database.

    :param transformed_games: List of transformed game dictionaries
    :param conn: Optional database connection object
    :return: None
    """

    # Build query to insert or update NBA games
    query = """
            INSERT INTO games (
                game_id,
                game_date,
                season,
                season_type,
                home_team_id,
                away_team_id,
                home_score,
                away_score,
                is_neutral_site
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (game_id)
            DO UPDATE SET
                game_date = EXCLUDED.game_date,
                season = EXCLUDED.season,
                season_type = EXCLUDED.season_type,
                home_team_id = EXCLUDED.home_team_id,
                away_team_id = EXCLUDED.away_team_id,
                home_score = EXCLUDED.home_score,
                away_score = EXCLUDED.away_score,
                is_neutral_site = EXCLUDED.is_neutral_site;
    """

    # Create a list of tuples containing our parameters
    query_params = [
        (
            game['game_id'],
            game['game_date'],
            game['season'],
            game['season_type'],
            game['home_team_id'],
            game['away_team_id'],
            game['home_score'],
            game['away_score'],
            game['is_neutral_site']
        )
        for game in transformed_games
    ]

    # Insert or update NBA games in the database
    if conn is None:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(query, query_params)
    else:
        with conn.cursor() as cursor:
            cursor.executemany(query, query_params)


def run_games_pipeline(
        season,
        season_type="Regular Season",
        fetch_new_data=False,
        refresh=False
):
    """
    Run the complete game processing pipeline.

    :param season: The season to process
    :param season_type: The season type to process (default: "Regular Season")
    :param fetch_new_data: Whether to fetch new data from the API (default: False)
    :param refresh: Whether to refresh existing data (default: False)
    :return: None
    """

    logger.info(f"Starting NBA games pipeline for {season} {season_type}")

    if refresh and not fetch_new_data:
        raise ValueError("refresh=True requires fetch_new_data=True")

    if fetch_new_data:
        extract_games(season, season_type, refresh=refresh)

    games = load_raw_game_data(season, season_type)

    logger.info(f"Loaded raw data for {season} {season_type}")

    transformed_games = transform_games(
        games,
        season,
        season_type
    )

    logger.info(
        "Transformed %d games",
        len(transformed_games)
    )

    try:
        load_games(transformed_games)
    except Exception:
        logger.exception("Failed to load NBA games into the database.")
        raise

    logger.info("NBA games pipeline completed successfully.")

if __name__ == '__main__':
    response = leaguegamelog.LeagueGameLog(
        league_id="00",
        season="2024-25",
        season_type_all_star="Regular Season",
        player_or_team_abbreviation="T",
        timeout=30
    ).get_dict()

    print(response)
    print(response.keys())
    print(response["resultSets"][0]["headers"])
    print(response["resultSets"][0]["rowSet"][:2])
