import requests 

FPL_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"

response  = requests.get(FPL_URL)

data = response.json()

players = data["elements"]

def get_player_stats(player_name):
    for player in players:
        if player["web_name"] == player_name:
            return {
                "name": player["web_name"],
                "points": player["total_points"],
                "price": player["now_cost"] / 10,
                "goals": player["goals_scored"],
                "assists": player["assists"],
                "minutes": player["minutes"]
            }

    return None
        

player = get_player_stats("B.Fernandes")

if player:
   print(player)
else:
    print("Player not found")

