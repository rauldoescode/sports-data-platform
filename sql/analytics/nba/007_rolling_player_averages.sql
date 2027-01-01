-- What do the per-game averages look like for each player over the course of an NBA season in
-- 10-game intervals? (e.g., games 1-9, games 1-10, games 2-11, 3-12, etc.)

WITH season_games AS (
    SELECT pgs.player_id,
           g.season,
           g.game_id,
           g.game_date,
           pgs.points,
           pgs.off_rebounds + pgs.def_rebounds AS rebounds,
           pgs.assists,
           pgs.steals,
           pgs.blocks,
           pgs.turnovers,
           pgs.minutes_seconds / 60.0 AS minutes
    FROM player_game_stats pgs
        JOIN games g ON pgs.game_id = g.game_id
    WHERE g.season = '2025-26'
        AND g.season_type = 'Regular Season'
        AND pgs.played = TRUE
),
rolling_player_averages AS (
    SELECT season_games.*,
           AVG(points) OVER last_10 AS ppg_10g,
           AVG(rebounds) OVER last_10 AS rpg_10g,
           AVG(assists) OVER last_10 AS apg_10g,
           AVG(steals) OVER last_10 AS spg_10g,
           AVG(blocks) OVER last_10 AS bpg_10g,
           AVG(turnovers) OVER last_10 AS tpg_10g,
           AVG(minutes) OVER last_10 AS mpg_10g,
           COUNT(*) OVER last_10 AS games_in_window
    FROM season_games
    WINDOW last_10 AS (
        PARTITION BY player_id, season
        ORDER BY game_date, game_id
        ROWS BETWEEN 9 PRECEDING AND CURRENT ROW
    )
)

SELECT p.player_id,
       p.first_name || ' ' || p.last_name AS player_name,
       season,
       game_id,
       game_date,
       points,
       rebounds,
       assists,
       steals,
       blocks,
       turnovers,
       ROUND(minutes, 1) AS minutes,
       games_in_window,
       ROUND(ppg_10g, 1) AS ppg_10g,
       ROUND(rpg_10g, 1) AS rpg_10g,
       ROUND(apg_10g, 1) AS apg_10g,
       ROUND(spg_10g, 1) AS spg_10g,
       ROUND(bpg_10g, 1) AS bpg_10g,
       ROUND(tpg_10g, 1) AS tpg_10g,
       ROUND(mpg_10g, 1) AS mpg_10g
FROM rolling_player_averages rpa
    JOIN players p ON rpa.player_id = p.player_id
ORDER BY p.player_id, game_date, game_id;
