import logging
import time

from pathlib import Path

from nba_api.stats.static import teams
from nba_api.stats.endpoints import teamdetails

from src.shared.database import get_connection

from src.shared.raw_storage import (save_raw_json, read_raw_json)

# Set up logging
logger = logging.getLogger(__name__)

def get_teams():
    """
    Retrieve a list of all teams in the NBA.

    More info: https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/static/teams.md

    :return: List of dictionaries containing team information
    """
    return teams.get_teams()

def get_team_details(team_id):
    """
    Retrieve details about a specific team.

    More info: https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/teamdetails.md

    :param team_id: ID of the team to retrieve details for
    :return: Dictionary containing team details
    """
    return teamdetails.TeamDetails(team_id=team_id, timeout=30).get_dict()

def extract_teams():
    """Extract team data from the NBA API and save it to JSON files."""

    logger.info("Starting NBA teams extraction")

    nba_teams = get_teams()
    if not nba_teams:
        raise ValueError("NBA static teams data is empty.")

    # Save the list of teams to a JSON file
    save_raw_json(nba_teams, 'data/raw/nba/teams/teams_static.json')

    # Iterate over each team and get details, then save the details to a JSON file
    for index, team in enumerate(nba_teams, start=1):
        team_id = team['id']

        try:
            details = get_team_details(team_id)

            save_raw_json(
                details,
                f'data/raw/nba/team_details/{team_id}.json'
            )

            logger.info(
                "Saved team %s (%d/%d)",
                team_id,
                index,
                len(nba_teams)
            )

        except Exception:
            logger.exception(
                "Failed to extract team %s",
                team_id
            )
            raise

        # Avoid sending requests too rapidly
        if index < len(nba_teams):
            time.sleep(1)

    logger.info("NBA teams extraction completed")

def load_raw_team_data():
    """
    Read the raw team data from the JSON files.

    :return: Tuple containing the static teams list and a dictionary mapping team IDs to their details
    """

    # Read the static teams JSON file
    static_teams = read_raw_json('data/raw/nba/teams/teams_static.json')

    # Read the team details JSON files
    team_details = {}
    for team in static_teams:
        team_id = team['id']
        team_details[team_id] = read_raw_json(f'data/raw/nba/team_details/{team_id}.json')

    return static_teams, team_details

def transform_teams(static_teams, team_details):
    """
    Combine and validate team information.

    :param static_teams: List of team dictionaries
    :param team_details: Dictionary mapping team IDs to their TeamDetails responses
    :return: List of transformed team dictionaries
    """

    # Initialize transformed teams list and iterate over each team
    transformed_teams = []
    seen_ids = set()
    for team in static_teams:
        # Get team ID and corresponding TeamDetails response
        team_id = team['id']
        if team_id in seen_ids:
            raise ValueError(f"Duplicate team ID detected: {team_id}")

        seen_ids.add(team_id)
        details = team_details[team_id]

        # Find team background dict in 'resultSets'
        team_background = next(result for result in details['resultSets']
                               if result['name'] == 'TeamBackground')
        if not team_background:
            raise ValueError(f"TeamBackground not found for team ID: {team_id}")

        # Zip headers and values of team background dict, then convert to dict
        team_info = dict(
            zip(team_background['headers'], team_background['rowSet'][0])
        )

        # Verify that the static team ID matches the team ID from team details
        if team_info['TEAM_ID'] != team_id:
            raise ValueError(
                f"Team ID mismatch: expected {team_id}, "
                f"received {team_info['TEAM_ID']}"
            )

        # Clean arena value
        arena = team_info.get('ARENA')

        if arena is None or str(arena).strip() in ('', '0'):
            arena = None
        else:
            arena = str(arena).strip()

        # Create database-ready record
        transformed_team = {
            'team_id': team_id,
            'name': team['full_name'],
            'abbreviation': team['abbreviation'],
            'city': team['city'],
            'year_founded': team['year_founded'],
            'arena': arena
        }

        transformed_teams.append(transformed_team)

    return transformed_teams

def load_teams(transformed_teams, conn=None):
    """
    Insert or update NBA teams in the database.

    :param transformed_teams: List of transformed team dictionaries
    :param conn: Optional database connection object
    :return: None
    """

    # Build query to insert or update NBA teams
    query = """
        INSERT INTO teams (
            team_id,
            name,
            abbreviation,
            city,
            year_founded,
            arena
        )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (team_id)
            DO UPDATE SET
                name = EXCLUDED.name,
                abbreviation = EXCLUDED.abbreviation,
                city = EXCLUDED.city,
                year_founded = EXCLUDED.year_founded,
                arena = EXCLUDED.arena;
    """

    # Create a list of tuples containing (team_id, name, abbreviation, city, year_founded, arena)
    query_params = [
        (
            team['team_id'],
            team['name'],
            team['abbreviation'],
            team['city'],
            team['year_founded'],
            team['arena']
        )
        for team in transformed_teams
    ]

    # Insert or update NBA teams in the database
    if conn is None:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(query, query_params)
    else:
        # Use the provided connection
        with conn.cursor() as cursor:
            cursor.executemany(query, query_params)

def run_teams_pipeline(fetch_new_data=False):
    """
    Run the complete team processing pipeline.

    :param fetch_new_data: Whether to fetch new data from the API (default: False)
    :return: None
    """
    logger.info("Starting NBA teams pipeline")

    # Only fetch from API when requested
    if fetch_new_data:
        extract_teams()
        logger.info("Fetched new data for NBA teams")

    # Read previously saved data
    static_teams, team_details = load_raw_team_data()

    logger.info("Loaded raw data for %d teams", len(static_teams))

    # Transform
    transformed_teams = transform_teams(static_teams, team_details)

    logger.info("Transformed %d teams", len(transformed_teams))

    # Load
    try:
        load_teams(transformed_teams)
    except Exception:
        logger.exception("Failed to load NBA teams into the database.")
        raise

    logger.info("NBA teams pipeline completed successfully.")
