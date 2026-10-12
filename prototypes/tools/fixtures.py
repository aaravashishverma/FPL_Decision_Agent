import requests

FPL_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"

response = requests.get(FPL_URL)
data = response.json()

teams = data["teams"]

team_names = {team["id"]: team["name"] for team in teams}


current_gameweek = None

for event in data["events"]:
    if event["is_current"]:
        current_gameweek = event["id"]
        break


FIXTURES_URL = "https://fantasy.premierleague.com/api/fixtures/"

response2 = requests.get(FIXTURES_URL)
fixtures = response2.json()


def get_fixtures(team_name):
    team_id = None

    for team in teams:
        if team["name"] == team_name:
            team_id = team["id"]
            break

    if team_id is None:
        return None

    team_fixtures = []

    for fixture in fixtures:

        if fixture["event"] is None:
            continue

        if fixture["event"] < current_gameweek:
            continue

        if fixture["team_h"] == team_id:
            team_fixtures.append({
                "gameweek": fixture["event"],
                "opponent": team_names[fixture["team_a"]],
                "home": True,
                "difficulty": fixture["team_h_difficulty"]
            })

        elif fixture["team_a"] == team_id:
            team_fixtures.append({
                "gameweek": fixture["event"],
                "opponent": team_names[fixture["team_h"]],
                "home": False,
                "difficulty": fixture["team_a_difficulty"]
            })

    return team_fixtures


result = get_fixtures("Manchester United")

print(result)