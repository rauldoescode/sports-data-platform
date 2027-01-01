-- Who are the top 10 players who have improved their points per game over the last 10 games
-- compared to their prior 10 in an NBA season?

WITH season_games AS (
    SELECT pgs.player_id,
           g.season,
           g.game_id,
           g.game_date,
           pgs.points,
           pgs.off_rebounds + pgs.def_rebounds AS rebounds,
           pgs.assists,
           pgs.minutes_seconds / 60.0 AS minutes
    FROM player_game_stats pgs
        JOIN games g ON pgs.game_id = g.game_id
    WHERE g.season = '2025-26'
        AND g.season_type = 'Regular Season'
        AND pgs.played = TRUE
),
numbered_appearances AS (
    SELECT sg.*,
           ROW_NUMBER() OVER (
               PARTITION BY player_id
               ORDER BY game_date DESC, game_id DESC
           ) AS row_number
    FROM season_games sg
),
player_windows AS (
    SELECT player_id,
           season,
           MIN(game_date) FILTER (WHERE row_number BETWEEN 1 AND 10) AS latest_10_start_date,
           MAX(game_date) FILTER (WHERE row_number BETWEEN 1 AND 10) AS latest_10_end_date,
           AVG(points) FILTER (WHERE row_number BETWEEN 1 AND 10) AS latest_10_ppg,
           AVG(rebounds) FILTER (WHERE row_number BETWEEN 1 AND 10) AS latest_10_rpg,
           AVG(assists) FILTER (WHERE row_number BETWEEN 1 AND 10) AS latest_10_apg,
           AVG(minutes) FILTER (WHERE row_number BETWEEN 1 AND 10) AS latest_10_mpg,
           MIN(game_date) FILTER (WHERE row_number BETWEEN 11 AND 20) AS prev_10_start_date,
           MAX(game_date) FILTER (WHERE row_number BETWEEN 11 AND 20) AS prev_10_end_date,
           AVG(points) FILTER (WHERE row_number BETWEEN 11 AND 20) AS prev_10_ppg,
           AVG(rebounds) FILTER (WHERE row_number BETWEEN 11 AND 20) AS prev_10_rpg,
           AVG(assists) FILTER (WHERE row_number BETWEEN 11 AND 20) AS prev_10_apg,
           AVG(minutes) FILTER (WHERE row_number BETWEEN 11 AND 20) AS prev_10_mpg
    FROM numbered_appearances
    GROUP BY player_id, season
    HAVING COUNT(*) >= 20
)

SELECT pw.player_id,
       p.first_name || ' ' || p.last_name AS player_name,
       season,
       prev_10_start_date,
       prev_10_end_date,
       ROUND(prev_10_ppg, 1) AS prev_10_ppg,
       latest_10_start_date,
       latest_10_end_date,
       ROUND(latest_10_ppg, 1) AS latest_10_ppg,
       ROUND(latest_10_ppg - prev_10_ppg, 1) AS ppg_diff,
       ROUND(latest_10_rpg - prev_10_rpg, 1) AS rpg_diff,
       ROUND(latest_10_apg - prev_10_apg, 1) AS apg_diff,
       ROUND(latest_10_mpg - prev_10_mpg, 1) AS mpg_diff
FROM player_windows pw
    JOIN players p ON pw.player_id = p.player_id
WHERE pw.latest_10_ppg > pw.prev_10_ppg
ORDER BY latest_10_ppg - prev_10_ppg DESC, player_id
LIMIT 10;
