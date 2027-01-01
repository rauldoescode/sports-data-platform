-- What are each team's record, win percentage, and average point differential in an NBA season?

WITH season_games AS (
    SELECT home_team_id,
           away_team_id,
           season,
           home_score,
           away_score
    FROM games
    WHERE season = '2025-26'
        AND season_type = 'Regular Season'
        AND home_score IS NOT NULL
        AND away_score IS NOT NULL
),
     team_games AS (
         SELECT home_team_id AS team_id,
                season,
                home_score AS points_scored,
                away_score AS points_allowed
         FROM season_games

         UNION ALL

         SELECT away_team_id,
                season,
                away_score,
                home_score
         FROM season_games
     ),
     team_totals AS (
         SELECT team_id,
                season,
                COUNT(*) AS games_played,
                SUM(CASE WHEN points_scored > points_allowed THEN 1 ELSE 0 END) AS wins,
                SUM(CASE WHEN points_scored < points_allowed THEN 1 ELSE 0 END) AS losses,
                AVG(points_scored - points_allowed) AS avg_point_diff
         FROM team_games
         GROUP BY team_id, season
     )

SELECT tt.team_id,
       t.abbreviation,
       tt.season,
       tt.games_played,
       tt.wins,
       tt.losses,
       ROUND(100.0 * tt.wins / tt.games_played, 2) AS win_pct,
       ROUND(tt.avg_point_diff, 1) AS avg_point_diff
FROM team_totals tt
    JOIN teams t ON tt.team_id = t.team_id
ORDER BY 100.0 * tt.wins / tt.games_played DESC,
         tt.avg_point_diff DESC,
         t.abbreviation;
