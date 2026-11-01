from nba_api.stats.endpoints import leaguegamelog

# League gamelog; includes common game info and team stats
league_game_log = leaguegamelog.LeagueGameLog(season='2026-27', player_or_team_abbreviation='T')
print(league_game_log.get_json())