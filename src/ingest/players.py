from datetime import datetime as dt
import logging
import time

from nba_api.stats.static import players
from nba_api.stats.endpoints import commonplayerinfo

from src.shared.database import get_connection

from src.shared.raw_storage import (save_raw_json, read_raw_json, PROJECT_ROOT)

STATIC_PLAYERS_PATH = 'data/raw/nba/players/players_static.json'
PLAYER_DETAILS_DIR = PROJECT_ROOT / 'data/raw/nba/player_details'

# Set up logging
logger = logging.getLogger(__name__)


def get_players():
    """
    Retrieve a list of all players in the NBA.

    More info: https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/static/players.md

    :return: List of dictionaries containing player information
    """
    return players.get_players()


def get_player_details(player_id):
    """
    Retrieve details about a specific player.

    More info: https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/commonplayerinfo.md

    :param player_id: ID of the player to retrieve details for
    :return: Dictionary containing player details
    """
    return commonplayerinfo.CommonPlayerInfo(player_id=player_id, timeout=30).get_dict()


def _player_details_path(player_id):
    """
    Retrieve the filepath for a specific player's details.

    :param player_id: ID of the player to retrieve details for
    :return: Path object pointing to the player details JSON file
    """
    if type(player_id) is not int or player_id <= 0:
        raise ValueError(f"Invalid player ID: {player_id!r}")
    return PLAYER_DETAILS_DIR / f"{player_id}.json"


def extract_players(player_ids, refresh=False):
    """
    Extract player data from the NBA API and save it to JSON files.

    :param player_ids: List of player IDs to extract
    :param refresh: Whether to refresh existing data (default: False)
    :return: None
    """

    logger.info("Starting NBA players extraction")

    # Remove duplicate requested IDs without changing their order
    selected_ids = list(dict.fromkeys(player_ids))

    if not selected_ids:
        raise ValueError("No player IDs were provided.")

    # Retrieve and preserve the complete static player list
    nba_players = get_players()

    if not nba_players:
        raise ValueError("NBA static players data is empty.")

    save_raw_json(nba_players, STATIC_PLAYERS_PATH)

    # The bundled list can lag behind box scores for newly rostered players
    static_ids = {player["id"] for player in nba_players}
    missing_ids = set(selected_ids) - static_ids
    if missing_ids:
        logger.info("Verifying IDs absent from static list via CommonPlayerInfo: %s",
                    sorted(missing_ids))

    fetched_count = 0

    for index, player_id in enumerate(selected_ids, start=1):
        filepath = _player_details_path(player_id)

        # Reuse saved data unless explicitly refreshing
        if filepath.exists() and not refresh:
            logger.info("Skipping cached player %s", player_id)
            continue

        try:
            # Delay only between actual API requests
            if fetched_count > 0:
                time.sleep(1)

            details = get_player_details(player_id)
            _common_player_info(player_id, details) # Avoid caching an empty or unrelated response under this ID
            save_raw_json(details, filepath)

            fetched_count += 1

            logger.info(
                "Saved player %s (%d/%d)",
                player_id,
                index,
                len(selected_ids)
            )

        except Exception:
            logger.exception(
                "Failed to extract player %s",
                player_id
            )
            raise

    logger.info(
        "NBA players extraction completed: %d fetched",
        fetched_count
    )


def load_raw_player_data(player_ids):
    """
    Read the raw player data from the JSON files.

    :param player_ids: List of player IDs to load
    :return: Tuple containing static records (ID only for unlisted players) and a
             dictionary mapping player IDs to their details
    """

    # Load the complete static player list
    static_players = read_raw_json(STATIC_PLAYERS_PATH)

    # Build lookup for efficient player selection
    static_by_id = {
        player["id"]: player
        for player in static_players
    }

    selected_players = []
    player_details = {}

    for player_id in dict.fromkeys(player_ids):
        filepath = _player_details_path(player_id)

        if not filepath.exists():
            raise FileNotFoundError(
                f"Missing cached details for player {player_id}. "
                f"Run extraction first."
            )

        # Transformation checks the requested ID against the cached PERSON_ID
        selected_players.append(static_by_id.get(player_id, {"id": player_id}))
        player_details[player_id] = read_raw_json(filepath)

    return selected_players, player_details


def _common_player_info(player_id, details):
    """
    Validate the NBA identity before caching a response or using a cached one.

    :param player_id: ID of the player to validate
    :param details: Response from the CommonPlayerInfo endpoint
    :return A dictionary containing the player's first and last name
    """
    results = details.get("resultSets") if isinstance(details, dict) else None
    if not isinstance(results, list):
        raise ValueError(f"Invalid resultSets for player ID: {player_id}")

    info = next(
        (result for result in results if isinstance(result, dict)
         and result.get("name") == "CommonPlayerInfo"),
        None
    )
    if info is None:
        raise ValueError(f"CommonPlayerInfo not found for player ID: {player_id}")

    rows = info.get("rowSet")
    headers = info.get("headers")
    if not rows:
        raise ValueError(f"CommonPlayerInfo contains no rows for player ID: {player_id}")

    if (not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], list)
            or not isinstance(headers, list) or len(headers) != len(rows[0])
            or not all(isinstance(key, str) for key in headers)
            or len(set(headers)) != len(headers)):
        raise ValueError(f"Malformed CommonPlayerInfo for player ID: {player_id}")

    player_info = dict(zip(headers, rows[0], strict=True))
    actual_id = player_info.get("PERSON_ID")
    if type(actual_id) is not int or actual_id != player_id:
        raise ValueError(f"Player ID mismatch: expected {player_id}, received {actual_id}")

    for field in ("FIRST_NAME", "LAST_NAME"):
        if not isinstance(player_info.get(field), str) or not player_info[field].strip():
            raise ValueError(f"Missing {field} for player ID: {player_id}")
    return player_info


def transform_players(static_players, player_details):
    """
    Combine and validate player information.

    :param static_players: List of player dictionaries
    :param player_details: Dictionary mapping player IDs to their CommonPlayerInfo responses
    :return: List of transformed player dictionaries
    """

    # Initialize transformed players list and iterate over each player
    transformed_players = []
    seen_ids = set()
    for player in static_players:
        # Get player ID and corresponding CommonPlayerInfo response
        player_id = player['id']
        if player_id in seen_ids:
            raise ValueError(f"Duplicate player ID detected: {player_id}")

        seen_ids.add(player_id)
        player_info = _common_player_info(player_id, player_details[player_id])

        # Parse birthdate
        birthdate = player_info.get('BIRTHDATE')
        if birthdate is None or str(birthdate).strip() in ('', '0'):
            birthdate = None
        else:
            birthdate = dt.fromisoformat(player_info['BIRTHDATE']).date()

        # Parse country
        country = player_info.get('COUNTRY')
        if country is None or str(country).strip() in ('', '0'):
            country = None

        # Parse school
        school = player_info.get('SCHOOL')
        if school is None or str(school).strip() in ('', '0'):
            school = None

        # Parse height
        height = player_info.get('HEIGHT')
        if height is None or str(height).strip() in ('', '0'):
            height = None

        # Parse weight
        weight = player_info.get('WEIGHT')
        if weight is None or str(weight).strip() in ('', '0'):
            weight = None
        else:
            weight = int(weight)

        # Parse position
        position = player_info.get('POSITION')
        if position is None or str(position).strip() in ('', '0'):
            position = None

        # Parse draft fields
        draft_year = parse_optional_int(player_info.get('DRAFT_YEAR'))
        draft_round = parse_optional_int(player_info.get('DRAFT_ROUND'))
        draft_pick = parse_optional_int(player_info.get('DRAFT_NUMBER'))

        # Create database-ready record
        transformed_player = {
            'player_id': player_id,
            'first_name': player_info['FIRST_NAME'],
            'last_name': player_info['LAST_NAME'],
            'birthdate': birthdate,
            'country': country,
            'school': school,
            'height': height,
            'weight': weight,
            'position': position,
            'draft_year': draft_year,
            'draft_round': draft_round,
            'draft_pick': draft_pick
        }

        transformed_players.append(transformed_player)

    return transformed_players


def parse_optional_int(value):
    """
    Parse an optional integer value.

    :param value: Value to parse
    :return: Parsed integer value, or None if the value is empty or 'Undrafted'
    """
    if value is None or str(value).strip().lower() in (
            '', '0', 'undrafted'
    ):
        return None

    return int(value)


def load_players(transformed_players, conn=None):
    """
    Insert or update NBA players in the database.

    :param transformed_players: List of transformed player dictionaries
    :param conn: Optional database connection object
    :return: None
    """

    # Build query to insert or update NBA players
    query = """
        INSERT INTO players (
            player_id,
            first_name,
            last_name,
            birthdate,
            country,
            school,
            height,
            weight,
            position,
            draft_year,
            draft_round,
            draft_pick
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (player_id)
        DO UPDATE SET
            first_name = EXCLUDED.first_name,
            last_name = EXCLUDED.last_name,
            birthdate = EXCLUDED.birthdate,
            country = EXCLUDED.country,
            school = EXCLUDED.school,
            height = EXCLUDED.height,
            weight = EXCLUDED.weight,
            position = EXCLUDED.position,
            draft_year = EXCLUDED.draft_year,
            draft_round = EXCLUDED.draft_round,
            draft_pick = EXCLUDED.draft_pick;
    """

    # Create a list of tuples containing our parameters
    query_params = [
        (
            player['player_id'],
            player['first_name'],
            player['last_name'],
            player['birthdate'],
            player['country'],
            player['school'],
            player['height'],
            player['weight'],
            player['position'],
            player['draft_year'],
            player['draft_round'],
            player['draft_pick']
        )
        for player in transformed_players
    ]

    # Insert or update NBA players in the database
    if conn is None:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(query, query_params)
    else:
        with conn.cursor() as cursor:
            cursor.executemany(query, query_params)


def run_players_pipeline(player_ids, fetch_new_data=False, refresh=False):
    """
    Run the complete player processing pipeline.

    :param player_ids: List of player IDs to process
    :param fetch_new_data: Whether to fetch new data from the API (default: False)
    :param refresh: Whether to refresh existing data (default: False)
    :return: None
    """

    logger.info("Starting NBA players pipeline")

    if refresh and not fetch_new_data:
        raise ValueError("refresh=True requires fetch_new_data=True")

    if fetch_new_data:
        extract_players(player_ids, refresh=refresh)

    static_players, player_details = load_raw_player_data(player_ids)

    logger.info(
        "Loaded raw data for %d players",
        len(static_players)
    )

    transformed_players = transform_players(
        static_players,
        player_details
    )

    logger.info(
        "Transformed %d players",
        len(transformed_players)
    )

    try:
        load_players(transformed_players)
    except Exception:
        logger.exception(
            "Failed to load NBA players into the database."
        )
        raise

    logger.info("NBA players pipeline completed successfully.")
