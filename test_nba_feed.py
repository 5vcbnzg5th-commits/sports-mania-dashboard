
import requests
import json

URL = (
    "https://cdn.nba.com/static/json/liveData/"
    "scoreboard/todaysScoreboard_00.json"
)

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json",
}

print("Testing NBA live data connection...")

try:
    response = requests.get(
        URL,
        headers=HEADERS,
        timeout=20
    )

    print("HTTP Status:", response.status_code)
    response.raise_for_status()

    data = response.json()
    scoreboard = data.get("scoreboard", {})
    games = scoreboard.get("games", [])

    print("Connection successful!")
    print("Game date:", scoreboard.get("gameDate"))
    print("Games found:", len(games))
    print("\nToday's NBA games:")

    for game in games:
        away = game.get("awayTeam", {}).get(
            "teamTricode", "AWAY"
        )
        home = game.get("homeTeam", {}).get(
            "teamTricode", "HOME"
        )

        print(
            f"{away} @ {home} | "
            f"{game.get('gameStatusText', 'Unknown')} | "
            f"ID: {game.get('gameId', 'N/A')}"
        )

except requests.exceptions.RequestException as error:
    print("NBA connection failed:")
    print(error)

except (ValueError, KeyError) as error:
    print("Could not read NBA data:")
    print(error)
