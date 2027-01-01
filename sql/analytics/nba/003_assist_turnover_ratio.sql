-- Who has the highest assist turnover ratio across an NBA season?

WITH player_season_totals AS (
    SELECT pgs.player_id,
           p.first_name || ' ' || p.last_name AS player_name,
           g.season,
           1.0 * SUM(pgs.assists) / NULLIF(SUM(pgs.turnovers), 0) AS assist_turnover_ratio,
           COUNT(*) AS games_played
    FROM player_game_stats pgs
        JOIN games g ON pgs.game_id = g.game_id
        JOIN players p ON pgs.player_id = p.player_id
    WHERE g.season = '2025-26'
        AND g.season_type = 'Regular Season'
        AND played = TRUE
    GROUP BY pgs.player_id, g.season, p.first_name, p.last_name
    HAVING SUM(pgs.assists) >= 200
),
ast_to_ratio_leaders AS (
    SELECT player_id,
           player_name,
           season,
           games_played,
           assist_turnover_ratio,
           RANK() OVER (ORDER BY assist_turnover_ratio DESC) AS rank
    FROM player_season_totals
    WHERE assist_turnover_ratio IS NOT NULL
)

SELECT player_id,
       player_name,
       season,
       games_played,
       ROUND(assist_turnover_ratio, 2) AS assist_turnover_ratio,
       rank
FROM ast_to_ratio_leaders
WHERE rank <= 20
ORDER BY rank, player_id;
