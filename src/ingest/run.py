from src.ingest.teams import ingest_teams
from src.ingest.players import ingest_players
from src.ingest.games import ingest_games
from src.ingest.player_game_stats import ingest_player_game_stats

def main():
    ingest_teams()
    # ingest_players()
    # ingest_games()
    # ingest_player_game_stats()

if __name__ == '__main__':
    main()