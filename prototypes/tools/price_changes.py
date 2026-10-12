import requests


FPL_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"


def get_price_changes():
    response = requests.get(FPL_URL)
    data = response.json()

    players = data["elements"]

    price_changes = []

    for player in players:

        if player["cost_change_event"] != 0 or player["cost_change_start"] != 0:

            price_changes.append({
                "name": player["web_name"],
                "price": player["now_cost"] / 10,
                "gameweek_change": player["cost_change_event"] / 10,
                "season_change": player["cost_change_start"] / 10
            })

    return price_changes