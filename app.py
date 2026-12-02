
import streamlit as st
from streamlit_autorefresh import st_autorefresh
import requests
import sqlite3
import pandas as pd
from pathlib import Path
from datetime import date, timedelta

# ==========================================
# ULTIMATE SPORTS DASHBOARD - VERSION 0.3
# ==========================================

st.set_page_config(
    page_title="Ultimate Sports",
    page_icon="",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = Path("data/sports.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://site.api.espn.com/apis/site/v2/sports"

LEAGUES = {
    "NFL": {
        "sport": "football",
        "code": "nfl",
        "teams": [
            "Arizona Cardinals", "Atlanta Falcons",
            "Baltimore Ravens", "Buffalo Frauds",
            "Carolina Panthers", "Chicago Bears",
            "Cincinnati Bengals", "Cleveland Browns",
            "Dallas Cowgirls", "Denver Broncos",
            "Detroit Lions", "Green Bay Packers",
            "Houston Texans", "Indianapolis Colts",
            "Jacksonville Jaguars", "Kansas City Chiefs",
            "Las Vegas Raiders", "Los Angeles Chargers",
            "Los Angeles Rams", "Miami Dolphins",
            "Minnesota Vikings", "New England Patriots",
            "New Orleans Saints", "New York Giants",
            "New York Jets", "Philadelphia Eagles",
            "Pittsburgh Steelers", "San Francisco 49ers",
            "Seattle Seahawks", "Tampa Bay Buccaneers",
            "Tennessee Titans", "Washington Commanders"
        ]
    },
    "NBA": {
        "sport": "basketball",
        "code": "nba",
        "teams": [
            "Atlanta Hawks", "Boston Celtics",
            "Brooklyn Nets", "Charlotte Hornets",
            "Chicago Bulls", "Cleveland Cavaliers",
            "Dallas Mavericks", "Denver Nuggets",
            "Detroit Pistons", "Golden State Warriors",
            "Houston Rockets", "Indiana Pacers",
            "Los Angeles Clippers", "Los Angeles Lakers",
            "Memphis Grizzlies", "Miami Heat",
            "Milwaukee Bucks", "Minnesota Timberwolves",
            "New Orleans Pelicans", "New York Knicks",
            "Oklahoma City Thunder", "Orlando Magic",
            "Philadelphia 76ers", "Phoenix Suns",
            "Portland Trail Blazers", "Sacramento Kings",
            "San Antonio Spurs", "Toronto Raptors",
            "Utah Jazz", "Washington Wizards"
        ]
    },
    "NHL": {
        "sport": "hockey",
        "code": "nhl",
        "teams": [
            "Anaheim Ducks", "Boston Bruins",
            "Buffalo Sabres", "Calgary Flames",
            "Carolina Hurricanes", "Chicago Blackhawks",
            "Colorado Avalanche", "Columbus Blue Jackets",
            "Dallas Stars", "Detroit Red Wings",
            "Edmonton Oilers", "Florida Panthers",
            "Los Angeles Kings", "Minnesota Wild",
            "Montreal Canadiens", "Nashville Predators",
            "New Jersey Devils", "New York Islanders",
            "New York Rangers", "Ottawa Senators",
            "Philadelphia Flyers", "Pittsburgh Penguins",
            "San Jose Sharks", "Seattle Kraken",
            "St. Louis Blues", "Tampa Bay Lightning",
            "Toronto Maple Leafs", "Utah Mammoth",
            "Vancouver Canucks", "Vegas Golden Knights",
            "Washington Capitals", "Winnipeg Jets"
        ]
    },
        "MLB": {
        "sport": "baseball",
        "code": "mlb",
        "teams": [
            "Arizona Diamondbacks", "Atlanta Braves",
            "Baltimore Orioles", "Boston Red Sox",
            "Chicago Cubs", "Chicago White Sox",
            "Cincinnati Reds", "Cleveland Guardians",
            "Colorado Rockies", "Detroit Tigers",
            "Houston Astros", "Kansas City Royals",
            "Los Angeles Angels", "Los Angeles Dodgers",
            "Miami Marlins", "Milwaukee Brewers",
            "Minnesota Twins", "New York Mets",
            "New York Yankees", "Philadelphia Phillies",
            "Pittsburgh Pirates", "San Diego Padres",
            "San Francisco Giants", "Seattle Mariners",
            "St. Louis Cardinals", "Tampa Bay Rays",
            "Texas Rangers", "Toronto Blue Jays",
            "Washington Nationals", "Athletics"
        ]
    },
    "CFB": {
        "sport": "football",
        "code": "college-football",
        "teams": []
    }
}

# ==========================================
# DATABASE
# ==========================================

def initialize_database():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS favorites (
                team TEXT PRIMARY KEY,
                league TEXT NOT NULL
            )
        """)

        count = conn.execute(
            "SELECT COUNT(*) FROM favorites"
        ).fetchone()[0]

        if count == 0:
            defaults = [
                ("Kansas City Chiefs", "NFL"),
                ("New Jersey Devils", "NHL"),
                ("Los Angeles Lakers", "NBA"),
                ("New York Yankees", "MLB")
            ]

            conn.executemany(
                "INSERT OR IGNORE INTO favorites VALUES (?, ?)",
                defaults
            )


def load_favorites():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT team, league FROM favorites"
        ).fetchall()

    result = {league: [] for league in LEAGUES}

    for team, league in rows:
        if league in result:
            result[league].append(team)

    return result


def save_favorites(favorites):
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM favorites")

        for league, teams in favorites.items():
            conn.executemany(
                "INSERT INTO favorites VALUES (?, ?)",
                [(team, league) for team in teams]
            )


initialize_database()


# ==========================================
# ESPN DATA SERVICES
# ==========================================

def league_url(league):
    config = LEAGUES[league]
    return f"{BASE_URL}/{config['sport']}/{config['code']}"





@st.cache_data(ttl=30)
def get_games(league, date_range=None):
    base_url = f"{league_url(league)}/scoreboard"
    raw_games = []

    if date_range:
        start_date, end_date = date_range
        current_date = start_date

        while current_date <= end_date:
            date_string = current_date.strftime("%Y%m%d")

            params = {"dates": date_string}

            if league == "CFB":
                params.update({
                    "groups": 80,
                    "limit": 100
                })

            response = requests.get(
                base_url,
                params=params,
                timeout=15
            )
            response.raise_for_status()

            raw_games.extend(
                response.json().get("events", [])
            )

            current_date += timedelta(days=1)

    else:
        params = None

        if league == "CFB":
            params = {
                "groups": 80,
                "limit": 100
            }

        response = requests.get(
            base_url,
            params=params,
            timeout=15
        )
        response.raise_for_status()
        raw_games = response.json().get("events", [])

    games = []

    for event in raw_games:
        competitions = event.get("competitions", [])
        if not competitions:
            continue

        competition = competitions[0]
        competitors = competition.get("competitors", [])

        if len(competitors) < 2:
            continue

        home_team = next(
            (team for team in competitors
             if team.get("homeAway") == "home"),
            None
        )

        away_team = next(
            (team for team in competitors
             if team.get("homeAway") == "away"),
            None
        )

        if not home_team or not away_team:
            continue

        games.append({
            "id": event.get("id"),
            "name": event.get("name", ""),
            "home": home_team.get("team", {}).get("displayName", "Unknown"),
            "away": away_team.get("team", {}).get("displayName", "Unknown"),
            "home_score": home_team.get("score", "0"),
            "away_score": away_team.get("score", "0"),
            "status": event.get("status", {}).get(
                "type", {}
            ).get("description", "Scheduled"),
            "date": event.get("date", "")
        })

    return games





@st.cache_data(ttl=3600)
def get_team_directory(league):
    """
    Retrieve ESPN's team directory.
    Supports several common ESPN response structures.
    """

    url = f"{league_url(league)}/teams"
    params = {"limit": 1000}

    if league == "CFB":
        url = (
            "https://site.web.api.espn.com/apis/site/v2/"
            "sports/football/college-football/teams"
        )

        params = {
            "limit": 700,
            "groups": 80,
            "groupType": "conference",
            "enable": "groups"
        }

    response = requests.get(
        url,
        params=params,
        timeout=15
    )
    response.raise_for_status()

    data = response.json()
    found = {}

    def walk(obj):
        if isinstance(obj, dict):
            name = obj.get("displayName") or obj.get("name")
            team_id = obj.get("id")

            if name and team_id and (
                "logos" in obj
                or "logo" in obj
                or "abbreviation" in obj
            ):
                logos = obj.get("logos", [])
                logo = obj.get("logo")

                if not logo and logos:
                    logo = logos[0].get("href")

                record = obj.get("record", {})

                if isinstance(record, list):
                    record = record[0] if record else {}

                if isinstance(record, dict):
                    record = record.get("summary", "")

                found[name] = {
                    "id": team_id,
                    "name": name,
                    "abbreviation": obj.get("abbreviation", ""),
                    "logo": logo,
                    "record": record or "Not available"
                }

            for value in obj.values():
                walk(value)

        elif isinstance(obj, list):
            for value in obj:
                walk(value)

    walk(data)

    return found


def find_team(directory, team_name):
    for name, info in directory.items():
        if name.lower() == team_name.lower():
            return info

    # Fallback for small differences in naming
    for name, info in directory.items():
        if team_name.lower() in name.lower():
            return info

    return None


@st.cache_data(ttl=15)
def get_game_summary(league, event_id):
    """
    Retrieve detailed ESPN game information.
    """

    config = LEAGUES[league]

    url = (
        "https://site.api.espn.com/apis/site/v2/"
        f"sports/{config['sport']}/{config['code']}/summary"
    )

    response = requests.get(
        url,
        params={"event": event_id},
        timeout=15
    )

    response.raise_for_status()

    return response.json()


def get_gamecast_plays(summary):
    """
    Extract available play-by-play information.
    """

    plays = summary.get("plays", [])

    if isinstance(plays, dict):
        plays = plays.get("items", [])

    return plays if isinstance(plays, list) else []


def get_gamecast_situation(summary):
    """
    Extract the live game situation when available.
    """

    header = summary.get("header", {})
    competitions = header.get("competitions", [])

    if competitions:
        situation = competitions[0].get("situation", {})
        if situation:
            return situation

    return summary.get("situation", {})

def get_gamecast_diagram(league):
    """Return a sport-specific SVG diagram."""

    diagrams = {
        "NBA": """
        <svg viewBox="0 0 900 480" width="100%" xmlns="http://www.w3.org/2000/svg">
            <rect x="5" y="5" width="890" height="470" rx="12" fill="#c88d55" stroke="#ffffff" stroke-width="5"/>
            <rect x="5" y="5" width="890" height="470" fill="none" stroke="#603b20" stroke-width="3"/>
            <line x1="450" y1="5" x2="450" y2="475" stroke="#ffffff" stroke-width="4"/>
            <circle cx="450" cy="240" r="65" fill="none" stroke="#ffffff" stroke-width="4"/>
            <rect x="5" y="140" width="190" height="200" fill="none" stroke="#ffffff" stroke-width="4"/>
            <rect x="705" y="140" width="190" height="200" fill="none" stroke="#ffffff" stroke-width="4"/>
            <path d="M 5 75 Q 270 240 5 405" fill="none" stroke="#ffffff" stroke-width="4"/>
            <path d="M 895 75 Q 630 240 895 405" fill="none" stroke="#ffffff" stroke-width="4"/>
            <circle cx="65" cy="240" r="15" fill="none" stroke="#ffffff" stroke-width="4"/>
            <circle cx="835" cy="240" r="15" fill="none" stroke="#ffffff" stroke-width="4"/>
            <text x="450" y="35" fill="#ffffff" font-size="20" text-anchor="middle">BASKETBALL COURT</text>
        </svg>
        """,

        "NFL": """
        <svg viewBox="0 0 900 360" width="100%" xmlns="http://www.w3.org/2000/svg">
            <rect x="5" y="5" width="890" height="350" rx="10" fill="#247443" stroke="#ffffff" stroke-width="5"/>
            <rect x="5" y="5" width="85" height="350" fill="#174f30"/>
            <rect x="810" y="5" width="85" height="350" fill="#174f30"/>
            <g stroke="#ffffff" stroke-width="3" opacity="0.9">
                <line x1="90" y1="5" x2="90" y2="355"/>
                <line x1="162" y1="5" x2="162" y2="355"/>
                <line x1="234" y1="5" x2="234" y2="355"/>
                <line x1="306" y1="5" x2="306" y2="355"/>
                <line x1="378" y1="5" x2="378" y2="355"/>
                <line x1="450" y1="5" x2="450" y2="355"/>
                <line x1="522" y1="5" x2="522" y2="355"/>
                <line x1="594" y1="5" x2="594" y2="355"/>
                <line x1="666" y1="5" x2="666" y2="355"/>
                <line x1="738" y1="5" x2="738" y2="355"/>
                <line x1="810" y1="5" x2="810" y2="355"/>
            </g>
            <g stroke="#ffffff" stroke-width="2" opacity="0.8">
                <path d="M90 125 h720 M90 235 h720"/>
                <path d="M90 145 h720 M90 215 h720" stroke-dasharray="5 8"/>
            </g>
            <text x="450" y="190" fill="#ffffff" font-size="27" text-anchor="middle" font-weight="bold">FOOTBALL FIELD</text>
            <text x="47" y="185" fill="#ffffff" font-size="16" text-anchor="middle" transform="rotate(-90 47 185)">END ZONE</text>
            <text x="853" y="185" fill="#ffffff" font-size="16" text-anchor="middle" transform="rotate(90 853 185)">END ZONE</text>
        </svg>
        """,

        "CFB": """
        <svg viewBox="0 0 900 360" width="100%" xmlns="http://www.w3.org/2000/svg">
            <rect x="5" y="5" width="890" height="350" rx="10" fill="#247443" stroke="#ffffff" stroke-width="5"/>
            <rect x="5" y="5" width="85" height="350" fill="#174f30"/>
            <rect x="810" y="5" width="85" height="350" fill="#174f30"/>
            <g stroke="#ffffff" stroke-width="3" opacity="0.9">
                <line x1="90" y1="5" x2="90" y2="355"/>
                <line x1="162" y1="5" x2="162" y2="355"/>
                <line x1="234" y1="5" x2="234" y2="355"/>
                <line x1="306" y1="5" x2="306" y2="355"/>
                <line x1="378" y1="5" x2="378" y2="355"/>
                <line x1="450" y1="5" x2="450" y2="355"/>
                <line x1="522" y1="5" x2="522" y2="355"/>
                <line x1="594" y1="5" x2="594" y2="355"/>
                <line x1="666" y1="5" x2="666" y2="355"/>
                <line x1="738" y1="5" x2="738" y2="355"/>
                <line x1="810" y1="5" x2="810" y2="355"/>
            </g>
            <g stroke="#ffffff" stroke-width="2" opacity="0.8">
                <path d="M90 125 h720 M90 235 h720"/>
                <path d="M90 145 h720 M90 215 h720" stroke-dasharray="5 8"/>
            </g>
            <text x="450" y="190" fill="#ffffff" font-size="27" text-anchor="middle" font-weight="bold">COLLEGE FOOTBALL</text>
            <text x="47" y="185" fill="#ffffff" font-size="16" text-anchor="middle" transform="rotate(-90 47 185)">END ZONE</text>
            <text x="853" y="185" fill="#ffffff" font-size="16" text-anchor="middle" transform="rotate(90 853 185)">END ZONE</text>
        </svg>
        """,

        "NHL": """
        <svg viewBox="0 0 900 450" width="100%" xmlns="http://www.w3.org/2000/svg">
            <rect x="5" y="5" width="890" height="440" rx="100" fill="#eaf5fb" stroke="#c8d9e5" stroke-width="8"/>
            <line x1="300" y1="8" x2="300" y2="442" stroke="#d64242" stroke-width="7"/>
            <line x1="600" y1="8" x2="600" y2="442" stroke="#d64242" stroke-width="7"/>
            <line x1="450" y1="8" x2="450" y2="442" stroke="#3478c7" stroke-width="8"/>
            <circle cx="450" cy="225" r="75" fill="none" stroke="#3478c7" stroke-width="5"/>
            <circle cx="150" cy="115" r="55" fill="none" stroke="#d64242" stroke-width="4"/>
            <circle cx="150" cy="335" r="55" fill="none" stroke="#d64242" stroke-width="4"/>
            <circle cx="750" cy="115" r="55" fill="none" stroke="#d64242" stroke-width="4"/>
            <circle cx="750" cy="335" r="55" fill="none" stroke="#d64242" stroke-width="4"/>
            <text x="450" y="35" fill="#24506b" font-size="20" text-anchor="middle">HOCKEY RINK</text>
        </svg>
        """,

        "MLB": """
        <svg viewBox="0 0 900 520" width="100%" xmlns="http://www.w3.org/2000/svg">
            <rect x="5" y="5" width="890" height="510" rx="12" fill="#267443" stroke="#ffffff" stroke-width="5"/>
            <path d="M450 435 L170 165 Q450 -35 730 165 Z" fill="#b98250" stroke="#ffffff" stroke-width="5"/>
            <path d="M450 435 L170 165 M450 435 L730 165" stroke="#ffffff" stroke-width="5"/>
            <path d="M450 435 L450 165" stroke="#ffffff" stroke-width="3" stroke-dasharray="8 8"/>
            <rect x="430" y="415" width="40" height="40" transform="rotate(45 450 435)" fill="#ffffff"/>
            <rect x="155" y="150" width="28" height="28" transform="rotate(45 169 164)" fill="#ffffff"/>
            <rect x="716" y="150" width="28" height="28" transform="rotate(45 730 164)" fill="#ffffff"/>
            <rect x="436" y="150" width="28" height="28" transform="rotate(45 450 164)" fill="#ffffff"/>
            <circle cx="450" cy="290" r="48" fill="#b98250" stroke="#ffffff" stroke-width="3"/>
            <text x="450" y="35" fill="#ffffff" font-size="22" text-anchor="middle">BASEBALL DIAMOND</text>
        </svg>
        """
    }

    return diagrams.get(league, "<p>Game diagram unavailable.</p>")


def get_gamecast_situation_details(summary):
    """Collect readable live situation fields from ESPN data."""

    situation = get_gamecast_situation(summary)

    details = []

    def walk(obj, prefix=""):
        if isinstance(obj, dict):
            for key, value in obj.items():
                label = f"{prefix} {key}".strip()

                if isinstance(value, (str, int, float, bool)):
                    if value not in ("", None, False):
                        details.append((label, str(value)))

                elif isinstance(value, dict):
                    walk(value, label)

        elif isinstance(obj, list):
            for index, value in enumerate(obj[:5]):
                if isinstance(value, (dict, list)):
                    walk(value, f"{prefix} {index + 1}")

    walk(situation)

    # Remove duplicate labels and keep the display compact.
    cleaned = []
    seen = set()

    for label, value in details:
        key = (label.lower(), value)
        if key not in seen:
            seen.add(key)
            cleaned.append((label, value))

    return cleaned[:14]


def get_gamecast_scoring_plays(summary):
    """Return scoring plays when ESPN provides them."""

    scoring_plays = summary.get("scoringPlays", [])

    if isinstance(scoring_plays, dict):
        scoring_plays = scoring_plays.get("items", [])

    return scoring_plays if isinstance(scoring_plays, list) else []


def get_gamecast_player_groups(summary):
    """Return player statistics grouped by team."""

    boxscore = summary.get("boxscore", {})
    groups = boxscore.get("players", [])

    return groups if isinstance(groups, list) else []


def display_gamecast_diagram(league):
    """Display the diagram for the selected league."""

    diagram = get_gamecast_diagram(league)

    st.markdown(
        f"""
        <div style="
            width:100%;
            background:#111827;
            border-radius:14px;
            padding:12px;
            margin:8px 0 18px 0;
        ">
            {diagram}
        </div>
        """,
        unsafe_allow_html=True
    )

def display_live_gamecast_diagram(league, situation, summary):
    """Display a live football field using ESPN's reported yard-line data."""

    if league not in ("NFL", "CFB"):
        display_gamecast_diagram(league)
        return

    if not isinstance(situation, dict):
        display_gamecast_diagram(league)
        return

    yard_line = situation.get("yardLine")

    try:
        yard_line = float(yard_line)
    except (TypeError, ValueError):
        display_gamecast_diagram(league)
        return

    if not 0 <= yard_line <= 100:
        display_gamecast_diagram(league)
        return

    # Convert ESPN's yard-line value into a position on the diagram.
    marker_x = 50 + (yard_line - 50) * 0.9

    down = situation.get("down")
    distance = situation.get("distance")
    down_text = situation.get("downDistanceText")

    if not down_text and down is not None:
        down_text = f"{down}{'st' if down == 1 else 'nd' if down == 2 else 'rd' if down == 3 else 'th'} & {distance if distance is not None else '?'}"

    possession = situation.get("possession")
    possession_name = "Unknown"

    competitors = (
        summary.get("header", {})
        .get("competitions", [{}])[0]
        .get("competitors", [])
    )

    for competitor in competitors:
        team = competitor.get("team", {})
        if str(team.get("id")) == str(possession):
            possession_name = team.get("displayName", "Unknown")
            break

    if possession_name == "Unknown" and possession:
        possession_name = str(possession)

    last_play = situation.get("lastPlay", {})
    if isinstance(last_play, dict):
        last_play_text = last_play.get("text", "Waiting for the next play")
    else:
        last_play_text = str(last_play) if last_play else "Waiting for the next play"

    import html

    safe_down = html.escape(str(down_text or "Situation unavailable"))
    safe_possession = html.escape(str(possession_name))
    safe_yard = html.escape(str(int(yard_line)))
    safe_play = html.escape(str(last_play_text))

    field_svg = f"""
    <div style="background:#102719;padding:18px;border-radius:12px;margin:12px 0;">
        <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;color:white;margin-bottom:12px;">
            <div>
                <div style="font-size:12px;color:#b7d5c1;">LIVE DOWN & DISTANCE</div>
                <div style="font-size:25px;font-weight:800;">{safe_down}</div>
            </div>
            <div>
                <div style="font-size:12px;color:#b7d5c1;">POSSESSION</div>
                <div style="font-size:18px;font-weight:700;">{safe_possession}</div>
            </div>
            <div>
                <div style="font-size:12px;color:#b7d5c1;">ESPN YARD-LINE VALUE</div>
                <div style="font-size:25px;font-weight:800;">{safe_yard}</div>
            </div>
        </div>

        <svg viewBox="0 0 1000 390" width="100%" role="img"
             aria-label="Football field with live yard-line marker">
            <rect x="35" y="35" width="930" height="320"
                  rx="5" fill="#247442" stroke="white" stroke-width="4"/>
            <rect x="35" y="35" width="90" height="320" fill="#174e31"/>
            <rect x="875" y="35" width="90" height="320" fill="#174e31"/>

            {''.join(
                f'<line x1="{125 + i * 72}" y1="35" x2="{125 + i * 72}" y2="355" stroke="white" stroke-width="2" opacity="0.8"/>'
                for i in range(11)
            )}

            {''.join(
                f'<line x1="{125 + i * 72}" y1="145" x2="{125 + i * 72}" y2="245" stroke="white" stroke-width="2" opacity="0.6"/>'
                for i in range(11)
            )}

            <text x="80" y="205" fill="white" font-size="20"
                  text-anchor="middle" transform="rotate(-90 80 205)">END ZONE</text>
            <text x="920" y="205" fill="white" font-size="20"
                  text-anchor="middle" transform="rotate(90 920 205)">END ZONE</text>

            <line x1="{35 + marker_x * 9.3}" y1="35"
                  x2="{35 + marker_x * 9.3}" y2="355"
                  stroke="#ffdf00" stroke-width="5" stroke-dasharray="12 7"/>

            <circle cx="{35 + marker_x * 9.3}" cy="195" r="17"
                    fill="#ffdf00" stroke="white" stroke-width="4"/>
            <text x="{35 + marker_x * 9.3}" y="201"
                  text-anchor="middle" font-size="17"
                  font-weight="bold" fill="#142014">X</text>

            <text x="500" y="24" fill="white" font-size="16"
                  text-anchor="middle">LIVE LINE OF SCRIMMAGE INDICATOR</text>
        </svg>

        <div style="color:white;font-size:13px;margin-top:8px;">
            <strong>Latest play:</strong> {safe_play}
        </div>
        <div style="color:#b7d5c1;font-size:11px;margin-top:5px;">
            Marker uses ESPN's reported yard-line value. It is an approximate
            visual indicator, not player tracking.
        </div>
    </div>
    """

    st.markdown(field_svg, unsafe_allow_html=True)


def _live_find_value(data, wanted_keys):
    """Search nested ESPN data for a matching field."""
    wanted = {
        str(key).lower().replace("_", "")
        for key in wanted_keys
    }

    if isinstance(data, dict):
        for key, value in data.items():
            normalized = str(key).lower().replace("_", "")

            if normalized in wanted and value is not None:
                return value

        for value in data.values():
            found = _live_find_value(value, wanted_keys)

            if found is not None:
                return found

    elif isinstance(data, list):
        for item in data:
            found = _live_find_value(item, wanted_keys)

            if found is not None:
                return found

    return None


def _live_display_value(value, default="N/A"):
    if value is None or value == "":
        return default

    if isinstance(value, bool):
        return default

    return str(value)


def _live_get_status(summary):
    """Get the current event status, not an old play's status."""
    competitions = (
        summary.get("header", {})
        .get("competitions", [])
    )

    if competitions:
        return competitions[0].get("status", {}) or {}

    return {}


def _live_get_period_clock(summary):
    """Read the current period and clock from the event header."""
    status = _live_get_status(summary)
    situation = get_gamecast_situation(summary)

    if not isinstance(situation, dict):
        situation = {}

    period = status.get("period")
    clock = status.get("displayClock")

    # Use situation only as a fallback.
    if period is None:
        period = situation.get("period")

    if not clock:
        clock = situation.get("displayClock")

    if not clock:
        clock = situation.get("clock")

    return period, clock


def _live_get_competitors(summary):
    competitions = (
        summary.get("header", {})
        .get("competitions", [])
    )

    if competitions:
        competitors = competitions[0].get("competitors", [])

        if competitors:
            return competitors

    teams = (
        summary.get("boxscore", {})
        .get("teams", [])
    )

    return teams if isinstance(teams, list) else []


def _live_get_team_name(summary, team_id):
    if team_id is None or isinstance(team_id, bool):
        return "Not available"

    for competitor in _live_get_competitors(summary):
        team = competitor.get("team", {})

        current_id = (
            competitor.get("id")
            or team.get("id")
        )

        if str(current_id) == str(team_id):
            return (
                team.get("displayName")
                or team.get("name")
                or competitor.get("displayName")
                or "Unknown"
            )

    return "Not available"


def _live_get_recent_play(summary):
    plays = get_gamecast_plays(summary)

    if not plays:
        return "Live game data updating..."

    latest = plays[-1]

    if isinstance(latest, dict):
        return (
            latest.get("text")
            or latest.get("shortText")
            or latest.get("description")
            or "Live game data updating..."
        )

    return str(latest)


def _live_get_team_statistics(summary):
    """Return readable boxscore statistics for each team."""
    teams = (
        summary.get("boxscore", {})
        .get("teams", [])
    )

    results = []

    if not isinstance(teams, list):
        return results

    for team_entry in teams:
        team_info = team_entry.get("team", {})

        team_name = (
            team_info.get("displayName")
            or team_info.get("name")
            or team_entry.get("displayName")
            or "Team"
        )

        statistics = team_entry.get("statistics", [])

        team_stats = []

        if isinstance(statistics, list):
            for stat in statistics:
                if not isinstance(stat, dict):
                    continue

                name = (
                    stat.get("label")
                    or stat.get("displayName")
                    or stat.get("name")
                    or stat.get("abbreviation")
                )

                value = stat.get("displayValue")

                if value is None:
                    value = stat.get("value")

                if name and value is not None:
                    team_stats.append((str(name), str(value)))

        results.append({
            "team": team_name,
            "stats": team_stats
        })

    return results


def _live_get_situation_value(situation, keys):
    if not isinstance(situation, dict):
        return None

    return _live_find_value(situation, keys)


def display_multi_sport_live_diagram(league, summary):
    """
    Live sport-specific Gamecast visualizations.
    Uses the current event status for period and clock.
    """

    import streamlit.components.v1 as components

    if league in ("NFL", "CFB"):
        situation = get_gamecast_situation(summary)

        display_live_gamecast_diagram(
            league,
            situation,
            summary
        )
        return

    situation = get_gamecast_situation(summary)

    if not isinstance(situation, dict):
        situation = {}

    period, clock = _live_get_period_clock(summary)

    recent_play = _live_get_recent_play(summary)

    # Never use a Boolean possession value as a team name.
    possession = situation.get("possession")

    if possession is None:
        possession = situation.get("possessionTeamId")

    if isinstance(possession, bool):
        possession = None

    possession_name = _live_get_team_name(
        summary,
        possession
    )

    team_statistics = _live_get_team_statistics(summary)

    # ======================================
    # NBA
    # ======================================

    if league == "NBA":

        shot_clock = _live_get_situation_value(
            situation,
            ["shotClock", "shotclock"]
        )

        if isinstance(shot_clock, bool):
            shot_clock = None

        svg = """
        <svg viewBox="0 0 900 480"
             width="100%"
             xmlns="http://www.w3.org/2000/svg">

            <rect width="900" height="480"
                  rx="18" fill="#bd7845"/>

            <rect x="25" y="25" width="850" height="430"
                  fill="#d99b63" stroke="#ffffff"
                  stroke-width="5"/>

            <line x1="450" y1="25" x2="450" y2="455"
                  stroke="white" stroke-width="4"/>

            <circle cx="450" cy="240" r="65"
                    fill="none" stroke="white" stroke-width="4"/>

            <rect x="25" y="145" width="170" height="190"
                  fill="none" stroke="white" stroke-width="4"/>

            <rect x="705" y="145" width="170" height="190"
                  fill="none" stroke="white" stroke-width="4"/>

            <path d="M195 100 Q330 240 195 380"
                  fill="none" stroke="white" stroke-width="4"/>

            <path d="M705 100 Q570 240 705 380"
                  fill="none" stroke="white" stroke-width="4"/>

            <circle cx="80" cy="240" r="28"
                    fill="none" stroke="white" stroke-width="4"/>

            <circle cx="820" cy="240" r="28"
                    fill="none" stroke="white" stroke-width="4"/>

            <path d="M80 212 L80 268 M52 240 L108 240"
                  stroke="white" stroke-width="3"/>

            <path d="M820 212 L820 268 M792 240 L848 240"
                  stroke="white" stroke-width="3"/>

            <text x="450" y="70" fill="white"
                  font-size="23" text-anchor="middle"
                  font-weight="bold">NBA GAMECAST</text>
        </svg>
        """

        components.html(
            svg,
            height=500,
            scrolling=False
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "QUARTER",
            _live_display_value(period)
        )

        col2.metric(
            "GAME CLOCK",
            _live_display_value(clock)
        )

        col3.metric(
            "SHOT CLOCK",
            _live_display_value(shot_clock)
        )

        st.markdown("### POSSESSION")
        st.write(possession_name)

    # ======================================
    # NHL
    # ======================================

    elif league == "NHL":

        penalties = _live_get_situation_value(
            situation,
            ["penalties", "penaltyMinutes"]
        )

        power_play = _live_get_situation_value(
            situation,
            ["powerPlay", "powerPlayTime"]
        )

        svg = """
        <svg viewBox="0 0 900 480"
             width="100%"
             xmlns="http://www.w3.org/2000/svg">

            <rect width="900" height="480"
                  rx="18" fill="#dceaf3"/>

            <rect x="25" y="35" width="850" height="410"
                  rx="115" fill="#f8fcff"
                  stroke="#d52b36" stroke-width="7"/>

            <line x1="450" y1="35" x2="450" y2="445"
                  stroke="#d52b36" stroke-width="5"/>

            <line x1="300" y1="35" x2="300" y2="445"
                  stroke="#2465c5" stroke-width="5"/>

            <line x1="600" y1="35" x2="600" y2="445"
                  stroke="#2465c5" stroke-width="5"/>

            <circle cx="450" cy="240" r="65"
                    fill="none" stroke="#2465c5"
                    stroke-width="4"/>

            <circle cx="180" cy="140" r="48"
                    fill="none" stroke="#d52b36"
                    stroke-width="4"/>

            <circle cx="180" cy="340" r="48"
                    fill="none" stroke="#d52b36"
                    stroke-width="4"/>

            <circle cx="720" cy="140" r="48"
                    fill="none" stroke="#d52b36"
                    stroke-width="4"/>

            <circle cx="720" cy="340" r="48"
                    fill="none" stroke="#d52b36"
                    stroke-width="4"/>

            <rect x="25" y="190" width="30" height="100"
                  fill="#d52b36"/>

            <rect x="845" y="190" width="30" height="100"
                  fill="#2465c5"/>

            <text x="450" y="75" fill="#172b43"
                  font-size="23" text-anchor="middle"
                  font-weight="bold">NHL GAMECAST</text>
        </svg>
        """

        components.html(
            svg,
            height=500,
            scrolling=False
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "PERIOD",
            _live_display_value(period)
        )

        col2.metric(
            "GAME CLOCK",
            _live_display_value(clock)
        )

        col3.metric(
            "PENALTIES",
            _live_display_value(penalties)
        )

        st.markdown("### POWER PLAY")
        st.write(_live_display_value(power_play))

        st.markdown("### POSSESSION")
        st.write(possession_name)

    # ======================================
    # MLB
    # ======================================

    elif league == "MLB":

        balls = _live_get_situation_value(
            situation,
            ["balls", "ballCount"]
        )

        strikes = _live_get_situation_value(
            situation,
            ["strikes", "strikeCount"]
        )

        outs = _live_get_situation_value(
            situation,
            ["outs", "outCount"]
        )

        inning = _live_get_situation_value(
            situation,
            ["inning", "period"]
        )

        inning_state = _live_get_situation_value(
            situation,
            ["inningState", "halfInning"]
        )

        if inning is None:
            inning = period

        def base_is_occupied(value):
            if isinstance(value, bool):
                return value

            if isinstance(value, dict):
                return bool(value)

            if isinstance(value, str):
                return value.lower() not in (
                    "", "false", "none", "null", "0"
                )

            return bool(value)

        first = _live_get_situation_value(
            situation,
            ["onFirst", "firstBaseOccupied"]
        )

        second = _live_get_situation_value(
            situation,
            ["onSecond", "secondBaseOccupied"]
        )

        third = _live_get_situation_value(
            situation,
            ["onThird", "thirdBaseOccupied"]
        )

        first_on = base_is_occupied(first)
        second_on = base_is_occupied(second)
        third_on = base_is_occupied(third)

        first_fill = "#e33b35" if first_on else "#ffffff"
        second_fill = "#e33b35" if second_on else "#ffffff"
        third_fill = "#e33b35" if third_on else "#ffffff"

        svg = f"""
        <svg viewBox="0 0 900 520"
             width="100%"
             xmlns="http://www.w3.org/2000/svg">

            <rect width="900" height="520"
                  rx="18" fill="#267b42"/>

            <path d="M450 80 L770 260 L450 455 L130 260 Z"
                  fill="#b47b48" stroke="white"
                  stroke-width="5"/>

            <path d="M450 110 L735 260 L450 420 L165 260 Z"
                  fill="#c99a62" stroke="white"
                  stroke-width="3"/>

            <path d="M450 115 L450 405"
                  stroke="white" stroke-width="3"/>

            <path d="M170 260 L730 260"
                  stroke="white" stroke-width="3"/>

            <rect x="433" y="65" width="34" height="34"
                  transform="rotate(45 450 82)"
                  fill="{second_fill}" stroke="#ffffff"
                  stroke-width="4"/>

            <rect x="752" y="243" width="34" height="34"
                  transform="rotate(45 769 260)"
                  fill="{first_fill}" stroke="#ffffff"
                  stroke-width="4"/>

            <rect x="433" y="405" width="34" height="34"
                  transform="rotate(45 450 422)"
                  fill="{third_fill}" stroke="#ffffff"
                  stroke-width="4"/>

            <circle cx="450" cy="260" r="14"
                    fill="#ffffff"/>

            <text x="450" y="40" fill="white"
                  font-size="23" text-anchor="middle"
                  font-weight="bold">MLB GAMECAST</text>

            <text x="450" y="490" fill="white"
                  font-size="17" text-anchor="middle">
                RED BASE = RUNNER ON BASE
            </text>
        </svg>
        """

        components.html(
            svg,
            height=540,
            scrolling=False
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "INNING",
            _live_display_value(inning)
        )

        col2.metric(
            "HALF",
            _live_display_value(inning_state)
        )

        col3.metric(
            "OUTS",
            _live_display_value(outs)
        )

        col4.metric(
            "COUNT",
            f"{_live_display_value(balls, '0')}-"
            f"{_live_display_value(strikes, '0')}"
        )

        st.markdown("### BASE RUNNERS")

        base_col1, base_col2, base_col3 = st.columns(3)

        base_col1.metric(
            "FIRST BASE",
            "OCCUPIED" if first_on else "EMPTY"
        )

        base_col2.metric(
            "SECOND BASE",
            "OCCUPIED" if second_on else "EMPTY"
        )

        base_col3.metric(
            "THIRD BASE",
            "OCCUPIED" if third_on else "EMPTY"
        )

    # ======================================
    # TEAM STATISTICS
    # ======================================

    st.markdown("### LIVE TEAM STATISTICS")

    if team_statistics:
        for team in team_statistics:
            with st.expander(team["team"]):
                if team["stats"]:
                    for name, value in team["stats"]:
                        st.write(f"**{name}:** {value}")
                else:
                    st.write(
                        "ESPN has not supplied team statistics "
                        "for this event."
                    )
    else:
        st.info("Team statistics are not available yet.")

    # ======================================
    # LAST PLAY
    # ======================================

    st.markdown("### LAST PLAY")
    st.info(str(recent_play))

@st.cache_data(ttl=900)
def get_standings(league):
    config = LEAGUES[league]

    url = (
        "https://site.api.espn.com/apis/v2/sports/"
        f"{config['sport']}/{config['code']}/standings"
    )

    response = requests.get(url, timeout=15)
    response.raise_for_status()

    data = response.json()
    standings = []

    def walk(obj, group_name="League"):
        if isinstance(obj, dict):

            current_group = (
                obj.get("name")
                or obj.get("displayName")
                or group_name
            )

            entries = obj.get("entries", [])

            for entry in entries:
                team = entry.get("team", {})

                if not team:
                    continue

                stats = {}

                for stat in entry.get("stats", []):
                    key = (
                        stat.get("abbreviation")
                        or stat.get("name")
                        or stat.get("type")
                        or ""
                    ).lower()

                    value = stat.get("displayValue")

                    if value is None:
                        value = stat.get("value", "")

                    stats[key] = value

                standings.append({
                    "Group": current_group,
                    "Team": team.get(
                        "displayName", "Unknown"
                    ),
                    "W": stats.get("w", stats.get("wins", "")),
                    "L": stats.get("l", stats.get("losses", "")),
                    "T/OTL": stats.get(
                        "t", stats.get("otl", "")
                    ),
                    "PCT": stats.get(
                        "pct", stats.get("winpercent", "")
                    ),
                    "GB": stats.get("gb", ""),
                    "STRK": stats.get(
                        "strk", stats.get("streak", "")
                    )
                })

            for key, value in obj.items():
                if key != "entries":
                    walk(value, current_group)

        elif isinstance(obj, list):
            for item in obj:
                walk(item, group_name)

    walk(data)

    # Remove duplicate teams
    unique = {}

    for team in standings:
        unique[team["Team"]] = team

    return list(unique.values())

# ==========================================
# VERSION 0.6 - EXTRA ESPN DATA SERVICES
# ==========================================

@st.cache_data(ttl=900)
def get_team_news(league, team_id=None):
    config = LEAGUES[league]

    if team_id:
        url = (
            f"{BASE_URL}/{config['sport']}/"
            f"{config['code']}/teams/{team_id}/news"
        )
    else:
        url = (
            f"{BASE_URL}/{config['sport']}/"
            f"{config['code']}/news"
        )

    response = requests.get(
        url,
        params={"limit": 20},
        timeout=15
    )
    response.raise_for_status()

    articles = response.json().get("articles", [])
    results = []

    for article in articles:
        links = article.get("links", {})
        web_link = links.get("web", {})

        if isinstance(web_link, dict):
            article_url = web_link.get("href", "")
        else:
            article_url = ""

        results.append({
            "title": article.get("headline", "Untitled"),
            "description": article.get(
                "description", "No summary available."
            ),
            "date": article.get("published", ""),
            "url": article_url
        })

    return results


@st.cache_data(ttl=900)
def get_team_stats(league, team_id):
    config = LEAGUES[league]

    url = (
        f"{BASE_URL}/{config['sport']}/"
        f"{config['code']}/teams/{team_id}/statistics"
    )

    response = requests.get(url, timeout=15)
    response.raise_for_status()

    data = response.json()
    results = []

    def walk(obj, category="Team Statistics"):
        if isinstance(obj, dict):

            current_category = (
                obj.get("displayName")
                or obj.get("name")
                or category
            )

            stats = obj.get("stats", [])

            if isinstance(stats, list):
                for stat in stats:
                    if not isinstance(stat, dict):
                        continue

                    name = (
                        stat.get("displayName")
                        or stat.get("name")
                        or stat.get("abbreviation")
                    )

                    value = stat.get("displayValue")

                    if value is None:
                        value = stat.get("value")

                    if name and value is not None:
                        results.append({
                            "Category": current_category,
                            "Statistic": name,
                            "Value": value
                        })

            for key, value in obj.items():
                if key != "stats":
                    walk(value, current_category)

        elif isinstance(obj, list):
            for item in obj:
                walk(item, category)

    walk(data)

    unique = {}
    for item in results:
        key = (
            item["Category"],
            item["Statistic"]
        )
        unique[key] = item

    return list(unique.values())


@st.cache_data(ttl=1800)
def get_team_roster(league, team_id):
    config = LEAGUES[league]

    url = (
        f"{BASE_URL}/{config['sport']}/"
        f"{config['code']}/teams/{team_id}"
    )

    response = requests.get(
        url,
        params={"enable": "roster"},
        timeout=15
    )
    response.raise_for_status()

    data = response.json()
    players = {}

    def walk(obj):
        if isinstance(obj, dict):

            player_id = obj.get("id")
            name = (
                obj.get("fullName")
                or obj.get("displayName")
            )

            position = obj.get("position", {})

            if isinstance(position, dict):
                position_name = (
                    position.get("displayName")
                    or position.get("abbreviation")
                    or "Unknown"
                )
            else:
                position_name = position or "Unknown"

            if (
                player_id
                and name
                and (
                    "position" in obj
                    or "jersey" in obj
                )
            ):
                players[str(player_id)] = {
                    "id": str(player_id),
                    "name": name,
                    "position": position_name,
                    "jersey": obj.get("jersey", ""),
                    "height": obj.get("displayHeight", ""),
                    "weight": obj.get("displayWeight", "")
                }

            for value in obj.values():
                walk(value)

        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    walk(data)

    return list(players.values())



@st.cache_data(ttl=1800)
def get_player_profile(league, player_id):
    config = LEAGUES[league]

    url = (
        f"https://site.web.api.espn.com/apis/common/v3/"
        f"sports/{config['sport']}/{config['code']}/"
        f"athletes/{player_id}"
    )

    response = requests.get(url, timeout=15)
    response.raise_for_status()

    data = response.json()

    athlete = data.get("athlete", data)

    if isinstance(athlete, list):
        athlete = athlete[0] if athlete else {}

    return athlete




def standings_percentage(team):
    pct = team.get("PCT", "")

    try:
        if isinstance(pct, str):
            pct = pct.replace("%", "").strip()

        pct = float(pct)

        if pct > 1:
            pct /= 100

        return pct

    except (ValueError, TypeError):
        try:
            wins = float(team.get("W", 0) or 0)
            losses = float(team.get("L", 0) or 0)
            ties = float(team.get("T/OTL", 0) or 0)

            total = wins + losses + ties

            if total:
                return (wins + (ties * 0.5)) / total

        except (ValueError, TypeError):
            pass

    return None


def get_team_season_record(league, team_name, standings=None):
    if standings is None:
        standings = get_standings(league)

    for team in standings:
        standings_name = team.get("Team", "")

        if team_name.lower() == standings_name.lower():
            wins = team.get("W", "—")
            losses = team.get("L", "—")
            extra = team.get("T/OTL", "")

            if league == "NHL":
                return f"{wins}-{losses}-{extra or 0}"

            if league == "NFL" and str(extra) not in ("", "0"):
                return f"{wins}-{losses}-{extra}"

            return f"{wins}-{losses}"

    return "Not available"

# ==========================================
# UI STYLING
# ==========================================

st.markdown("""

<style>
/* VERSION 0.6 - DASHBOARD REDESIGN */

.stApp {
    background:
        radial-gradient(
            circle at top right,
            #1b2c43 0%,
            #0b0e14 45%
        );
    color: #f5f7fa;
}

[data-testid="stSidebar"] {
    background: #101722;
    border-right: 1px solid #263449;
}

h1 {
    font-weight: 850 !important;
    letter-spacing: -1px !important;
}

h2, h3 {
    font-weight: 750 !important;
}

.stButton > button,
.stLinkButton > a {
    background: #d92332;
    color: white;
    border: none;
    border-radius: 9px;
    font-weight: 700;
    transition: 0.2s;
}

.stButton > button:hover,
.stLinkButton > a:hover {
    background: #a91524;
    color: white;
    border: none;
}

[data-testid="stMetric"] {
    background: linear-gradient(
        145deg,
        #192638,
        #111925
    );
    border: 1px solid #34445c;
    border-radius: 14px;
    padding: 18px;
}

[data-testid="stDataFrame"] {
    border: 1px solid #34445c;
    border-radius: 12px;
    overflow: hidden;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(21, 29, 42, 0.85);
    border-color: #34445c !important;
    border-radius: 14px;
}

.stSelectbox label,
.stMultiSelect label {
    font-weight: 700;
}

.favorite-label {
    color: #ff4545;
    font-weight: 800;
}

hr {
    border-color: #34445c;
}

</style>

<style>
.stApp {
    background: #0b0e14;
    color: #f5f5f5;
}

[data-testid="stSidebar"] {
    background: #111722;
}

h1, h2, h3 {
    letter-spacing: 0.5px;
}

[data-testid="stMetric"] {
    background: #151d2a;
    padding: 15px;
    border-radius: 12px;
    border: 1px solid #263449;
}

.team-card {
    background: #151d2a;
    padding: 18px;
    border-radius: 12px;
    border: 1px solid #263449;
    margin-bottom: 12px;
}

.favorite-label {
    color: #ff4545;
    font-weight: bold;
    font-size: 12px;
    letter-spacing: 1px;
}

.muted {
    color: #929daf;
}
</style>
""", unsafe_allow_html=True)

# ==========================================
# SIDEBAR
# ==========================================

favorites = load_favorites()

st.sidebar.title("ULTIMATE SPORTS")
st.sidebar.caption("YOUR SPORTS COMMAND CENTER")


page = st.sidebar.radio(
    "NAVIGATION",
    [
        "Home",
    "Live Scores",
    "Gamecast",
    "Standings",
    "Team Central",
    "Upcoming Games",
    "Manage Favorites",
    "Team News",
    "Team Statistics",
    "Worst Teams",
    "Player Profiles"
]
)


st.sidebar.divider()
st.sidebar.subheader("YOUR TEAMS")

favorite_count = sum(
    len(teams) for teams in favorites.values()
)

st.sidebar.metric("Favorite Teams", favorite_count)

for league, teams in favorites.items():
    if teams:
        st.sidebar.caption(league)
        for team in teams:
            st.sidebar.write(team)

# ==========================================
# HEADER
# ==========================================

st.title("ULTIMATE SPORTS")
st.caption("Sports coverage. Statistics. Your teams.")


# ==========================================
# HOME
# ==========================================

if page == "Home":

    st.header("Your Sports Center")
    st.write("Your favorite teams, all in one place.")

    if favorite_count == 0:
        st.info("Add your favorite teams to get started.")

    for league, teams in favorites.items():
        if not teams:
            continue

        st.subheader(league)

        try:
            directory = get_team_directory(league)
        except requests.RequestException:
            directory = {}

        try:
            season_standings = get_standings(league)
        except requests.RequestException:
            season_standings = []

        columns = st.columns(2)

        for index, team in enumerate(teams):
            info = find_team(directory, team)

            with columns[index % 2]:
                with st.container(border=True):

                    if info and info.get("logo"):
                        st.image(info["logo"], width=75)

                    st.markdown(f"### {team}")
                    st.caption(f"{league} Favorite")

                    if info:
                        record = get_team_season_record(
                            league,
                            info["name"],
                            season_standings
                        )

                        st.metric("Season Record", record)

                    else:
                        st.caption("Team details unavailable.")

# ==========================================
# LIVE SCORES
# ==========================================


elif page == "Live Scores":

    league = st.selectbox(
        "Select League",
        list(LEAGUES.keys())
    )

    # Automatically refresh every 30 seconds
    refresh_count = st_autorefresh(
        interval=30 * 1000,
        key="live_scores_refresh"
    )

    if st.button("Refresh Scores"):
        get_games.clear()
        st.rerun()

    st.caption(
        f"Auto-refreshing every 30 seconds | "
        f"Refresh #{refresh_count}"
    )

    st.header(f"{league} Scoreboard")

    try:
        games = get_games(league)
        favorite_teams = favorites[league]

        games.sort(
            key=lambda game: not (
                game["home"] in favorite_teams
                or game["away"] in favorite_teams
            )
        )

        if not games:
            st.info("No games currently listed.")

        for game in games:
            is_favorite = (
                game["home"] in favorite_teams
                or game["away"] in favorite_teams
            )

            with st.container(border=True):
                if is_favorite:
                    st.markdown(
                        '<p class="favorite-label">'
                        'YOUR FAVORITE TEAM'
                        '</p>',
                        unsafe_allow_html=True
                    )

                st.caption(game["status"])

                left, middle, right = st.columns([4, 1, 4])

                with left:
                    st.subheader(game["away"])
                    st.title(game["away_score"])

                with middle:
                    st.markdown("### @")

                with right:
                    st.subheader(game["home"])
                    st.title(game["home_score"])

    except requests.RequestException:
        st.error("Unable to retrieve sports scores.")


# ==========================================
# STANDINGS
# ==========================================

elif page == "Standings":

    st.header("League Standings")
    st.write("See how every team ranks this season.")

    league = st.selectbox(
        "Select League",
        list(LEAGUES.keys()),
        key="standings_league"
    )

    if st.button("Refresh Standings"):
        get_standings.clear()
        st.rerun()

    try:
        standings = get_standings(league)

        if standings:
            df = pd.DataFrame(standings)

            st.subheader(f"{league} Rankings")

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

            st.caption(
                "Standings data provided by ESPN. "
                "Updates automatically every 15 minutes."
            )

        else:
            st.info(
                "No standings data is currently available."
            )

    except requests.RequestException:
        st.error("Unable to retrieve league standings.")

# ==========================================
# TEAM NEWS
# ==========================================

elif page == "Team News":

    st.header("Team News")
    st.write("The latest headlines from around your favorite leagues.")

    news_league = st.selectbox(
        "Select League",
        list(LEAGUES.keys()),
        key="news_league"
    )

    directory = get_team_directory(news_league)

    news_teams = list(directory.keys())

    selected_news_team = st.selectbox(
        "Select Team",
        ["All Teams"] + news_teams,
        key="news_team"
    )

    team_id = None

    if selected_news_team != "All Teams":
        team_info = directory[selected_news_team]
        team_id = team_info["id"]

    if st.button("Refresh News"):
        get_team_news.clear()
        st.rerun()

    try:
        articles = get_team_news(
            news_league,
            team_id
        )

        if not articles and team_id:
            st.info(
                "No team-specific headlines found. "
                "Showing league-wide news instead."
            )
            articles = get_team_news(news_league)

        if articles:
            for article in articles:
                with st.container(border=True):
                    st.subheader(article["title"])

                    if article["date"]:
                        st.caption(article["date"])

                    st.write(article["description"])

                    if article["url"]:
                        st.link_button(
                            "Read Full Story",
                            article["url"]
                        )
        else:
            st.info("No news articles are currently available.")

    except requests.RequestException:
        st.error("Unable to retrieve team news.")


# ==========================================
# TEAM STATISTICS
# ==========================================

elif page == "Team Statistics":

    st.header("Team Statistics")
    st.write("Explore team performance and statistics.")

    stats_league = st.selectbox(
        "Select League",
        list(LEAGUES.keys()),
        key="stats_league"
    )

    stats_directory = get_team_directory(stats_league)
    stats_teams = list(stats_directory.keys())

    if stats_teams:
        selected_stats_team = st.selectbox(
            "Select Team",
            stats_teams,
            key="stats_team"
        )

        selected_stats_info = stats_directory[
            selected_stats_team
        ]

        if selected_stats_info.get("logo"):
            st.image(
                selected_stats_info["logo"],
                width=100
            )

        st.subheader(selected_stats_team)

        if st.button("Refresh Team Statistics"):
            get_team_stats.clear()
            st.rerun()

        try:
            stats = get_team_stats(
                stats_league,
                selected_stats_info["id"]
            )

            if stats:
                stats_df = pd.DataFrame(stats)

                st.dataframe(
                    stats_df,
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info(
                    "No detailed statistics are currently "
                    "available for this team."
                )

        except requests.RequestException:
            st.error("Unable to retrieve team statistics.")

    else:
        st.warning("No teams were found.")



# ==========================================
# WORST TEAMS 
# ==========================================


elif page == "Worst Teams":
    st.title("Worst Teams")
    st.caption("The bottom 10 teams across each league, ranked by winning percentage.")

    league = st.selectbox(
        "Select League",
        list(LEAGUES.keys()),
        key="worst_teams_league"
    )

    try:
        standings = get_standings(league)

        if not standings:
            st.warning("No standings data available.")
        else:
            worst_teams = sorted(
                standings,
                key=standings_percentage
            )[:10]

            st.subheader(f"Bottom 10 — {league}")

            worst_df = pd.DataFrame([
                {
                    "Rank": i + 1,
                    "Team": team.get("Team", "Unknown"),
                    "Wins": team.get("W", 0),
                    "Losses": team.get("L", 0),
                    "Ties / OT Losses": team.get("T/OTL", 0),
                    "Win %": f"{standings_percentage(team):.3f}",
                    "Streak": team.get("STRK", "—")
                }
                for i, team in enumerate(worst_teams)
            ])

            st.dataframe(
                worst_df,
                use_container_width=True,
                hide_index=True
            )

    except requests.exceptions.RequestException as e:
        st.error(f"Could not load standings: {e}")



# ==========================================
# PLAYER PROFILES
# ==========================================

elif page == "Player Profiles":

    st.header("Player Profiles")
    st.write("Explore players and their team information.")

    player_league = st.selectbox(
        "Select League",
        list(LEAGUES.keys()),
        key="player_league"
    )

    player_directory = get_team_directory(player_league)
    player_teams = list(player_directory.keys())

    if player_teams:

        selected_player_team = st.selectbox(
            "Select Team",
            player_teams,
            key="player_team"
        )

        player_team_info = player_directory[
            selected_player_team
        ]

        try:
            roster = get_team_roster(
                player_league,
                player_team_info["id"]
            )

            if roster:
                player_options = {
                    player["name"]: player
                    for player in roster
                }

                selected_player_name = st.selectbox(
                    "Select Player",
                    list(player_options.keys()),
                    key="selected_player"
                )

                selected_player = player_options[
                    selected_player_name
                ]

                try:
                    profile = get_player_profile(
                        player_league,
                        selected_player["id"]
                    )

                    st.divider()

                    headshot = profile.get(
                        "headshot", {}
                    )

                    if isinstance(headshot, dict):
                        headshot_url = headshot.get("href")
                    else:
                        headshot_url = None

                    if headshot_url:
                        st.image(
                            headshot_url,
                            width=150
                        )

                    st.title(
                        profile.get(
                            "fullName",
                            selected_player["name"]
                        )
                    )

                    st.caption(
                        f"{selected_player_team} | "
                        f"{selected_player['position']}"
                    )

                    col1, col2, col3 = st.columns(3)

                    col1.metric(
                        "Jersey",
                        selected_player["jersey"] or "N/A"
                    )

                    col2.metric(
                        "Height",
                        selected_player["height"] or "N/A"
                    )

                    col3.metric(
                        "Weight",
                        selected_player["weight"] or "N/A"
                    )

                    st.subheader("Player Information")

                    st.write(
                        "Position:",
                        selected_player["position"]
                    )

                    for field in [
                        "displayBirthDate",
                        "displayAge",
                        "displayExperience",
                        "college",
                        "displayCollege"
                    ]:
                        value = profile.get(field)

                        if isinstance(value, dict):
                            value = value.get(
                                "name",
                                value.get("displayName", "")
                            )

                        if value:
                            st.write(
                                field.replace(
                                    "display", ""
                                ).replace(
                                    "BirthDate", "Birth Date"
                                ).title() + ":",
                                value
                            )

                
                except requests.RequestException as e:
                    st.error(f"Player profile request failed: {e}")


            else:
                st.info(
                    "No roster information is currently available."
                )

        except requests.RequestException:
            st.error("Unable to retrieve the team roster.")

    else:
        st.warning("No teams were found.")


elif page == "Gamecast":

    st.header("Gamecast")
    st.caption("Live scores, game situations, statistics and play-by-play")

    from streamlit_autorefresh import st_autorefresh

    st_autorefresh(
        interval=15000,
        key="gamecast_refresh"
    )

    selected_league = st.selectbox(
        "Choose a league",
        ["NFL", "CFB", "NBA", "NHL", "MLB"],
        key="gamecast_league"
    )

    try:
        games = get_games(selected_league)

        if not games:
            st.info("No games are currently available for this league.")
            st.stop()

        game_options = {}

        for game in games:
            label = (
                f"{game['away']} @ {game['home']} — "
                f"{game['status']}"
            )
            game_options[label] = game

        selected_game_label = st.selectbox(
            "Choose a game",
            list(game_options.keys()),
            key="gamecast_game"
        )

        selected_game = game_options[selected_game_label]

        summary = get_game_summary(
            selected_league,
            selected_game["id"]
        )

        st.divider()

        # SCOREBOARD

        st.subheader("LIVE SCOREBOARD")

        away_col, status_col, home_col = st.columns([2, 1, 2])

        with away_col:
            st.markdown(
                f"<h3 style='text-align:center;'>"
                f"{selected_game['away']}</h3>",
                unsafe_allow_html=True
            )
            st.markdown(
                f"<h1 style='text-align:center;'>"
                f"{selected_game['away_score']}</h1>",
                unsafe_allow_html=True
            )

        with status_col:
            st.markdown(
                f"<p style='text-align:center;'>"
                f"{selected_game['status']}</p>",
                unsafe_allow_html=True
            )
            st.markdown(
                "<p style='text-align:center;'>VS</p>",
                unsafe_allow_html=True
            )

        with home_col:
            st.markdown(
                f"<h3 style='text-align:center;'>"
                f"{selected_game['home']}</h3>",
                unsafe_allow_html=True
            )
            st.markdown(
                f"<h1 style='text-align:center;'>"
                f"{selected_game['home_score']}</h1>",
                unsafe_allow_html=True
            )

        st.divider()

        # SPORT-SPECIFIC DIAGRAM

        st.subheader("GAME VISUALIZATION")

        display_multi_sport_live_diagram(
            selected_league,
            summary
        )


        # GAME SITUATION

        st.subheader("GAME SITUATION")

        situation_details = get_gamecast_situation_details(
            summary
        )

        header = summary.get("header", {})
        competitions = header.get("competitions", [])

        if competitions:
            competition = competitions[0]
            status_info = competition.get("status", {})
            status_type = status_info.get("type", {})

            period = status_info.get("period")
            clock = status_info.get("displayClock")

            situation_col1, situation_col2, situation_col3 = (
                st.columns(3)
            )

            with situation_col1:
                st.metric(
                    "Period / Quarter",
                    period if period is not None else "N/A"
                )

            with situation_col2:
                st.metric(
                    "Game Clock",
                    clock if clock else "N/A"
                )

            with situation_col3:
                st.metric(
                    "Status",
                    status_type.get(
                        "shortDetail",
                        status_type.get("description", "N/A")
                    )
                )

        if situation_details:
            st.markdown("**Available live game information**")

            situation_columns = st.columns(2)

            for index, (label, value) in enumerate(
                situation_details
            ):
                with situation_columns[index % 2]:
                    st.write(f"**{label}:** {value}")

        else:
            st.info(
                "Detailed live game situation is not available "
                "for this event right now."
            )

        st.divider()

        # TEAM STATISTICS

        st.subheader("TEAM STATISTICS")

        boxscore = summary.get("boxscore", {}) or {}
        team_stats = boxscore.get("teams", [])

        if team_stats:
            for team in team_stats:
                team_name = team.get(
                    "team", {}
                ).get("displayName", "Team")

                with st.expander(
                    f"{team_name} — Team Statistics"
                ):
                    for category in team.get("statistics", []):
                        label = category.get(
                            "label",
                            category.get("name", "Statistic")
                        )

                        value = category.get(
                            "displayValue",
                            category.get("value", "N/A")
                        )

                        st.write(f"**{label}:** {value}")

        else:
            st.info(
                "Team statistics are not available in this game summary."
            )

        # PLAYER STATISTICS

        st.subheader("PLAYER STATISTICS")

        player_groups = get_gamecast_player_groups(summary)

        if player_groups:
            for team_group in player_groups:

                team_name = team_group.get(
                    "team", {}
                ).get("displayName", "Team")

                with st.expander(team_name):

                    categories = team_group.get(
                        "statistics", []
                    )

                    if not categories:
                        st.write(
                            "No player statistics available."
                        )

                    for category in categories:

                        category_name = category.get(
                            "name",
                            category.get("displayName", "Statistics")
                        )

                        st.markdown(f"**{category_name}**")

                        athletes = category.get("athletes", [])

                        for athlete_entry in athletes:

                            athlete = athlete_entry.get(
                                "athlete", {}
                            )

                            player_name = athlete.get(
                                "displayName",
                                "Unknown Player"
                            )

                            stats = athlete_entry.get(
                                "stats", []
                            )

                            st.write(
                                f"{player_name}: "
                                f"{' | '.join(map(str, stats))}"
                            )

        else:
            st.info(
                "Player statistics are not available right now."
            )

        st.divider()

        # SCORING PLAYS

        st.subheader("SCORING PLAYS")

        scoring_plays = get_gamecast_scoring_plays(summary)

        if scoring_plays:

            for scoring_play in reversed(scoring_plays):

                description = (
                    scoring_play.get("text")
                    or scoring_play.get("description")
                    or "Scoring play"
                )

                period_info = scoring_play.get(
                    "period", {}
                )

                clock_info = scoring_play.get(
                    "clock", {}
                )

                period_number = period_info.get(
                    "number", ""
                )

                clock_value = clock_info.get(
                    "displayValue", ""
                )

                scoring_team = scoring_play.get(
                    "team", {}
                ).get("displayName", "")

                st.markdown(
                    f"**{description}**"
                )

                details = []

                if scoring_team:
                    details.append(scoring_team)

                if period_number:
                    details.append(f"Period {period_number}")

                if clock_value:
                    details.append(clock_value)

                if details:
                    st.caption(" | ".join(details))

                st.divider()

        else:
            st.info(
                "No scoring plays are available for this game yet."
            )

        # DRIVES

        st.subheader("DRIVES")

        drives = summary.get("drives", {}) or {}

        if isinstance(drives, dict):

            current_drive = drives.get("current")

            if current_drive:
                st.markdown("**Current Drive**")
                st.json(current_drive)

            previous_drives = drives.get("previous", [])

            if previous_drives:

                with st.expander("Previous Drives"):

                    for drive in reversed(previous_drives[-10:]):

                        description = (
                            drive.get("description")
                            or drive.get("result")
                            or "Drive information"
                        )

                        st.write(description)

                        if drive.get("team"):
                            st.caption(
                                drive["team"].get(
                                    "displayName", ""
                                )
                            )

        elif isinstance(drives, list):

            for drive in reversed(drives[-10:]):
                st.write(
                    drive.get(
                        "description",
                        "Drive information"
                    )
                )

        else:
            st.info("Drive information is not available.")

        # PLAY BY PLAY

        st.divider()

        st.subheader("LIVE PLAY-BY-PLAY")

        plays = get_gamecast_plays(summary)

        if plays:

            for play in reversed(plays[-40:]):

                description = (
                    play.get("text")
                    or play.get("description")
                    or "Play information unavailable"
                )

                play_type = play.get(
                    "type", {}
                )

                if isinstance(play_type, dict):
                    play_type_name = play_type.get(
                        "text",
                        play_type.get("name", "")
                    )
                else:
                    play_type_name = ""

                period_info = play.get("period", {})

                clock_info = play.get("clock", {})

                period_number = (
                    period_info.get("number", "")
                    if isinstance(period_info, dict)
                    else ""
                )

                clock_value = (
                    clock_info.get("displayValue", "")
                    if isinstance(clock_info, dict)
                    else ""
                )

                st.markdown(f"**{description}**")

                metadata = []

                if play_type_name:
                    metadata.append(play_type_name)

                if period_number:
                    metadata.append(f"Period {period_number}")

                if clock_value:
                    metadata.append(clock_value)

                if metadata:
                    st.caption(" | ".join(metadata))

                st.divider()

        else:
            st.info(
                "Play-by-play is not available for this game."
            )

        st.caption(
            "Gamecast automatically refreshes every 15 seconds."
        )

    except requests.RequestException as error:
        st.error(f"Unable to load Gamecast data: {error}")

    except Exception as error:
        st.error(f"Gamecast error: {error}")


# ==========================================
# TEAM CENTRAL
# ==========================================

elif page == "Team Central":

    st.header("Team Central")
    st.write("Explore your favorite teams and their profiles.")

    
    selected_league = st.selectbox(
        "Choose a league",
        list(LEAGUES.keys())
    )

    if selected_league == "CFB":
        try:
            cfb_directory = get_team_directory("CFB")
            team_options = sorted(cfb_directory.keys())
        except requests.RequestException:
            team_options = []
            st.error("Unable to load college football teams.")
    else:
        team_options = LEAGUES[selected_league]["teams"]

    league_favorites = favorites[selected_league]

    ordered_teams = (
        league_favorites
        + [t for t in team_options if t not in league_favorites]
    )

    if not ordered_teams:
        st.warning("No teams available for this league.")
        st.stop()

    selected_team = st.selectbox(
        "Choose a team",
        ordered_teams
    )


    try:
        directory = get_team_directory(selected_league)
        info = find_team(directory, selected_team)

        if info:
            st.divider()

            left, right = st.columns([1, 3])

            with left:
                if info.get("logo"):
                    st.image(info["logo"], width=160)
                else:
                    st.subheader(info["abbreviation"])

            with right:
                st.title(info["name"])
                st.caption(
                    f"{selected_league} | "
                    f"{info['abbreviation']}"
                )

                if selected_team in league_favorites:
                    st.markdown(
                        '<p class="favorite-label">'
                        'YOUR FAVORITE TEAM'
                        '</p>',
                        unsafe_allow_html=True
                    )

                season_record = get_team_season_record(
                    selected_league,
                    info["name"]
                )

                st.metric("Season Record", season_record)

            st.divider()
            st.subheader("Upcoming Games")

            start = date.today()
            end = start + timedelta(days=14)

            date_range = (start, end)
            

            try:
                schedule = get_games(
                    selected_league,
                    date_range
                )

                
                team_games = [
                    game for game in schedule
                    if selected_team in (
                        game["home"] + " " + game["away"]
                    )
                ]

                if team_games:
                    for game in team_games:
                        with st.container(border=True):
                            st.caption(game["status"])
                            st.subheader(
                                f"{game['away']} @ {game['home']}"
                            )
                else:
                    st.info(
                        "No games found in the next 14 days."
                    )

            except requests.RequestException:
                st.warning("Schedule data is unavailable.")


        else:
            st.warning(
                "ESPN team profile information "
                "could not be retrieved."
            )

    except requests.RequestException:
        st.error("Unable to load team information.")

# ==========================================
# MANAGE FAVORITES
# ==========================================


elif page == "Manage Favorites":

    st.header("Manage Your Favorite Teams")

    st.write(
        "Select as many teams as you want across "
        "all five leagues."
    )

    updated_favorites = {}

    for league, config in LEAGUES.items():

        with st.expander(league, expanded=False):

            if league == "CFB":
                try:
                    cfb_directory = get_team_directory("CFB")
                    team_options = sorted(cfb_directory.keys())
                except requests.RequestException:
                    team_options = favorites[league]
                    st.warning("Unable to load CFB teams.")
            else:
                team_options = config["teams"]

            updated_favorites[league] = st.multiselect(
                f"Favorite {league} Teams",
                options=team_options,
                default=[
                    team for team in favorites[league]
                    if team in team_options
                ],
                key=f"manage_{league}"
            )

    if st.button("Save Favorite Teams", type="primary"):
        save_favorites(updated_favorites)
        st.success("Favorites saved!")
        st.rerun()

# ==========================================
# FOOTER
# ==========================================

st.divider()

st.caption(
    "ULTIMATE SPORTS | VERSION 0.3.0"
)
