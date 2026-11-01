from nba_api.live.nba.endpoints import scoreboard

from nba_api.stats.endpoints import playergamelog
from nba_api.stats.endpoints import leaguedashplayerstats
from nba_api.stats.endpoints import commonplayerinfo

# # Today's scoreboard and prints out the json
# games = scoreboard.ScoreBoard()
# print(games.get_json())
#
# # Deni Avdija's game log
# career = playergamelog.PlayerGameLog(player_id=1630166, season='2026-27')
# print(career.get_json())

# # Every player's season stats (averages)
# season_stats = leaguedashplayerstats.LeagueDashPlayerStats(season='2026-27',
#                                                              season_type_all_star='Regular Season',
#                                                              per_mode_detailed='PerGame')
# print(season_stats.get_json())

# Deni Avidja's common info
player_info = commonplayerinfo.CommonPlayerInfo(player_id=1630166)
print(player_info.get_json())