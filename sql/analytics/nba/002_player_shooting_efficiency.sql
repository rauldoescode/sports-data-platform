-- Who are the most efficient scorers across an NBA season?

WITH player_season_totals AS (
    SELECT pgs.player_id AS player_id,
           p.first_name || ' ' || p.last_name AS player_name,
           g.season AS season,
           SUM(pgs.points) AS total_points,
           SUM(pgs.field_goals_made) AS total_field_goals_made,
           SUM(pgs.field_goals_attempted) AS total_field_goals_attempted,
           SUM(pgs.three_pointers_made) AS total_three_pointers_made,
           SUM(pgs.three_pointers_attempted) AS total_three_pointers_attempted,
           SUM(pgs.free_throws_made) AS total_free_throws_made,
           SUM(pgs.free_throws_attempted) AS total_free_throws_attempted,
           COUNT(*) AS games_played
    FROM player_game_stats pgs
        JOIN games g ON pgs.game_id = g.game_id
        JOIN players p ON pgs.player_id = p.player_id
    WHERE g.season = '2025-26'
        AND g.season_type = 'Regular Season'
        AND pgs.played = TRUE
    GROUP BY pgs.player_id, g.season, p.first_name, p.last_name
    HAVING SUM(pgs.field_goals_made) >= 300
)

SELECT player_id,
       player_name,
       season,
       games_played,
       ROUND(
               1.0 * total_points / games_played,
               1
       ) AS ppg,
       ROUND(
               100 * (1.0 * total_field_goals_made / NULLIF(total_field_goals_attempted, 0)),
               2
       ) AS fg_pct,
       ROUND(
               100 * (1.0 * total_three_pointers_made / NULLIF(total_three_pointers_attempted, 0)),
               2
       ) AS fg3_pct,
       ROUND(
               100 * (1.0 * total_free_throws_made / NULLIF(total_free_throws_attempted, 0)),
               2
       ) AS ft_pct,
       ROUND(
               100 * ((1.0 * total_field_goals_made + 0.5 * total_three_pointers_made) / NULLIF(total_field_goals_attempted, 0)),
               2
       ) AS efg_pct,
       ROUND(
               100 * (1.0 * total_points / NULLIF(2 * (total_field_goals_attempted + 0.44 * total_free_throws_attempted), 0)),
               2
       ) AS ts_pct
FROM player_season_totals
ORDER BY ROUND(
                 100 * (1.0 * total_points / NULLIF(2 * (total_field_goals_attempted + 0.44 * total_free_throws_attempted), 0)),
                 2
         ) DESC;
