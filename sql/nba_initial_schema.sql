-- NBA relational schema v1

CREATE TABLE IF NOT EXISTS teams(
    team_id INT PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    abbreviation VARCHAR(3) NOT NULL,
    city VARCHAR(50) NOT NULL,
    year_founded INT NOT NULL,
    arena VARCHAR(100)
);

CREATE TABLE IF NOT EXISTS players(
    player_id INT PRIMARY KEY,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(80) NOT NULL,
    birthdate DATE,
    country VARCHAR(80),
    school VARCHAR(80),
    height VARCHAR(8),
    weight INT CHECK (weight > 0),
    position VARCHAR(30),
    draft_year INT,
    draft_round INT,
    draft_pick INT,

    CHECK (draft_year > 0 AND draft_round > 0 AND draft_pick > 0)
);

CREATE TABLE IF NOT EXISTS games(
    game_id VARCHAR(10) PRIMARY KEY, -- a varchar because of leading zeroes
    game_date DATE NOT NULL,
    season VARCHAR(7) NOT NULL, -- e.g., 2018-19
    season_type VARCHAR(30) NOT NULL,
    home_team_id INT NOT NULL,
    away_team_id INT NOT NULL,
    home_score INT NOT NULL,
    away_score INT NOT NULL,
    is_neutral_site BOOLEAN NOT NULL,

    FOREIGN KEY (home_team_id) REFERENCES teams(team_id),
    FOREIGN KEY (away_team_id) REFERENCES teams(team_id),

    CHECK (home_team_id != away_team_id),
    CHECK (home_score >= 0 AND away_score >= 0)
);

CREATE TABLE IF NOT EXISTS player_game_stats(
    game_id VARCHAR(10) NOT NULL,
    player_id INT NOT NULL,
    team_id INT NOT NULL,

    minutes_seconds INT,
    points INT,
    assists INT,
    off_rebounds INT,
    def_rebounds INT,
    steals INT,
    blocks INT,
    turnovers INT,
    personal_fouls INT,
    field_goals_made INT,
    field_goals_attempted INT,
    three_pointers_made INT,
    three_pointers_attempted INT,
    free_throws_made INT,
    free_throws_attempted INT,

    played BOOLEAN NOT NULL,
    comment TEXT,

    PRIMARY KEY (game_id, player_id),

    FOREIGN KEY (game_id) REFERENCES games(game_id),
    FOREIGN KEY (player_id) REFERENCES players(player_id),
    FOREIGN KEY (team_id) REFERENCES teams(team_id),

    -- Every recorded statistic must be nonnegative.
    -- NULL is permitted for nonparticipants.
    CONSTRAINT nonnegative_stats CHECK (
        minutes_seconds >= 0
            AND points >= 0
            AND assists >= 0
            AND off_rebounds >= 0
            AND def_rebounds >= 0
            AND steals >= 0
            AND blocks >= 0
            AND turnovers >= 0
            AND personal_fouls >= 0
            AND field_goals_made >= 0
            AND field_goals_attempted >= 0
            AND three_pointers_made >= 0
            AND three_pointers_attempted >= 0
            AND free_throws_made >= 0
            AND free_throws_attempted >= 0
        ),

    -- Makes cannot exceed attempts
    CONSTRAINT valid_shooting CHECK (
        field_goals_made <= field_goals_attempted
            AND three_pointers_made <= three_pointers_attempted
            AND free_throws_made <= free_throws_attempted
            AND three_pointers_made <= field_goals_made
            AND three_pointers_attempted <= field_goals_attempted
        ),

    -- Participating players must have basic box-score data
    CONSTRAINT valid_participation CHECK (
        NOT played OR (
            minutes_seconds IS NOT NULL
                AND points IS NOT NULL
            )
        )
);

-- Index for individual player's game history
CREATE INDEX player_game_stats_player_id_idx ON player_game_stats(player_id);