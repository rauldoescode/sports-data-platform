# SportsPulse — A Sports Data Platform

---

## Overview

SportsPulse is an open-source-focused sports data engineering project that collects, transforms, validates, and stores
sports statistics for analytical workloads. Starting with NBA data, the platform is designed to evolve into a multi-sport
data warehouse to support sports analytics and data science applications.

---

## Player game statistics

**Load teams first, then games for the target season, then player game statistics.**
Games reference team IDs, and the season stats pipeline selects game IDs from PostgreSQL.
The stats pipeline loads missing players automatically, so a separate players run is optional.

After [setup](#setup) steps 1–4, run these commands from the project root in order.

```bash
python -m src.ingest.run --pipeline teams --fetch
python -m src.ingest.run --pipeline games --season 2025-26 --fetch
python -m src.ingest.run --pipeline player_game_stats --season 2025-26 --fetch --resume
```

If the stats run stops, rerun just the third command. For playoffs, add `--season-type "Playoffs"`
to both the games and stats commands. Both default to the regular season.

**Note:** 2025-26 season is for example purposes only. You can use any season you like such as 2024-25.

### Box score validation

`transform_player_game_stats(load_raw_player_game_data(game_ids))` in
`src/ingest/player_game_stats.py` reads cached full-game box scores and returns one row per player per game.
It uses each game's roster for team membership. Empty minutes with a reason produce a nonparticipant row
with null statistics. Explicit `0:00` counts as an appearance. Missing reasons for empty minutes raise an error.
The NBA sometimes reports exactly 60 seconds. The transform counts `30:60` as `31:00` (1,860 seconds)
and rejects seconds above 60. The cached JSON stays unchanged.

Each team's 14 stored counting stats must equal the sums for its participating players.
When team minutes are supplied, the check allows one second per participant for rounding.
These checks compare values within a box score. The stats pipeline runs the players pipeline for missing IDs (including nonparticipants), rechecks them, then upserts stats.
The bundled `nba_api` player list can lag behind box scores. Players absent from that list can still load
when `CommonPlayerInfo` returns a matching `PERSON_ID` and player names. Cached details use the same checks.
Missing players can trigger API requests even when using cached box scores.

### Running from Python

Once teams and games are loaded, run this from the project root to fetch
missing box scores and process the season in batches of 25 games.

```python
from src.ingest.player_game_stats import run_season_player_game_stats_pipeline
from src.shared.logging_config import setup_logging

setup_logging()
run_season_player_game_stats_pipeline("2025-26", fetch_new_data=True, resume=True)
```

Each batch commits its stats independently. Rerun the same call after a failure.
Resume skips any game with at least one stats row, so use `resume=False` to repair partial games.
To refetch all box scores, use `refresh=True` with `fetch_new_data=True` and `resume=False`.

---

## Tech Stack

| Implemented     | Planned               |
|-----------------|-----------------------|
| Python, nba_api | dbt                   |
| PostgreSQL      | Apache Airflow        |
| Docker Compose  | DuckDB, Parquet       |
| Psycopg 3       | Apache Kafka          |
| pytest          | Apache Spark, Iceberg |

---

## Setup

To help get started, follow these steps to set up the development environment. Specifically,
you'll start with creating a virtual environment, configuring environment variables, starting PostgreSQL,
initializing the development database schema, and fetching and loading team data from the NBA API.

### 1. Create a virtual environment and install dependencies

Use Python 3.12 or newer for `itertools.batched`. From the project root, run the following commands.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with the development and test database credentials, hostname, and port of your PostgreSQL server.

### 3. Start PostgreSQL

```bash
docker compose up -d --wait
```

### 4. Initialize the development database schema

```bash
docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < sql/nba_initial_schema.sql
```

### 5. Load teams

```bash
python -m src.ingest.run --pipeline teams --fetch
```

This fetches team details, saves the raw JSON and loads PostgreSQL. Omit `--fetch` to reuse cached files.

### 6. Load games after teams

Run `python -m src.ingest.run --pipeline games --season 2025-26 --fetch` to fetch missing data.
Omit `--fetch` to replay the cached season.

When both teams list each other with `@`, the pipeline treats the game as neutral and logs its ID.
The lower NBA team ID occupies the home slot solely for consistent storage. Use
`WHERE NOT is_neutral_site` for home-court analysis.

Fresh databases include this flag. For an older empty games table, run
`sql/migrations/001_games_neutral_site.sql` in each database before loading games.
If games already exist, add the column as nullable, replay each cached season with the
updated loader, then enforce `NOT NULL` after verifying every game has a flag.

### 7. Load player game statistics after teams and games

Start with a single game that exists in your games table, or go straight to the season run.

```bash
python -m src.ingest.run --pipeline player_game_stats --game-id 0022500001 --fetch
python -m src.ingest.run --pipeline player_game_stats --season 2025-26 --fetch --resume
```

The season command skips the game loaded by the first command. See the
[CLI reference](#command-line-interface) for batch sizes, refresh and recovery.

### 8. Verify unit tests

```bash
python -m pytest tests/unit -v
```

### 9. (Optional) Create a test database
It's **highly recommended** following through the next section to create a test database. This will allow you to run
integration tests against a separate database to avoid polluting your development database.

---

## Creating a Test Database

Run these commands from the repository root. This setup uses your existing PostgreSQL Docker container
and creates a separate database for integration testing.

### 1. Ensure PostgreSQL is running

```bash
docker compose up -d --wait
```

You don't need another PostgreSQL service in docker-compose.yml. The existing container can host both databases.

### 2. Create the test database

```bash
docker compose exec postgres sh -c \
  'psql -U "$POSTGRES_USER" -d postgres \
  -c "CREATE DATABASE sportspulse_test;"'
```

You only need to run this once. Replace `sportspulse_test` if you're using a different test database name.
Whatever your database name is, it must be the same as the environment variable `TEST_POSTGRES_DB` in `.env`.
This means you can replace `sportspulse_test` in the command above with `"$TEST_POSTGRES_DB"` in future steps.

**Note:** Your test database name should end with `_test` and cannot be the same name as the development database.
Otherwise, it'll fail the fixture tests in `conftest.py`.

### 3. Apply existing schema to the test database
```bash
docker compose exec -T postgres sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" \
  -d sportspulse_test' \
  < sql/nba_initial_schema.sql
```

Creates your `teams`, `players`, `games`, and `player_game_stats` tables in the test database.

### 4. Configure test database environment variables

Assuming you're using the same PostgreSQL server as the development database, update both `TEST_POSTGRES_DB`
and `TEST_DATABASE_URL` in `.env` to point to the test database.

```bash
TEST_POSTGRES_DB=insert-your-test-db-name-here
TEST_DATABASE_URL=postgresql://${POSTGRES_USER}:${POSTGRES_PASSWORD}@${HOST}:${PORT}/${TEST_POSTGRES_DB}
```

Your `.env` is ignored by Git. The two connection URLs should point to different databases.

### 5. Verify the test database exists and contains the expected tables

```bash
docker compose exec postgres sh -c \
  'psql -U "$POSTGRES_USER" -d sportspulse_test \
  -c "\dt"'
```

As of now, you should see four tables: `teams`, `players`, `games`, and `player_game_stats`.

### 6. Run integration tests

```bash
python -m pytest tests/integration -v
```

Your `test_conn` fixture connects using `TEST_DATABASE_URL` and rolls back uncommitted changes after each test.

### 7. Run the full test suite

```bash
python -m pytest -v
```

Runs unit and integration tests together, assuming all database-dependent tests use the test database.

---

## Command Line Interface

Choose one of four pipelines with `--pipeline`. The default is `teams`.
Run commands from the project root with the virtual environment active.

### Teams

```bash
python -m src.ingest.run --pipeline teams --fetch
```

Team extraction refetches team details on every `--fetch` run. To reload from disk, omit `--fetch`.

### Games

Load teams first. Choose the same season and season type you plan to use for player statistics.
The default season type is `Regular Season`.

```bash
python -m src.ingest.run --pipeline games --season 2025-26 --fetch
python -m src.ingest.run --pipeline games --season 2025-26 --season-type "Playoffs" --fetch
```

Use `--fetch --refresh` to update a cached game log when more games have been played.
Then resume the stats pipeline to ingest newly loaded games.

### Player game statistics

Choose either repeated `--game-id` arguments or a single `--season`. Preserve leading zeros in game IDs.

```bash
python -m src.ingest.run --pipeline player_game_stats --game-id 0022500001 --game-id 0022500002 --fetch
python -m src.ingest.run --pipeline player_game_stats --season 2025-26 --batch-size 10 --fetch --resume
```

| Option | Behavior |
|---|---|
| `--fetch` | Download missing box scores. Omit it to read cached box scores. Missing player profiles can still trigger API requests. |
| `--refresh` | Refetch selected box scores. Requires `--fetch` and cannot be combined with `--resume`. |
| `--season-type` | Season runs only. Defaults to `"Regular Season"`. Also accepts `"Playoffs"`. |
| `--batch-size` | Season runs only. Defaults to 25 games per batch. Must be positive. |
| `--resume` | Season runs only. Skip games with at least one stats row in PostgreSQL. |

#### Recovering from a failure

Each successful batch commits independently. Repeat the season command with `--fetch --resume`
to reuse cached downloads and skip loaded games. If a game has only some player rows, replay it
explicitly to upsert all players from the box score.

```bash
python -m src.ingest.run --pipeline player_game_stats --game-id 0022500001 --fetch
```

### Players

Use this optional pipeline to load or update specific player profiles. Repeat `--player-id` for multiple players.

```bash
python -m src.ingest.run --pipeline players --player-id 2544 --fetch
python -m src.ingest.run --pipeline players --player-id 2544
python -m src.ingest.run --pipeline players --player-id 2544 --fetch --refresh
```

These commands fetch missing details, replay cached details and refresh existing details, respectively.

---

## Development Roadmap
