-- Who are the top 5 scorers for every team in an NBA season?

WITH player_season_totals AS (
    SELECT pgs.player_id,
           pgs.team_id,
           SUM(pgs.points) AS total_points
    FROM player_game_stats pgs
        JOIN games g ON pgs.game_id = g.game_id
    WHERE g.season = '2025-26'
        AND g.season_type = 'Regular Season'
        AND pgs.played = TRUE
    GROUP BY pgs.player_id, pgs.team_id
),
ranked_scorers AS (
    SELECT player_id,
           team_id,
           total_points,
           ROW_NUMBER() OVER (
               PARTITION BY team_id
               ORDER BY total_points DESC, player_id
           ) AS team_rank
    FROM player_season_totals
)

SELECT rs.team_id,
       t.abbreviation AS team_abbreviation,
       rs.player_id,
       p.first_name || ' ' || p.last_name AS player_name,
       rs.total_points,
       rs.team_rank
FROM ranked_scorers rs
    JOIN players p ON rs.player_id = p.player_id
    JOIN teams t ON rs.team_id = t.team_id
WHERE rs.team_rank <= 5
ORDER BY t.abbreviation, rs.team_rank;
