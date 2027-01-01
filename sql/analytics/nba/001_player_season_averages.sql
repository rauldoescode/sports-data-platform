-- Who are the leading scorers across an NBA season?

SELECT pgs.player_id,
       p.first_name || ' ' || p.last_name AS player_name,
       g.season,
       ROUND(AVG(points), 1) AS ppg,
       ROUND(AVG(off_rebounds + def_rebounds), 1) AS rpg,
       ROUND(AVG(assists), 1) AS apg,
       ROUND(AVG(1.0 * pgs.minutes_seconds / 60), 1) AS mpg,
       COUNT(*) AS games_played
FROM player_game_stats pgs
    JOIN games g ON pgs.game_id = g.game_id
    JOIN players p ON pgs.player_id = p.player_id
WHERE g.season = '2025-26'
    AND g.season_type = 'Regular Season'
    AND pgs.played = TRUE
GROUP BY pgs.player_id, g.season, p.first_name, p.last_name
HAVING COUNT(*) >= 58
ORDER BY AVG(points) DESC;
