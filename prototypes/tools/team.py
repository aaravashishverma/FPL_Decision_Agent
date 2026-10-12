import requests


def get_team(team_id):
    url = f"https://fantasy.premierleague.com/api/entry/{team_id}/"

    response = requests.get(url)
    data = response.json()

    return {
        "team_name": data["name"],
        "gameweek_points": data["summary_event_points"],
        "total_points": data["summary_overall_points"],
        "overall_rank": data["summary_overall_rank"]
    }