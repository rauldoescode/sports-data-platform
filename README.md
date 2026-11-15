# SportsPulse — A Sports Data Platform

---

## Overview

SportsPulse is an open-source-focused sports data engineering project that collects, transforms, validates, and stores
sports statistics for analytical workloads. Starting with NBA data, the platform is designed to evolve into a multi-sport
data warehouse to support sports analytics and data science applications.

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

### 1. Create a virtual environment and install dependencies

After cloning the repository, run the following commands to create a virtual environment and install dependencies:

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

### 5. Fetch and load data

To fetch and load data from the NBA API, run the following command:

```bash
python -m src.ingest.run --fetch
```

**Note:** The `--fetch` flag will overwrite existing data.

To load data from the JSON files already on disk, run the following command:

```bash
python -m src.ingest.run
```

**Note:** Use this command only if you've already fetched and persisted data.

### 6. Verify unit tests

```bash
python -m pytest tests/unit -v
```

### 7. (Optional) Create a test database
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

## Development Roadmap
