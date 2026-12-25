import logging
import re
import time
from itertools import batched

from nba_api.stats.endpoints import boxscoretraditionalv3

from src.shared.database import get_connection

from src.shared.raw_storage import (save_raw_json, read_raw_json, PROJECT_ROOT)

from src.ingest.players import run_players_pipeline

from src.ingest.games import _validate_season, _validate_season_type

GAME_STATS_DIR = PROJECT_ROOT / 'data/raw/nba/player_game_stats'

# Set up logging
logger = logging.getLogger(__name__)


def get_player_game_stats(game_id):
    """
    Retrieve box score stats for a specific game.

    More info: https://github.com/swar/nba_api/blob/master/docs/nba_api/stats/endpoints/boxscoretraditionalv3.md

    :param game_id: Game ID to retrieve stats for
    :return: Dictionary containing box score stats
    """
    return boxscoretraditionalv3.BoxScoreTraditionalV3(
        game_id=game_id,
        timeout=30
    ).get_dict()


def get_player_game_stats_filepath(game_id):
    """
    Retrieve the filepath for a specific game's box score stats.

    :param game_id: Game ID to retrieve stats for
    :return: Path object pointing to the box score stats JSON file
    """
    if not _validate_game_id(game_id):
        raise ValueError(f"Invalid game ID: {game_id}")
    return GAME_STATS_DIR / f"{game_id}.json"


def _validate_game_id(game_id):
    """
    Determine if a given game ID is valid.

    :param game_id: Game ID to validate
    :return: True if the game ID is valid, False otherwise
    """
    if (
        not isinstance(game_id, str)
        or len(game_id) != 10
        or not game_id.isascii()
        or not game_id.isdigit()
        or not game_id.startswith('00')
    ):
        return False
    return True


def extract_player_game_stats(game_ids, refresh=False):
    """
    Extract box score stats from the NBA API and save them to JSON files.

    :param game_ids: List of game IDs to extract
    :param refresh: Whether to refresh existing data (default: False)
    :return: None
    """

    logger.info("Starting NBA player game stats extraction")

    # Remove duplicate requested IDs without changing their order
    selected_ids = list(dict.fromkeys(game_ids))
    if not selected_ids:
        raise ValueError("No game IDs were provided.")

    fetched_count = 0
    for index, game_id in enumerate(selected_ids, start=1):
        filepath = get_player_game_stats_filepath(game_id)

        # Reuse saved data unless explicitly refreshing
        if filepath.exists() and not refresh:
            logger.info("Skipping cached player game stats for %s", game_id)
            continue

        try:
            # Delay only between actual API requests
            if fetched_count > 0:
                time.sleep(1)

            stats = get_player_game_stats(game_id)
            save_raw_json(stats, filepath)
            fetched_count += 1

            logger.info(
                "Saved raw box score for game ID %s (%d/%d)",
                game_id,
                index,
                len(selected_ids)
            )
        except Exception:
            logger.exception("Failed to extract player game stats for %s", game_id)
            raise


def load_raw_player_game_data(game_ids):
    """
    Read the raw box score stats data from the JSON files.

    :param game_ids: List of game IDs to load
    :return: List of dictionaries containing box score stats
    """
    boxscores = []
    for game_id in game_ids:
        filepath = get_player_game_stats_filepath(game_id)
        try:
            data = read_raw_json(filepath)
        except FileNotFoundError as exc:
            raise FileNotFoundError(
                f"Missing cached player game stats for {game_id}. Run extraction first."
            ) from exc
        except ValueError as exc:
            raise ValueError(f"Invalid JSON in {filepath}: {exc}") from exc

        boxscore = data.get("boxScoreTraditional") if isinstance(data, dict) else None
        if not isinstance(boxscore, dict) or not boxscore.get("gameId"):
            raise ValueError(f"Missing boxScoreTraditional.gameId in {filepath}")

        if boxscore["gameId"] != game_id:
            raise ValueError(
                f"Game ID mismatch in {filepath}: expected {game_id}, "
                f"found {boxscore['gameId']!r}"
            )

        boxscores.append(data)
    return boxscores


# Only these counting stats are stored and summed. Percentages and +/- differ.
STAT_FIELDS = {
    "points": "points",
    "assists": "assists",
    "off_rebounds": "reboundsOffensive",
    "def_rebounds": "reboundsDefensive",
    "steals": "steals",
    "blocks": "blocks",
    "turnovers": "turnovers",
    "personal_fouls": "foulsPersonal",
    "field_goals_made": "fieldGoalsMade",
    "field_goals_attempted": "fieldGoalsAttempted",
    "three_pointers_made": "threePointersMade",
    "three_pointers_attempted": "threePointersAttempted",
    "free_throws_made": "freeThrowsMade",
    "free_throws_attempted": "freeThrowsAttempted",
}


def transform_player_game_stats(boxscores):
    """
    Return one database-ready row per player per game from full V3 box scores.

    :param boxscores: List of dictionaries containing box score stats
    :return: List of dictionaries containing transformed player game stats
    """
    if not isinstance(boxscores, list) or not boxscores:
        raise ValueError("Expected a nonempty list of box scores.")

    transformed_stats = []
    seen_games = set()
    for response in boxscores:
        game = response.get("boxScoreTraditional") if isinstance(response, dict) else None
        if not isinstance(game, dict) or not _validate_game_id(game.get("gameId")):
            raise ValueError("Expected boxScoreTraditional with a valid game ID.")

        game_id = game["gameId"]
        if game_id in seen_games:
            raise ValueError(f"Duplicate game ID: {game_id}")
        seen_games.add(game_id)
        if not _validate_team_ids(game.get("homeTeamId"), game.get("awayTeamId")):
            raise ValueError(f"Invalid team IDs for game {game_id}")

        # The primary key spans both rosters. A player may change teams between games.
        seen_players = set()
        for side in ("homeTeam", "awayTeam"):
            team = game.get(side)
            team_id = game[f"{side}Id"]
            context = f"Game {game_id}, {side} {team_id}"
            if (not isinstance(team, dict) or type(team.get("teamId")) is not int
                    or team["teamId"] != team_id):
                raise ValueError(f"{context}: missing team or mismatched teamId")

            players = team.get("players")
            if not isinstance(players, list) or not players:
                raise ValueError(f"{context}: expected a nonempty players list")

            rows = []
            for player in players:
                player_id = player.get("personId") if isinstance(player, dict) else None
                if type(player_id) is not int or player_id <= 0:
                    raise ValueError(f"{context}: invalid personId {player_id!r}")
                if player_id in seen_players:
                    raise ValueError(f"{context}: duplicate player ID {player_id}")
                seen_players.add(player_id)
                rows.append(_player_row(game_id, team_id, player))

            _reconcile_team(rows, team.get("statistics"), context)
            transformed_stats.extend(rows)

    return transformed_stats


def _player_row(game_id, team_id, player):
    """
    Validate and transform a player's box score into a database record.

    :param game_id: Game ID from the box score
    :param team_id: ID of the player's team for this game
    :param player: Dictionary containing the player's raw box score data
    :return: Dictionary containing player game stats with None for unplayed statistics
    """
    player_id = player["personId"]
    context = f"Game {game_id}, team {team_id}, player {player_id}"
    stats = player.get("statistics")
    if not isinstance(stats, dict) or not isinstance(stats.get("minutes"), str):
        raise ValueError(f"{context}: expected statistics with minutes")

    comment = player.get("comment")
    if comment is not None:
        if not isinstance(comment, str):
            raise ValueError(f"{context}: invalid comment")
        comment = comment.strip() or None

    # An explicit 0:00 is a recorded appearance. Empty minutes require a reason.
    minutes = stats["minutes"]
    played = minutes != ""
    if not played and not comment:
        raise ValueError(f"{context}: empty minutes without a nonparticipation reason")
    if played and comment and comment.upper().startswith(("DNP", "DND", "NWT", "INACTIVE")):
        raise ValueError(f"{context}: nonparticipation comment conflicts with minutes")

    row = {
        "game_id": game_id,
        "team_id": team_id,
        "player_id": player_id,
        "played": played,
        "comment": comment,
        "minutes_seconds": _parse_minutes(minutes, context) if played else None,
    }
    for column, field in STAT_FIELDS.items():
        value = stats.get(field)
        if played:
            row[column] = _count(value, field, context)
        else:
            if value is not None and (type(value) not in (int, float) or value != 0):
                raise ValueError(f"{context}: unexpected {field} for a nonparticipant")
            row[column] = None

    if played:
        _validate_shooting(row, context)
    return row


def _parse_minutes(minutes, context):
    """
    Convert playing time from minutes and seconds to total seconds.

    :param minutes: Playing time in M:SS format (e.g., "30:50")
    :param context: Game, team or player details to include in error messages
    :return: Total playing time in seconds
    """
    # NBA box scores sometimes report M:60. Converting to total seconds carries the minute.
    if not isinstance(minutes, str) or not re.fullmatch(r"[0-9]+:(?:[0-5][0-9]|60)", minutes):
        raise ValueError(f"{context}: invalid minutes {minutes!r}, expected M:SS")
    whole_minutes, seconds = minutes.split(":")
    return int(whole_minutes) * 60 + int(seconds)


def _count(value, field, context):
    """
    Validate that a counting statistic is a nonnegative integer.

    :param value: Statistic value to validate
    :param field: Name of the statistic in the raw box score
    :param context: Game, team or player details to include in error messages
    :return: Validated integer value
    """
    if type(value) is not int or value < 0:
        raise ValueError(f"{context}: expected nonnegative integer {field}, got {value!r}")
    return value


def _validate_shooting(row, context):
    """
    Check that a player's made shots, attempts, and points are consistent.

    :param row: Dictionary containing the player's transformed game stats
    :param context: Game, team, and player details to include in error messages
    :return: None
    :raises ValueError: If shooting statistics or points are inconsistent
    """
    for shot in ("field_goals", "three_pointers", "free_throws"):
        if row[f"{shot}_made"] > row[f"{shot}_attempted"]:
            raise ValueError(f"{context}: {shot} made exceeds attempts")

    twos_made = row["field_goals_made"] - row["three_pointers_made"]
    twos_attempted = row["field_goals_attempted"] - row["three_pointers_attempted"]
    if not 0 <= twos_made <= twos_attempted:
        raise ValueError(f"{context}: inconsistent field goals and three-pointers")

    points = 2 * row["field_goals_made"] + row["three_pointers_made"] + row["free_throws_made"]
    if row["points"] != points:
        raise ValueError(f"{context}: points disagree with shooting totals")


def _reconcile_team(rows, totals, context):
    """
    Compare participating players' combined stats with the reported team totals.

    Allow one second per participating player for rounding when comparing minutes.

    :param rows: List of transformed player records for one team in one game
    :param totals: Dictionary containing the team's raw box score statistics
    :param context: Game and team details to include in error messages
    :return: None
    :raises ValueError: If team totals are invalid or disagree with player stats
    """
    if not isinstance(totals, dict):
        raise ValueError(f"{context}: missing team statistics")
    active = [row for row in rows if row["played"]]
    if not active:
        raise ValueError(f"{context}: no players with recorded minutes")

    for column, field in STAT_FIELDS.items():
        expected = _count(totals.get(field), field, context)
        actual = sum(row[column] for row in active)
        if actual != expected:
            raise ValueError(f"{context}: {field} mismatch, players={actual}, team={expected}")

    # Allow one second per appearance for independently rounded player times.
    if "minutes" in totals:
        expected = _parse_minutes(totals["minutes"], context)
        actual = sum(row["minutes_seconds"] for row in active)
        if abs(actual - expected) > len(active):
            raise ValueError(f"{context}: seconds mismatch, players={actual}, team={expected}")


def _validate_team_ids(home_team_id, away_team_id):
    """
    Determine if the given team IDs are valid.

    :param home_team_id: The home team ID to validate
    :param away_team_id: The away team ID to validate
    :return: True if the team IDs are valid, False otherwise
    """
    if (
        type(home_team_id) is not int
        or type(away_team_id) is not int
        or home_team_id <= 0
        or away_team_id <= 0
        or home_team_id == away_team_id
    ):
        return False
    return True


def load_player_game_stats(transformed_stats, conn=None):
    """
    Insert or update player game stats in the database.

    :param transformed_stats: List of transformed player game stats
    :param conn: Optional database connection object
    :return: None
    """

    # Build query to insert or update player game stats
    query = """
        INSERT INTO player_game_stats (
            game_id,
            player_id,
            team_id,
            minutes_seconds,
            points,
            assists,
            off_rebounds,
            def_rebounds,
            steals,
            blocks,
            turnovers,
            personal_fouls,
            field_goals_made,
            field_goals_attempted,
            three_pointers_made,
            three_pointers_attempted,
            free_throws_made,
            free_throws_attempted,
            played,
            comment
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (game_id, player_id)
        DO UPDATE SET
            team_id = EXCLUDED.team_id,
            minutes_seconds = EXCLUDED.minutes_seconds,
            points = EXCLUDED.points,
            assists = EXCLUDED.assists,
            off_rebounds = EXCLUDED.off_rebounds,
            def_rebounds = EXCLUDED.def_rebounds,
            steals = EXCLUDED.steals,
            blocks = EXCLUDED.blocks,
            turnovers = EXCLUDED.turnovers,
            personal_fouls = EXCLUDED.personal_fouls,
            field_goals_made = EXCLUDED.field_goals_made,
            field_goals_attempted = EXCLUDED.field_goals_attempted,
            three_pointers_made = EXCLUDED.three_pointers_made,
            three_pointers_attempted = EXCLUDED.three_pointers_attempted,
            free_throws_made = EXCLUDED.free_throws_made,
            free_throws_attempted = EXCLUDED.free_throws_attempted,
            played = EXCLUDED.played,
            comment = EXCLUDED.comment;
    """

    # Create a list of tuples for each row to insert or update
    query_params = [(row["game_id"], row["player_id"], row["team_id"], row["minutes_seconds"],
             row["points"], row["assists"], row["off_rebounds"], row["def_rebounds"], row["steals"],
             row["blocks"], row["turnovers"], row["personal_fouls"], row["field_goals_made"],
             row["field_goals_attempted"], row["three_pointers_made"], row["three_pointers_attempted"],
             row["free_throws_made"], row["free_throws_attempted"], row["played"], row["comment"])
            for row in transformed_stats]

    # Insert or update player game stats in the database
    if conn is None:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.executemany(query, query_params)
    else:
        with conn.cursor() as cursor:
            cursor.executemany(query, query_params)


def get_missing_player_ids(player_ids, conn):
    """
    Find players referenced by box scores who are missing from the players table.

    :param player_ids: Collection of NBA player IDs to check
    :param conn: Caller-owned database connection
    :return: Sorted list of unique missing player IDs
    """
    requested_ids = set(player_ids)
    if not requested_ids:
        return []

    query = """
        SELECT player_id FROM players
        WHERE player_id = ANY(%s)
    """

    with conn.cursor() as cursor:
        cursor.execute(query, (list(requested_ids),))
        existing_ids = {row[0] for row in cursor.fetchall()}
    return sorted(requested_ids - existing_ids)


def get_game_ids(season, season_type, conn, only_missing=False):
    """
    Find all game IDs for the given season and season type.

    :param season: The season to find game IDs for (e.g., "2025-26")
    :param season_type: The season type to find game IDs for (e.g., "Regular Season")
    :param conn: Caller-owned database connection
    :param only_missing: Only return games without any saved player stats
    :return: Game IDs ordered by game date and game ID
    """
    if not _validate_season(season) or not _validate_season_type(season_type):
        raise ValueError(f"Invalid season or season type: {season} {season_type}")

    query = """
        SELECT game_id FROM games
            WHERE season = %s AND season_type = %s
            ORDER BY game_date, game_id;
    """ if not only_missing else """
        SELECT g.game_id FROM games AS g
            WHERE g.season = %s AND g.season_type = %s
            AND NOT EXISTS (
                SELECT 1 FROM player_game_stats AS pgs
                    WHERE g.game_id = pgs.game_id
            )
            ORDER BY g.game_date, g.game_id;
    """

    with conn.cursor() as cursor:
        cursor.execute(query, (season, season_type))
        return [row[0] for row in cursor.fetchall()]


def run_player_game_stats_pipeline(
        game_ids,
        *,
        fetch_new_data=False,
        refresh=False
):
    """
    Run the complete pipeline for extracting and loading player game stats for individual games.

    :param game_ids: List of game IDs to process
    :param fetch_new_data: Whether to fetch missing box scores from the API
    :param refresh: Whether to refresh existing data (default: False)
    :return: None
    """

    logger.info("Starting NBA player game stats pipeline")

    if refresh and not fetch_new_data:
        raise ValueError("refresh=True requires fetch_new_data=True")

    if fetch_new_data:
        extract_player_game_stats(game_ids, refresh=refresh)

    boxscores = load_raw_player_game_data(game_ids)

    logger.info("Loaded %d raw box scores", len(boxscores))

    transformed_stats = transform_player_game_stats(boxscores)

    logger.info("Transformed %d player game stats", len(transformed_stats))

    logger.info("Checking for missing players...")

    player_ids = {row["player_id"] for row in transformed_stats}
    with get_connection() as conn:
        missing_player_ids = get_missing_player_ids(player_ids, conn)

    # Avoid holding an idle transaction open during player API requests
    if missing_player_ids:
        logger.info("Fetching %d missing players", len(missing_player_ids))
        run_players_pipeline(missing_player_ids, fetch_new_data=True)

    with get_connection() as conn:
        # Try again to see if the missing players were fetched
        if missing_player_ids:
            missing_player_ids = get_missing_player_ids(player_ids, conn)
            if missing_player_ids:
                raise ValueError(f"Missing players after fetching: {missing_player_ids}")

        logger.info("All players present in the database")

        logger.info("Loading player game stats into the database...")

        try:
            load_player_game_stats(transformed_stats, conn=conn)
        except Exception:
            logger.exception("Failed to load NBA player game stats into the database")
            raise

    logger.info("NBA player game stats pipeline completed successfully")


def run_season_player_game_stats_pipeline(
        season,
        season_type="Regular Season",
        *,
        batch_size=25,
        fetch_new_data=False,
        refresh=False,
        resume=False
):
    """
    Run the complete pipeline for extracting and loading player game stats for a season.

    :param season: Year of the season
    :param season_type: Type of the season (e.g., 'Regular Season')
    :param batch_size: Number of games to process in each batch
    :param fetch_new_data: Whether to fetch missing box scores from the API
    :param refresh: Whether to refresh existing data (default: False)
    :param resume: Skip games that already have player stats in PostgreSQL
    :return: None
    """
    logger.info("Season flag(s) detected. Retrieving games for %s %s", season, season_type)

    if type(batch_size) is not int or batch_size <= 0:
        raise ValueError("batch_size must be a positive integer")

    if refresh and not fetch_new_data:
        raise ValueError("refresh=True requires fetch_new_data=True")

    if refresh and resume:
        raise ValueError("Cannot refresh and resume in the same run")

    with get_connection() as conn:
        game_ids = get_game_ids(season, season_type, conn)
        total = len(game_ids)
        if not total:
            raise ValueError(
                f"No games found for {season} {season_type}. Run the games pipeline first."
            )
        if resume:
            game_ids = get_game_ids(season, season_type, conn, only_missing=True)

    completed = total - len(game_ids)
    logger.info(
        "%s %s: %d games, %d skipped, %d remaining",
        season, season_type, total, completed, len(game_ids)
    )
    if not game_ids:
        logger.info("All games already loaded for %s %s", season, season_type)
        return

    num_batches = (len(game_ids) + batch_size - 1) // batch_size
    for number, batch in enumerate(batched(game_ids, batch_size), start=1):
        logger.info("Processing batch %d/%d (%d games)", number, num_batches, len(batch))
        # The extractor's request counter resets for each batch
        if fetch_new_data and number > 1:
            time.sleep(1)

        try:
            run_player_game_stats_pipeline(
                list(batch), fetch_new_data=fetch_new_data, refresh=refresh
            )
        except Exception:
            logger.exception(
                "%s %s batch %d/%d failed. Game IDs: %s",
                season, season_type, number, num_batches, ", ".join(batch)
            )
            raise

        # The individual pipeline returns after the stats transaction commits
        completed += len(batch)
        logger.info(
            "Completed batch %d/%d. Progress: %d/%d games (%.2f%%)",
            number, num_batches, completed, total, 100 * completed / total
        )

    logger.info("Finished player game stats for %s %s", season, season_type)
