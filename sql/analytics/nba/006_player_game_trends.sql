-- How does a player's performance change from their most recent prior appearance?

WITH season_games AS (
    SELECT pgs.player_id,
           g.season,
           pgs.game_id,
           g.game_date,
           pgs.points,
           pgs.off_rebounds + pgs.def_rebounds AS rebounds,
           pgs.assists
    FROM player_game_stats pgs
        JOIN games g ON pgs.game_id = g.game_id
    WHERE g.season = '2025-26'
        AND g.season_type = 'Regular Season'
        AND pgs.played = TRUE
),
player_game_trends AS (
    SELECT player_id,
           season,
           game_id,
           game_date,
           points,
           LAG(points, 1) OVER (
               PARTITION BY player_id
               ORDER BY game_date, game_id
           ) AS prev_points,
           rebounds,
           LAG(rebounds, 1) OVER (
               PARTITION BY player_id
               ORDER BY game_date, game_id
           ) AS prev_rebounds,
           assists,
           LAG(assists, 1) OVER (
               PARTITION BY player_id
               ORDER BY game_date, game_id
           ) AS prev_assists
    FROM season_games
)

SELECT p.player_id,
       p.first_name || ' ' || p.last_name AS player_name,
       season,
       game_id,
       game_date,
       points,
       prev_points,
       (points - prev_points) AS points_diff,
       rebounds,
       prev_rebounds,
       (rebounds - prev_rebounds) AS rebounds_diff,
       assists,
       prev_assists,
       (assists - prev_assists) AS assists_diff
FROM player_game_trends pgt
    JOIN players p ON pgt.player_id = p.player_id
ORDER BY player_id, game_date, game_id;
