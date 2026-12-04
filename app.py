import html
import json
import math
import urllib.request
from datetime import datetime, timedelta
import streamlit as st
import nflreadpy as nfl
import pandas as pd
import numpy as np

# ---------------------------------------------------------
# 1. PAGE CONFIG & THE COLTEN MODEL SPORTSBOOK STYLING
# ---------------------------------------------------------
st.set_page_config(
    page_title="The Colten Model • NFL",
    page_icon="🏈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

SEASON = 2026
SPREAD_SD = 13.45
TOTAL_SD = 13.50

st.markdown(
    """
<style>
html, body, [data-testid="stAppViewContainer"], .main {
    overflow-x: hidden !important;
    background-color: #0B1117 !important;
}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {
    display: none !important;
    visibility: hidden !important;
}
.block-container {
    padding-top: 0.70rem !important;
    padding-bottom: 3.5rem !important;
    padding-left: 0.80rem !important;
    padding-right: 0.80rem !important;
    max-width: 900px !important;
    margin: 0 auto !important;
}
.hero-banner {
    background: linear-gradient(135deg, #0D2818 0%, #10253A 55%, #0F172A 100%);
    border: 1px solid #1E3A2F;
    border-top: 3px solid #00E676;
    border-radius: 16px;
    padding: 13px 16px;
    margin-bottom: 10px;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.45);
}
.hero-title {
    font-size: 1.32rem;
    font-weight: 800;
    letter-spacing: 0.4px;
    color: #FFFFFF;
    margin: 0;
}
.hero-sub {
    font-size: 0.79rem;
    color: #94A3B8;
    margin: 3px 0 0 0;
}
.sb-card {
    background: #141D26;
    border: 1px solid #243242;
    border-radius: 14px;
    padding: 12px 14px;
    margin-bottom: 8px;
}
.sb-matchup-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
}
.sb-teams-inline {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 1.05rem;
    font-weight: 800;
    color: #F8FAFC;
}
.team-logo-md {
    width: 28px;
    height: 28px;
    object-fit: contain;
    vertical-align: middle;
    filter: drop-shadow(0 1px 3px rgba(0,0,0,0.5));
}
.team-logo-sm {
    width: 20px;
    height: 20px;
    object-fit: contain;
    vertical-align: middle;
}
.sb-score {
    font-size: 0.84rem;
    color: #94A3B8;
    margin-top: 4px;
}
.wx-pill {
    display: inline-block;
    background: #0F1722;
    border: 1px solid #28384A;
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 0.75rem;
    color: #CBD5E1;
    margin-top: 6px;
}
.wx-pill-alert {
    display: inline-block;
    background: rgba(245, 158, 11, 0.14);
    border: 1px solid #F59E0B;
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 0.75rem;
    color: #FDE68A;
    font-weight: 700;
    margin-top: 6px;
}
.factor-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-top: 6px;
}
.factor-tag {
    background: #0F1722;
    border: 1px solid #1E2E3E;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 0.71rem;
    color: #94A3B8;
}
.edge-badge-strong {
    display: inline-block;
    background: rgba(0, 230, 118, 0.16);
    color: #00E676;
    border: 1px solid #00E676;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.71rem;
    font-weight: 800;
}
.edge-badge-mild {
    display: inline-block;
    background: rgba(56, 189, 248, 0.15);
    color: #38BDF8;
    border: 1px solid #38BDF8;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.71rem;
    font-weight: 800;
}
.edge-badge-even {
    display: inline-block;
    background: rgba(148, 163, 184, 0.14);
    color: #CBD5E1;
    border: 1px solid #475569;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.71rem;
    font-weight: 700;
}

/* Player Avatar & Animated Jersey */
.player-avatar-wrap {
    position: relative;
    width: 50px;
    height: 50px;
    flex-shrink: 0;
}
.player-headshot {
    width: 50px;
    height: 50px;
    border-radius: 50%;
    object-fit: cover;
    object-position: top center;
    background: #0F172A;
}
.jersey-num-pill {
    position: absolute;
    bottom: -3px;
    right: -4px;
    font-size: 0.64rem;
    font-weight: 900;
    padding: 1px 5px;
    border-radius: 999px;
    border: 1.5px solid #0B1117;
    line-height: 1.2;
}
@keyframes jerseyFloat {
    0%, 100% { transform: translateY(0px) scale(1); }
    50% { transform: translateY(-2px) scale(1.03); }
}
.jersey-svg-wrap {
    width: 50px;
    height: 50px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    animation: jerseyFloat 3.2s ease-in-out infinite;
    filter: drop-shadow(0 3px 6px rgba(0, 0, 0, 0.55));
}

/* Model vs Vegas Bars */
.prob-wrap { margin: 8px 0 5px 0; }
.prob-labels {
    display: flex;
    justify-content: space-between;
    font-size: 0.77rem;
    color: #CBD5E1;
    margin-bottom: 3px;
}
.prob-track {
    width: 100%;
    height: 8px;
    background: #1E293B;
    border-radius: 999px;
    overflow: hidden;
}
.prob-fill-model {
    height: 100%;
    background: linear-gradient(90deg, #00C853, #00E676);
    border-radius: 999px;
}
.prob-fill-vegas {
    height: 100%;
    background: linear-gradient(90deg, #0284C7, #38BDF8);
    border-radius: 999px;
}

/* Sportsbook Light-Up Buttons + Team Logo Icons inside Buttons */
div.stButton > button {
    border-radius: 11px !important;
    font-weight: 700 !important;
    font-size: 0.84rem !important;
    padding: 0.50rem 0.55rem !important;
    transition: transform 0.06s ease, box-shadow 0.12s ease, border-color 0.12s ease !important;
    line-height: 1.25 !important;
}
div.stButton > button img {
    height: 20px !important;
    width: 20px !important;
    object-fit: contain !important;
    vertical-align: middle !important;
    margin: 0 3px !important;
}
div.stButton > button:active { transform: scale(0.96) !important; }
div.stButton > button[kind="secondary"] {
    background: #182330 !important;
    border: 1px solid #2C3E50 !important;
    color: #F1F5F9 !important;
}
div.stButton > button[kind="secondary"]:hover {
    border-color: #00E676 !important;
    box-shadow: 0 0 10px rgba(0, 230, 118, 0.22) !important;
}
div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #00E676 0%, #00C853 100%) !important;
    color: #04150A !important;
    border: 1px solid #80F9B6 !important;
    box-shadow: 0 0 16px rgba(0, 230, 118, 0.55) !important;
}
.slip-strip {
    background: linear-gradient(90deg, #0E2F1E 0%, #12263A 100%);
    border: 1px solid #00E676;
    border-radius: 12px;
    padding: 9px 13px;
    margin-bottom: 10px;
    box-shadow: 0 0 14px rgba(0, 230, 118, 0.2);
}
.verdict-good {
    background: rgba(0, 230, 118, 0.12);
    border: 1px solid #00E676;
    border-left: 5px solid #00E676;
    border-radius: 12px;
    padding: 12px 14px;
    margin-top: 8px;
}
.verdict-mid {
    background: rgba(250, 204, 21, 0.10);
    border: 1px solid #FACC15;
    border-left: 5px solid #FACC15;
    border-radius: 12px;
    padding: 12px 14px;
    margin-top: 8px;
}
.verdict-bad {
    background: rgba(248, 113, 113, 0.12);
    border: 1px solid #F87171;
    border-left: 5px solid #F87171;
    border-radius: 12px;
    padding: 12px 14px;
    margin-top: 8px;
}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# 2. STADIUM COORDINATES & ROOF STATUS (2026 NFL)
# ---------------------------------------------------------
# (lat, lon, default_enclosed)
STADIUMS_2026 = {
    "ARI": (33.5276, -112.2626, True),
    "ATL": (33.7554, -84.4010, True),
    "BAL": (39.2780, -76.6227, False),
    "BUF": (42.7738, -78.7870, False),  # New Highmark Stadium (2026, open-air)
    "CAR": (35.2258, -80.8528, False),
    "CHI": (41.8623, -87.6167, False),
    "CIN": (39.0954, -84.5161, False),
    "CLE": (41.5061, -81.6995, False),
    "DAL": (32.7473, -97.0945, True),
    "DEN": (39.7439, -105.0201, False),
    "DET": (42.3400, -83.0456, True),
    "GB":  (44.5013, -88.0622, False),
    "HOU": (29.6847, -95.4107, True),
    "IND": (39.7601, -86.1639, True),
    "JAX": (30.3239, -81.6373, False),
    "JAC": (30.3239, -81.6373, False),
    "KC":  (39.0489, -94.4839, False),
    "LA":  (33.9535, -118.3392, True),
    "LAR": (33.9535, -118.3392, True),
    "LAC": (33.9535, -118.3392, True),
    "LV":  (36.0909, -115.1833, True),
    "MIA": (25.9580, -80.2389, False),
    "MIN": (44.9736, -93.2575, True),
    "NE":  (42.0909, -71.2643, False),
    "NO":  (29.9511, -90.0812, True),
    "NYG": (40.8135, -74.0745, False),
    "NYJ": (40.8135, -74.0745, False),
    "PHI": (39.9008, -75.1675, False),
    "PIT": (40.4468, -80.0158, False),
    "SEA": (47.5952, -122.3316, False),
    "SF":  (37.4030, -121.9700, False),
    "TB":  (27.9759, -82.5033, False),
    "TEN": (36.1665, -86.7713, False),
    "WAS": (38.9076, -76.8645, False),
    "WSH": (38.9076, -76.8645, False),
}

# ---------------------------------------------------------
# 3. MATH, ODDS & GRAPHICS HELPERS
# ---------------------------------------------------------
def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def poisson_ge_1(lam: float) -> float:
    return 1.0 - math.exp(-max(lam, 0.0))

def poisson_ge_2(lam: float) -> float:
    lam = max(lam, 0.0)
    return 1.0 - (1.0 + lam) * math.exp(-lam)

def prob_to_american(p: float) -> int:
    p = min(max(p, 0.002), 0.995)
    if p >= 0.5:
        return -int(round((p / (1.0 - p)) * 100))
    return int(round(((1.0 - p) / p) * 100))

def format_odds(odds: int) -> str:
    return f"+{odds}" if odds > 0 else f"{odds}"

def american_to_decimal(odds: int) -> float:
    if odds >= 0:
        return 1.0 + (odds / 100.0)
    return 1.0 + (100.0 / abs(odds))

def decimal_to_american(dec: float) -> int:
    if dec <= 1.005:
        return -10000
    if dec >= 2.0:
        return int(round((dec - 1.0) * 100))
    return -int(round(100.0 / (dec - 1.0)))

def american_to_implied_prob(odds: int) -> float:
    if odds >= 0:
        return 100.0 / (odds + 100.0)
    return abs(odds) / (abs(odds) + 100.0)

def vigged_odds_from_prob(p: float, vig: float = 0.05) -> int:
    adj_p = min(max(p + (vig / 2.0), 0.025), 0.96)
    return prob_to_american(adj_p)

def pick_col(df: pd.DataFrame, candidates: list[str]):
    return next((c for c in candidates if c in df.columns), None)

def clean_jersey(val) -> str:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return ""
    s = str(val).strip()
    if not s or s.lower() == "nan":
        return ""
    try:
        return str(int(float(s)))
    except Exception:
        return s[:2]

def team_logo_html(team: str, team_meta: dict, cls: str = "team-logo-md") -> str:
    url = team_meta.get(team, {}).get("logo", "")
    return f'<img src="{html.escape(url)}" class="{cls}" alt="{html.escape(team)}" />' if url else ""

def team_logo_md(team: str, team_meta: dict) -> str:
    url = team_meta.get(team, {}).get("logo", "")
    return f"![{team}]({url}) " if url else ""

def jersey_svg_html(jersey_num: str, primary: str, secondary: str) -> str:
    num_txt = html.escape(jersey_num or "?")
    p_col = html.escape(primary or "#1E293B")
    s_col = html.escape(secondary or "#00E676")
    return (
        f'<div class="jersey-svg-wrap">'
        f'<svg viewBox="0 0 64 64" width="48" height="48" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="M18 8 L25 8 C26 13 38 13 39 8 L46 8 L58 18 L52 29 L46 25 L46 57 L18 57 L18 25 L12 29 L6 18 Z" '
        f'fill="{p_col}" stroke="{s_col}" stroke-width="2.6" stroke-linejoin="round"/>'
        f'<path d="M24 8 C26 14 38 14 40 8" fill="none" stroke="{s_col}" stroke-width="2.6"/>'
        f'<text x="32" y="42" text-anchor="middle" fill="#FFFFFF" font-family="Arial,sans-serif" '
        f'font-size="20" font-weight="900" stroke="#0B1117" stroke-width="0.9">{num_txt}</text>'
        f'</svg></div>'
    )

def player_visual_html(headshot_url: str, jersey_num: str, team: str, team_meta: dict, style: str = "📸 Photos") -> str:
    info = team_meta.get(team, {})
    primary = info.get("color", "#1E293B")
    secondary = info.get("color2", "#00E676")
    if style == "👕 Jerseys" or not headshot_url:
        return jersey_svg_html(jersey_num, primary, secondary)
    badge = (
        f'<span class="jersey-num-pill" style="background:{html.escape(primary)}; color:#FFFFFF;">#{html.escape(jersey_num)}</span>'
        if jersey_num
        else ""
    )
    return (
        f'<div class="player-avatar-wrap">'
        f'<img src="{html.escape(headshot_url)}" class="player-headshot" '
        f'style="border:2px solid {html.escape(primary)};" alt="" />'
        f'{badge}</div>'
    )

STANDARD_PROP_SPECS = {
    "Pass Yds": ("QB", "passing_yards", "pass", 110.0, "norm"),
    "Pass TDs": ("QB", "passing_tds", "pass", 0.5, "poisson_15"),
    "Pass + Rush": ("QB", "pass_rush_yards", "pass", 125.0, "norm"),
    "Completions": ("QB", "completions", "pass", 11.0, "norm"),
    "Pass Att": ("QB", "attempts", "pass", 17.0, "norm"),
    "INTs": ("QB", "passing_interceptions", "pass", 0.25, "poisson_05"),
    "Rush Yds": ("RB/QB", "rushing_yards", "rush", 24.0, "norm"),
    "Carries": ("RB", "carries", "rush", 6.5, "norm"),
    "Rec Yds": ("WR/TE/RB", "receiving_yards", "pass", 24.0, "norm"),
    "Receptions": ("WR/TE/RB", "receptions", "pass", 2.2, "norm"),
    "Rush + Rec": ("RB/WR/TE", "rush_rec_yards", "all", 38.0, "norm"),
}

ALL_PROP_CATEGORIES = [
    "🔥 Anytime TD",
    "🤝 TD Combos",
    "⚡ 1st Drive",
    "Pass Yds",
    "Pass TDs",
    "Pass + Rush",
    "Completions",
    "Pass Att",
    "INTs",
    "Rush Yds",
    "Carries",
    "Rec Yds",
    "Receptions",
    "Rush + Rec",
]

# ---------------------------------------------------------
# 4. LIVE WEATHER ENGINE (OPEN-METEO FREE FORECAST)
# ---------------------------------------------------------
def interpret_weather_impact(is_enclosed: bool, temp_f, wind_mph, precip_prob: float, precip_mm: float, snow_cm: float, wcode: int, source: str) -> dict:
    if is_enclosed:
        return {
            "is_enclosed": True,
            "is_bad": False,
            "icon": "🏟️",
            "label": "Dome / Closed Roof (Controlled)",
            "total_adj": 0.0,
            "pass_mult": 1.0,
            "rush_mult": 1.0,
            "run_spread_weight": 0.0,
            "source": "Roof",
        }

    t = float(temp_f) if temp_f is not None and not pd.isna(temp_f) else 58.0
    w = float(wind_mph) if wind_mph is not None and not pd.isna(wind_mph) else 6.0
    pp = float(precip_prob or 0.0)
    pm = float(precip_mm or 0.0)
    sc = float(snow_cm or 0.0)

    is_snow = (sc > 0.05) or (wcode in (71, 73, 75, 77, 85, 86)) or (t <= 33.0 and (pp >= 45 or pm > 0.1))
    is_storm = wcode in (95, 96, 99)
    is_rain = (not is_snow) and (pm >= 0.15 or pp >= 45.0 or wcode in (51, 53, 55, 61, 63, 65, 80, 81, 82))

    total_adj = 0.0
    pass_mult = 1.0
    rush_mult = 1.0

    # Wind effect (>12 mph)
    if w > 12.0:
        excess = w - 12.0
        total_adj -= min(5.5, 0.22 * excess)
        pass_mult *= max(0.82, 1.0 - 0.013 * excess)
        rush_mult *= min(1.08, 1.0 + 0.005 * excess)

    # Precipitation effect (Rain / Snow / Storm)
    if is_storm:
        total_adj -= 3.8
        pass_mult *= 0.89
        rush_mult *= 1.06
    elif is_snow:
        sev = 1.0 if (sc >= 0.5 or pp >= 65) else 0.7
        total_adj -= 3.6 * sev
        pass_mult *= (1.0 - 0.12 * sev)
        rush_mult *= (1.0 + 0.07 * sev)
    elif is_rain:
        sev = 1.0 if (pm >= 1.5 or pp >= 70) else 0.65
        total_adj -= 2.6 * sev
        pass_mult *= (1.0 - 0.09 * sev)
        rush_mult *= (1.0 + 0.05 * sev)

    # Freezing cold effect
    if t < 32.0:
        cold_gap = 32.0 - t
        total_adj -= min(2.2, 0.08 * cold_gap)
        pass_mult *= max(0.95, 1.0 - 0.002 * cold_gap)

    total_adj = max(total_adj, -8.5)
    pass_mult = float(np.clip(pass_mult, 0.76, 1.0))
    rush_mult = float(np.clip(rush_mult, 1.0, 1.12))
    run_spread_weight = min(1.6, abs(total_adj) * 0.28) if total_adj <= -1.5 else 0.0

    if is_storm:
        icon, cond = "⛈️", f"Storm ({pp:.0f}%)"
    elif is_snow:
        icon, cond = "❄️", f"Snow ({pp:.0f}%)"
    elif is_rain:
        icon, cond = "🌧️", f"Rain ({pp:.0f}%)"
    elif w >= 16:
        icon, cond = "💨", "Windy"
    elif t <= 32:
        icon, cond = "🥶", "Freezing"
    elif wcode in (2, 3):
        icon, cond = "⛅", "Cloudy"
    else:
        icon, cond = "☀️", "Clear"

    is_bad = total_adj <= -1.2
    impact_str = f" • Colten Weather: {total_adj:+.1f} pts" if is_bad else ""
    label = f"{cond} • {t:.0f}°F • {w:.0f} mph{impact_str}"

    return {
        "is_enclosed": False,
        "is_bad": is_bad,
        "icon": icon,
        "label": label,
        "temp": t,
        "wind": w,
        "precip_prob": pp,
        "total_adj": total_adj,
        "pass_mult": pass_mult,
        "rush_mult": rush_mult,
        "run_spread_weight": run_spread_weight,
        "source": source,
    }

@st.cache_data(ttl=1800, show_spinner=False)
def fetch_week_weather_batch(outdoor_queries: tuple) -> dict:
    """
    Single fast batch request to Open-Meteo for all outdoor upcoming games in the week.
    outdoor_queries: tuple of (matchup_key, lat, lon, gameday_str, gametime_str)
    """
    if not outdoor_queries:
        return {}

    lats = ",".join(f"{q[1]:.4f}" for q in outdoor_queries)
    lons = ",".join(f"{q[2]:.4f}" for q in outdoor_queries)
    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lats}&longitude={lons}"
        f"&hourly=temperature_2m,precipitation_probability,precipitation,snowfall,wind_speed_10m,weather_code"
        f"&temperature_unit=fahrenheit&wind_speed_unit=mph"
        f"&timezone=America%2FNew_York&forecast_days=16"
    )
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ColtenNFLModel/1.0"})
        with urllib.request.urlopen(req, timeout=4.5) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return {}

    entries = raw if isinstance(raw, list) else [raw]
    out = {}
    for idx, q in enumerate(outdoor_queries):
        if idx >= len(entries):
            break
        m_key, _, _, gday, gtime = q
        hourly = entries[idx].get("hourly", {})
        times = hourly.get("time", [])
        if not times:
            continue

        # Parse kickoff hour (nflfastR gametime is ET, e.g. '13:00' or '20:15')
        try:
            hr = int(str(gtime).split(":")[0]) if gtime and ":" in str(gtime) else 13
        except Exception:
            hr = 13
        target_str = f"{gday}T{hr:02d}:00"
        if target_str in times:
            i0 = times.index(target_str)
        else:
            # Find nearest hour on that gameday
            day_matches = [i for i, ts in enumerate(times) if ts.startswith(str(gday))]
            if not day_matches:
                continue
            i0 = day_matches[min(hr, len(day_matches) - 1)]

        # Average/max across the 3-hour game window
        sl = slice(i0, min(i0 + 3, len(times)))
        temps = [v for v in hourly.get("temperature_2m", [])[sl] if v is not None]
        winds = [v for v in hourly.get("wind_speed_10m", [])[sl] if v is not None]
        pprobs = [v for v in hourly.get("precipitation_probability", [])[sl] if v is not None]
        precips = [v for v in hourly.get("precipitation", [])[sl] if v is not None]
        snows = [v for v in hourly.get("snowfall", [])[sl] if v is not None]
        wcodes = [v for v in hourly.get("weather_code", [])[sl] if v is not None]

        out[m_key] = interpret_weather_impact(
            is_enclosed=False,
            temp_f=float(np.mean(temps)) if temps else 55.0,
            wind_mph=float(np.max(winds)) if winds else 6.0,
            precip_prob=float(np.max(pprobs)) if pprobs else 0.0,
            precip_mm=float(np.sum(precips)) if precips else 0.0,
            snow_cm=float(np.sum(snows)) if snows else 0.0,
            wcode=int(max(wcodes)) if wcodes else 0,
            source="Live Open-Meteo",
        )
    return out

# ---------------------------------------------------------
# 5. CACHED DATA LOADERS & COLTEN MODEL CORE
# ---------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def load_raw_nfl_data(season: int):
    pbp = nfl.load_pbp(season).to_pandas()
    sched = nfl.load_schedules(season).to_pandas()
    players = nfl.load_player_stats(season).to_pandas()

    try:
        teams = nfl.load_teams().to_pandas()
    except Exception:
        teams = pd.DataFrame()
    try:
        rosters = nfl.load_rosters_weekly(season).to_pandas()
    except Exception:
        try:
            rosters = nfl.load_rosters(season).to_pandas()
        except Exception:
            rosters = pd.DataFrame()
    try:
        depth = nfl.load_depth_charts(season).to_pandas()
    except Exception:
        depth = pd.DataFrame()
    try:
        injuries = nfl.load_injuries(season).to_pandas()
    except Exception:
        injuries = pd.DataFrame()

    return pbp, sched, players, teams, rosters, depth, injuries

@st.cache_data(ttl=3600, show_spinner=False)
def get_season_weeks(season: int):
    _, sched, _, _, _, _, _ = load_raw_nfl_data(season)
    if "season" in sched.columns:
        sched = sched[sched["season"] == season]
    reg = sched[sched["game_type"] == "REG"]
    upcoming = reg[reg["home_score"].isna()]
    all_weeks = sorted(reg["week"].dropna().astype(int).unique().tolist())
    default_week = int(upcoming["week"].min()) if not upcoming.empty else int(reg["week"].max())
    return all_weeks, default_week

def build_team_meta(teams: pd.DataFrame) -> dict:
    meta = {}
    if teams.empty:
        return meta
    abbr_c = pick_col(teams, ["team_abbr"])
    logo_c = pick_col(teams, ["team_logo_espn", "team_logo_wikipedia"])
    c1_c = pick_col(teams, ["team_color"])
    c2_c = pick_col(teams, ["team_color2"])
    name_c = pick_col(teams, ["team_nick", "team_name"])
    if not abbr_c:
        return meta

    for _, row in teams.iterrows():
        ab = str(row[abbr_c]).strip()
        if not ab or ab == "nan":
            continue
        meta[ab] = {
            "logo": str(row[logo_c]) if logo_c and pd.notna(row[logo_c]) else "",
            "color": str(row[c1_c]) if c1_c and pd.notna(row[c1_c]) else "#1E293B",
            "color2": str(row[c2_c]) if c2_c and pd.notna(row[c2_c]) else "#00E676",
            "nick": str(row[name_c]) if name_c and pd.notna(row[name_c]) else ab,
        }
    for src, dst in [("LA", "LAR"), ("LAR", "LA"), ("WAS", "WSH"), ("JAX", "JAC")]:
        if src in meta and dst not in meta:
            meta[dst] = meta[src]
    return meta

def build_active_player_filters(rosters: pd.DataFrame, depth: pd.DataFrame, injuries: pd.DataFrame, players: pd.DataFrame):
    active_team_map: dict[str, str] = {}
    ruled_out_ids: set[str] = set()
    qb1_by_team: dict[str, str] = {}
    depth_rank_map: dict[tuple[str, str], int] = {}
    jersey_map: dict[str, str] = {}
    headshot_map: dict[str, str] = {}
    filter_status: list[str] = []

    if not rosters.empty:
        id_c = pick_col(rosters, ["gsis_id", "player_id"])
        tm_c = pick_col(rosters, ["team", "club_code"])
        st_c = pick_col(rosters, ["status"])
        wk_c = pick_col(rosters, ["week"])
        jn_c = pick_col(rosters, ["jersey_number"])
        hs_c = pick_col(rosters, ["headshot_url"])
        if id_c and tm_c:
            r_df = rosters.copy()
            if wk_c and r_df[wk_c].notna().any():
                r_df = r_df[r_df[wk_c] == r_df[wk_c].max()]
            for _, row in r_df.iterrows():
                pid = str(row[id_c]) if pd.notna(row[id_c]) else ""
                if not pid:
                    continue
                if jn_c and pd.notna(row[jn_c]):
                    jn = clean_jersey(row[jn_c])
                    if jn:
                        jersey_map[pid] = jn
                if hs_c and pd.notna(row[hs_c]):
                    url = str(row[hs_c]).strip()
                    if url.startswith("http"):
                        headshot_map[pid] = url
            if st_c:
                st_upper = r_df[st_c].astype(str).str.upper().str.strip()
                r_active = r_df[st_upper.isin(["ACT", "ACTIVE"])]
                r_inactive = r_df[~st_upper.isin(["ACT", "ACTIVE"])]
                for pid in r_inactive[id_c].dropna().astype(str):
                    ruled_out_ids.add(pid)
                r_df = r_active
            for _, row in r_df[[id_c, tm_c]].dropna().iterrows():
                active_team_map[str(row[id_c])] = str(row[tm_c])
            if active_team_map:
                filter_status.append("Active Rosters")

    if not players.empty and "player_id" in players.columns and "headshot_url" in players.columns:
        hs_rows = players[["player_id", "headshot_url"]].dropna().drop_duplicates(subset=["player_id"], keep="last")
        for _, row in hs_rows.iterrows():
            pid = str(row["player_id"])
            url = str(row["headshot_url"]).strip()
            if pid not in headshot_map and url.startswith("http"):
                headshot_map[pid] = url

    if not injuries.empty:
        id_c = pick_col(injuries, ["gsis_id", "player_id"])
        st_c = pick_col(injuries, ["report_status", "game_status"])
        wk_c = pick_col(injuries, ["week"])
        if id_c and st_c:
            inj = injuries.copy()
            if wk_c and inj[wk_c].notna().any():
                inj = inj[inj[wk_c] == inj[wk_c].max()]
            bad_statuses = {"OUT", "DOUBTFUL", "INJURED RESERVE", "IR", "PUP", "SUSPENDED", "NFI"}
            out_rows = inj[inj[st_c].astype(str).str.upper().str.strip().isin(bad_statuses)]
            for pid in out_rows[id_c].dropna().astype(str):
                ruled_out_ids.add(pid)
            filter_status.append("Injury Report")

    if not depth.empty:
        id_c = pick_col(depth, ["gsis_id", "player_id"])
        tm_c = pick_col(depth, ["team", "club_code"])
        pos_c = pick_col(depth, ["pos_abb", "position", "pos_name"])
        rank_c = pick_col(depth, ["pos_rank", "depth_team"])
        dt_c = pick_col(depth, ["dt", "week"])
        if id_c and tm_c and pos_c and rank_c:
            dc = depth.copy()
            if dt_c and dc[dt_c].notna().any():
                dc = dc[dc[dt_c] == dc.groupby(tm_c)[dt_c].transform("max")]
            dc["_pos"] = dc[pos_c].astype(str).str.upper().str.strip()
            dc["_rank"] = pd.to_numeric(dc[rank_c], errors="coerce")
            dc = dc[dc["_pos"].isin(["QB", "RB", "FB", "WR", "TE"]) & dc["_rank"].notna()]
            for _, row in dc[[tm_c, id_c, "_pos", "_rank"]].dropna().iterrows():
                tm, pid, pos, rk = str(row[tm_c]), str(row[id_c]), str(row["_pos"]), int(row["_rank"])
                if pid in ruled_out_ids:
                    continue
                if active_team_map and active_team_map.get(pid) != tm:
                    continue
                if rk < depth_rank_map.get((tm, pid), 99):
                    depth_rank_map[(tm, pid)] = rk
                if pos == "QB":
                    if tm not in qb1_by_team or rk < depth_rank_map.get((tm, qb1_by_team[tm]), 99):
                        qb1_by_team[tm] = pid
            if depth_rank_map:
                filter_status.append("Depth Charts")

    p_tm_c = pick_col(players, ["team", "recent_team"])
    att_c = pick_col(players, ["attempts", "passing_attempts"])
    if p_tm_c and att_c and "position" in players.columns:
        qbs = players[(players["season_type"] == "REG") & (players["position"] == "QB")].copy()
        for tm, t_grp in qbs.groupby(p_tm_c):
            if tm in qb1_by_team:
                continue
            max_tm_wk = t_grp["week"].max()
            recent_qbs = t_grp[t_grp["week"] >= max(1, max_tm_wk - 1)].sort_values(
                ["week", att_c], ascending=[False, False]
            )
            for _, row in recent_qbs.iterrows():
                pid = str(row["player_id"])
                if pid in ruled_out_ids:
                    continue
                if active_team_map and active_team_map.get(pid) != tm:
                    continue
                qb1_by_team[tm] = pid
                break

    return active_team_map, ruled_out_ids, qb1_by_team, depth_rank_map, jersey_map, headshot_map, filter_status

def build_colten_team_metrics(pbp: pd.DataFrame):
    """
    Colten Model Team Engine:
      - EPA/play (60% season + 40% last 4 weeks)
      - Play Success Rate (stabilizes noisy EPA)
      - Turnover Luck Regression (fades unsustainable turnover margins)
      - Red-Zone TD Efficiency (offense & defense)
    """
    df = pbp[
        (pbp["season_type"] == "REG")
        & (pbp["play_type"].isin(["pass", "run"]))
        & (pbp["posteam"].notna())
        & (pbp["defteam"].notna())
        & (pbp["posteam"] != "")
        & (pbp["defteam"] != "")
    ].dropna(subset=["epa"]).copy()

    if "success" not in df.columns:
        df["success"] = (df["epa"] > 0).astype(float)
    else:
        df["success"] = df["success"].fillna(0.0).astype(float)

    max_wk = int(df["week"].max())
    recent = df[df["week"] >= max(1, max_wk - 3)]

    def agg(data: pd.DataFrame, col: str, prefix: str) -> pd.DataFrame:
        all_p = data.groupby(col)["epa"].mean().rename(f"{prefix}_epa")
        suc = data.groupby(col)["success"].mean().rename(f"{prefix}_suc")
        pas = data[data["play_type"] == "pass"].groupby(col)["epa"].mean().rename(f"{prefix}_pass")
        rus = data[data["play_type"] == "run"].groupby(col)["epa"].mean().rename(f"{prefix}_rush")
        return pd.concat([all_p, suc, pas, rus], axis=1)

    off_all = agg(df, "posteam", "off")
    off_rec = agg(recent, "posteam", "off_rec")
    def_all = agg(df, "defteam", "def")
    def_rec = agg(recent, "defteam", "def_rec")
    plays_pg = df.groupby(["posteam", "game_id"]).size().groupby("posteam").mean().rename("plays_pg")

    # Turnover Luck Regression (giveaways - takeaways per game)
    inter = df["interception"].fillna(0.0) if "interception" in df.columns else 0.0
    fumb = df["fumble_lost"].fillna(0.0) if "fumble_lost" in df.columns else 0.0
    df["_to"] = inter + fumb
    games_cnt = df.groupby("posteam")["game_id"].nunique()
    giveaways_pg = (df.groupby("posteam")["_to"].sum() / games_cnt).rename("giveaways_pg")
    takeaways_pg = (df.groupby("defteam")["_to"].sum() / df.groupby("defteam")["game_id"].nunique()).rename("takeaways_pg")

    # Red-Zone TD Rate (drives reaching <=20 yd line ending in TD)
    rz_off_rate = pd.Series(dtype=float, name="rz_off_td")
    rz_def_rate = pd.Series(dtype=float, name="rz_def_td")
    if "yardline_100" in df.columns and "fixed_drive" in df.columns:
        rz_plays = df[df["yardline_100"] <= 20].copy()
        if not rz_plays.empty:
            td_col = "touchdown" if "touchdown" in rz_plays.columns else None
            if td_col:
                rz_plays["_rz_td"] = rz_plays[td_col].fillna(0.0)
            else:
                rz_plays["_rz_td"] = 0.0
            rz_drv = rz_plays.groupby(["game_id", "posteam", "defteam", "fixed_drive"])["_rz_td"].max().reset_index()
            rz_off_rate = rz_drv.groupby("posteam")["_rz_td"].mean().rename("rz_off_td")
            rz_def_rate = rz_drv.groupby("defteam")["_rz_td"].mean().rename("rz_def_td")

    stats = pd.concat([off_all, off_rec, def_all, def_rec, plays_pg, giveaways_pg, takeaways_pg, rz_off_rate, rz_def_rate], axis=1)
    stats["plays_pg"] = stats["plays_pg"].fillna(62.0)
    stats["giveaways_pg"] = stats["giveaways_pg"].fillna(1.2)
    stats["takeaways_pg"] = stats["takeaways_pg"].fillna(1.2)
    stats["to_margin_pg"] = stats["takeaways_pg"] - stats["giveaways_pg"]
    # Extreme positive turnover luck regresses downward; extreme bad luck regresses upward
    stats["to_reg_pts"] = (-0.85 * stats["to_margin_pg"]).clip(-1.6, 1.6)

    lg_rz = float(stats["rz_off_td"].mean()) if stats["rz_off_td"].notna().any() else 0.56
    stats["rz_off_td"] = stats["rz_off_td"].fillna(lg_rz)
    stats["rz_def_td"] = stats["rz_def_td"].fillna(lg_rz)

    lg_epa = float(df["epa"].mean())
    lg_suc = float(df["success"].mean())
    lg_pass = float(df[df["play_type"] == "pass"]["epa"].mean())
    lg_rush = float(df[df["play_type"] == "run"]["epa"].mean())

    for side in ["off", "def"]:
        for m in ["epa", "suc", "pass", "rush"]:
            base_col = stats[f"{side}_{m}"].fillna(lg_suc if m == "suc" else 0.0)
            rec_col = stats[f"{side}_rec_{m}"].fillna(base_col)
            stats[f"{side}_{m}_blend"] = 0.60 * base_col + 0.40 * rec_col
        # Colten Composite Efficiency: 65% EPA + 35% Success Rate (converted to EPA scale)
        stats[f"{side}_colten"] = (
            0.65 * stats[f"{side}_epa_blend"]
            + 0.35 * ((stats[f"{side}_suc_blend"] - lg_suc) * 1.45 + lg_epa)
        )

    stats["off_rank"] = stats["off_colten"].rank(ascending=False).fillna(16).astype(int)
    stats["def_rank"] = stats["def_colten"].rank(ascending=True).fillna(16).astype(int)
    stats["off_pass_rank"] = stats["off_pass_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_pass_rank"] = stats["def_pass_blend"].rank(ascending=True).fillna(16).astype(int)
    stats["off_rush_rank"] = stats["off_rush_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_rush_rank"] = stats["def_rush_blend"].rank(ascending=True).fillna(16).astype(int)

    return stats, lg_epa, lg_pass, lg_rush, lg_rz

def build_first_drive_metrics(pbp: pd.DataFrame):
    if pbp.empty or "fixed_drive" not in pbp.columns or "fixed_drive_result" not in pbp.columns:
        return pd.DataFrame(), {}, {}
    reg = pbp[
        (pbp["season_type"] == "REG")
        & (pbp["posteam"].notna())
        & (pbp["defteam"].notna())
        & (pbp["fixed_drive"].notna())
        & (pbp["posteam"] != "")
    ].copy()
    scrim = reg[reg["play_type"].isin(["pass", "run", "punt", "field_goal"])]
    if scrim.empty:
        return pd.DataFrame(), {}, {}

    first_drv_keys = scrim.groupby(["game_id", "posteam"], as_index=False)["fixed_drive"].min()
    fd = reg.merge(first_drv_keys, on=["game_id", "posteam", "fixed_drive"], how="inner")

    drv_res = fd.groupby(["game_id", "posteam", "defteam"], as_index=False)["fixed_drive_result"].first()
    res_up = drv_res["fixed_drive_result"].fillna("").astype(str).str.upper()
    drv_res["scored"] = res_up.isin(["TOUCHDOWN", "FIELD GOAL"]).astype(float)
    drv_res["td"] = (res_up == "TOUCHDOWN").astype(float)

    off_fd = drv_res.groupby("posteam")[["scored", "td"]].mean().rename(columns={"scored": "off_fd_score", "td": "off_fd_td"})
    def_fd = drv_res.groupby("defteam")[["scored", "td"]].mean().rename(columns={"scored": "def_fd_score", "td": "def_fd_td"})
    team_fd = pd.concat([off_fd, def_fd], axis=1).fillna(0.35)

    rec_fd_games: dict[str, int] = {}
    if "complete_pass" in fd.columns and "receiver_player_id" in fd.columns:
        recs = fd[(fd["complete_pass"] == 1) & (fd["receiver_player_id"].notna())]
        rec_fd_games = recs.groupby("receiver_player_id")["game_id"].nunique().to_dict()

    qb_fd_yds: dict[str, list[float]] = {}
    if "passer_player_id" in fd.columns and "passing_yards" in fd.columns:
        p_plays = fd[fd["passer_player_id"].notna()].copy()
        p_plays["passing_yards"] = p_plays["passing_yards"].fillna(0.0)
        qb_g = p_plays.groupby(["passer_player_id", "game_id"])["passing_yards"].sum().reset_index()
        for pid, grp in qb_g.groupby("passer_player_id"):
            qb_fd_yds[str(pid)] = grp["passing_yards"].tolist()

    return team_fd, {str(k): int(v) for k, v in rec_fd_games.items()}, qb_fd_yds

# ---------------------------------------------------------
# 6. EXACT-LEG & MULTI-VARIATION PARLAY ENGINE
# ---------------------------------------------------------
def build_parlay_variant(
    pool: list[dict],
    target_legs: int,
    min_dec: float,
    max_dec: float,
    style: str,
    allow_same_game: bool = False,
    penalize_ids: set[str] | None = None,
    max_per_player: int = 1,
) -> list[dict]:
    """
    Builds a parlay hitting `target_legs` cleanly while aiming for the target odds window
    and respecting conflict keys, player diversity, and optional deduplication across Options 1/2/3.
    """
    if not pool or target_legs <= 0:
        return []
    pen = penalize_ids or set()
    target_leg_dec = ((min_dec + min(max_dec, 14.0)) / 2.0) ** (1.0 / max(target_legs, 1))

    def score_leg(l: dict) -> float:
        dec = american_to_decimal(l["book_odds"])
        ev = l.get("ev", l["model_prob"] * dec - 1.0)
        prob = l["model_prob"]
        dup_pen = -0.35 if l["id"] in pen else 0.0

        if style == "safe":
            # High hit rate + odds close to conservative target per leg
            odds_fit = -abs(dec - min(target_leg_dec, 1.75)) * 0.25
            return prob * 1.45 + max(ev, -0.04) * 0.6 + odds_fit + dup_pen
        if style == "edge":
            # Highest Colten Model EV / edge over Vegas
            odds_fit = -abs(dec - target_leg_dec) * 0.12
            return ev * 2.2 + prob * 0.65 + odds_fit + dup_pen
        if style == "props":
            # Strongly favors props / TDs / 1st Drive
            prop_bonus = 0.55 if l["type_group"] != "game" else -0.30
            return ev * 1.5 + prob * 0.85 + prop_bonus + dup_pen
        if style == "td_upside":
            # Favors TDs, TD Combos & high-upside player props
            td_bonus = 0.50 if l["type_group"] in ("td", "td_combo", "first_drive") else 0.15
            return ev * 1.6 + prob * 0.60 + td_bonus + dup_pen
        if style == "game_anchor":
            # Favors game/weather spreads, totals & MLs blended with top props
            g_bonus = 0.35 if l["type_group"] == "game" else 0.0
            return ev * 1.8 + prob * 0.70 + g_bonus + dup_pen
        # juiced
        return ev * 1.7 + prob * 0.55 + (0.10 if dec >= 1.85 else 0.0) + dup_pen

    # Filter reasonable probability floor per style
    if style == "safe":
        cands = [l for l in pool if l["model_prob"] >= 0.50]
    elif style == "juiced":
        cands = [l for l in pool if l["model_prob"] >= 0.26 and l["book_odds"] >= -200]
    else:
        cands = [l for l in pool if l["model_prob"] >= 0.34]

    if len(cands) < target_legs:
        cands = list(pool)

    ranked = sorted(cands, key=score_leg, reverse=True)

    selected = []
    used_games = set()
    used_conflicts = set()
    player_counts: dict[str, int] = {}
    cur_dec = 1.0

    # Pass 1: Fit exact target_legs inside max_dec window
    for leg in ranked:
        if len(selected) >= target_legs:
            break
        if (not allow_same_game) and (leg["game"] in used_games):
            continue
        if leg["conflict_key"] in used_conflicts:
            continue
        pids = leg.get("player_ids", [])
        if any(player_counts.get(p, 0) >= max_per_player for p in pids):
            continue

        nxt_dec = cur_dec * american_to_decimal(leg["book_odds"])
        # Respect upper odds ceiling when we still have plenty of room in conservative/middle
        if max_dec < 50.0 and nxt_dec > max_dec * 1.18 and len(selected) >= 1:
            continue

        selected.append(leg)
        used_games.add(leg["game"])
        used_conflicts.add(leg["conflict_key"])
        for p in pids:
            player_counts[p] = player_counts.get(p, 0) + 1
        cur_dec = nxt_dec

    # Pass 2: If slider target_legs still not reached (e.g. tight ceiling or small team slate), relax ceiling/player cap
    if len(selected) < target_legs:
        for leg in sorted(ranked, key=lambda x: x["model_prob"], reverse=True):
            if len(selected) >= target_legs:
                break
            if (not allow_same_game) and (leg["game"] in used_games):
                continue
            if leg["conflict_key"] in used_conflicts:
                continue
            pids = leg.get("player_ids", [])
            if any(player_counts.get(p, 0) >= (max_per_player + 1) for p in pids):
                continue
            selected.append(leg)
            used_games.add(leg["game"])
            used_conflicts.add(leg["conflict_key"])
            for p in pids:
                player_counts[p] = player_counts.get(p, 0) + 1
            cur_dec *= american_to_decimal(leg["book_odds"])

    return selected

# ---------------------------------------------------------
# 7. PRECOMPUTED WEEKLY BUNDLE (THE COLTEN MODEL)
# ---------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def compute_week_bundle(season: int, selected_week: int) -> dict:
    pbp, sched, players, teams, rosters, depth, injuries = load_raw_nfl_data(season)
    if "season" in sched.columns:
        sched = sched[sched["season"] == season]
    reg_sched = sched[sched["game_type"] == "REG"].copy()
    completed = reg_sched.dropna(subset=["home_score", "away_score"])
    lg_ppg = float((completed["home_score"].mean() + completed["away_score"].mean()) / 2) if not completed.empty else 22.5

    team_meta = build_team_meta(teams)
    team_epa, lg_epa, lg_pass, lg_rush, lg_rz = build_colten_team_metrics(pbp)
    team_fd, rec_fd_games, qb_fd_yds = build_first_drive_metrics(pbp)
    active_team_map, ruled_out_ids, qb1_by_team, depth_rank_map, jersey_map, headshot_map, filter_status = (
        build_active_player_filters(rosters, depth, injuries, players)
    )

    week_games = reg_sched[reg_sched["week"] == selected_week].copy()

    # Prepare live Open-Meteo weather batch for non-enclosed stadiums within 15 days
    today_dt = datetime.now().date()
    outdoor_queries = []
    for _, g in week_games.iterrows():
        home, away = str(g["home_team"]), str(g["away_team"])
        roof_val = str(g.get("roof", "") or "").lower().strip()
        loc_val = str(g.get("location", "") or "").strip()
        is_completed = pd.notna(g.get("home_score"))
        st_info = STADIUMS_2026.get(home, (39.5, -98.35, False))
        is_enclosed = (roof_val in ("dome", "closed")) or (roof_val == "" and st_info[2])
        if (not is_enclosed) and (not is_completed) and loc_val != "Neutral":
            gday = str(g.get("gameday", "") or "")
            gtime = str(g.get("gametime", "13:00") or "13:00")
            try:
                g_date = datetime.strptime(gday[:10], "%Y-%m-%d").date()
                if today_dt - timedelta(days=1) <= g_date <= today_dt + timedelta(days=15):
                    outdoor_queries.append((f"{away} @ {home}", st_info[0], st_info[1], gday[:10], gtime))
            except Exception:
                pass

    live_wx_map = fetch_week_weather_batch(tuple(outdoor_queries))
    wx_live_count = len(live_wx_map)

    games_list = []
    candidate_legs = []
    legs_by_game: dict[str, list[dict]] = {}
    player_legs_by_team: dict[str, list[dict]] = {}

    for _, g in week_games.iterrows():
        home, away = str(g["home_team"]), str(g["away_team"])
        if home not in team_epa.index or away not in team_epa.index:
            continue

        m_key = f"{away} @ {home}"
        legs_by_game[m_key] = []
        player_legs_by_team.setdefault(home, [])
        player_legs_by_team.setdefault(away, [])

        # Resolve Weather for this game
        roof_val = str(g.get("roof", "") or "").lower().strip()
        st_info = STADIUMS_2026.get(home, (39.5, -98.35, False))
        is_enclosed = (roof_val in ("dome", "closed")) or (roof_val == "" and st_info[2])

        if is_enclosed:
            wx = interpret_weather_impact(True, None, None, 0, 0, 0, 0, "Dome")
        elif m_key in live_wx_map:
            wx = live_wx_map[m_key]
        else:
            wx = interpret_weather_impact(
                is_enclosed=False,
                temp_f=g.get("temp", np.nan),
                wind_mph=g.get("wind", np.nan),
                precip_prob=0.0,
                precip_mm=0.0,
                snow_cm=0.0,
                wcode=0,
                source="Historical/Fallback",
            )

        h = team_epa.loc[home]
        a = team_epa.loc[away]

        # --- COLTEN MODEL COMPOSITE FORMULA ---
        # 1. Base Home Field + Altitude
        if str(g.get("location", "")) == "Neutral":
            hfa = 0.0
        else:
            hfa = 1.6 + (0.5 if home == "DEN" else 0.0)

        # 2. Rest & Fatigue Edge
        h_rest = float(g["home_rest"]) if pd.notna(g.get("home_rest")) else 7.0
        a_rest = float(g["away_rest"]) if pd.notna(g.get("away_rest")) else 7.0
        h_rest_adj = 1.1 if h_rest >= 13 else (0.5 if h_rest >= 10 else (-0.4 if h_rest <= 4 else 0.0))
        a_rest_adj = 1.1 if a_rest >= 13 else (0.5 if a_rest >= 10 else (-0.8 if a_rest <= 4 else 0.0))
        rest_diff = h_rest_adj - a_rest_adj

        # 3. Turnover Luck Regression Edge
        to_diff = float(h["to_reg_pts"] - a["to_reg_pts"])

        # 4. Red-Zone Efficiency Bonus
        h_rz_pts = ((float(h["rz_off_td"]) + float(a["rz_def_td"])) / 2.0 - lg_rz) * 4.5
        a_rz_pts = ((float(a["rz_off_td"]) + float(h["rz_def_td"])) / 2.0 - lg_rz) * 4.5

        # 5. Weather Run-Game Spread Edge & Total Scoring Shift
        run_edge_home = (float(h["off_rush_blend"]) - float(a["def_rush_blend"])) - (float(a["off_rush_blend"]) - float(h["def_rush_blend"]))
        wx_spread_adj = float(np.clip(run_edge_home * 4.0, -1.0, 1.0)) * wx["run_spread_weight"]

        avg_plays = float((h["plays_pg"] + a["plays_pg"]) / 2)
        h_match_eff = 0.5 * (float(h["off_colten"]) + float(a["def_colten"]))
        a_match_eff = 0.5 * (float(a["off_colten"]) + float(h["def_colten"]))

        home_pts = lg_ppg + (h_match_eff - lg_epa) * avg_plays + h_rz_pts + (hfa + rest_diff + to_diff + wx_spread_adj) / 2.0 + (wx["total_adj"] / 2.0)
        away_pts = lg_ppg + (a_match_eff - lg_epa) * avg_plays + a_rz_pts - (hfa + rest_diff + to_diff + wx_spread_adj) / 2.0 + (wx["total_adj"] / 2.0)

        # 6. Divisional Tightener (divisional familiarity shrinks blowout margins ~10%)
        is_div = bool(g.get("div_game") == 1)
        proj_total = max(24.0, home_pts + away_pts)
        raw_margin = home_pts - away_pts
        proj_margin = raw_margin * 0.90 if is_div else raw_margin
        home_pts = (proj_total + proj_margin) / 2.0
        away_pts = (proj_total - proj_margin) / 2.0

        # Build human-readable Colten Model Factor tags
        factors = []
        if wx["is_bad"]:
            factors.append(f"{wx['icon']} Weather {wx['total_adj']:+.1f} tot")
        if abs(rest_diff) >= 0.4:
            r_tm = home if rest_diff > 0 else away
            factors.append(f"🔋 Rest: {r_tm} +{abs(rest_diff):.1f}")
        if abs(to_diff) >= 0.45:
            t_tm = home if to_diff > 0 else away
            factors.append(f"🎲 TO Reg: {t_tm} +{abs(to_diff):.1f}")
        if is_div:
            factors.append("⚔️ Divisional")
        if home == "DEN" and hfa > 1.6:
            factors.append("⛰️ Altitude")
        if not factors:
            factors.append("📊 Clean EPA + Success Rate")

        vegas_spread = g.get("spread_line", np.nan)
        vegas_total = g.get("total_line", np.nan)
        home_ml_raw = g.get("home_moneyline", np.nan)
        away_ml_raw = g.get("away_moneyline", np.nan)

        model_home_win_p = norm_cdf(proj_margin / SPREAD_SD)
        model_away_win_p = 1.0 - model_home_win_p

        if pd.notna(home_ml_raw) and pd.notna(away_ml_raw):
            h_imp = american_to_implied_prob(int(home_ml_raw))
            a_imp = american_to_implied_prob(int(away_ml_raw))
            vegas_home_win_p = h_imp / (h_imp + a_imp)
            home_ml = int(home_ml_raw)
            away_ml = int(away_ml_raw)
        elif pd.notna(vegas_spread):
            vegas_home_win_p = norm_cdf(float(vegas_spread) / SPREAD_SD)
            home_ml = vigged_odds_from_prob(vegas_home_win_p)
            away_ml = vigged_odds_from_prob(1.0 - vegas_home_win_p)
        else:
            vegas_home_win_p = model_home_win_p
            home_ml = vigged_odds_from_prob(model_home_win_p)
            away_ml = vigged_odds_from_prob(model_away_win_p)
        vegas_away_win_p = 1.0 - vegas_home_win_p

        if pd.notna(vegas_spread):
            v_sp = float(vegas_spread)
            spread_edge = proj_margin - v_sp
            home_cover_p = norm_cdf(spread_edge / SPREAD_SD)
            away_cover_p = 1.0 - home_cover_p
            home_sp_label = f"{home} {-v_sp:+.1f}"
            away_sp_label = f"{away} {v_sp:+.1f}"
        else:
            spread_edge = 0.0
            home_cover_p = 0.50
            away_cover_p = 0.50
            home_sp_label = f"{home} {-proj_margin:+.1f}"
            away_sp_label = f"{away} {proj_margin:+.1f}"

        if pd.notna(vegas_total):
            v_tot = float(vegas_total)
            total_edge = proj_total - v_tot
            over_p = norm_cdf(total_edge / TOTAL_SD)
            under_p = 1.0 - over_p
        else:
            v_tot = round(proj_total * 2) / 2
            over_p = 0.50
            under_p = 0.50

        fav_team = home if proj_margin >= 0 else away
        fav_row = h if proj_margin >= 0 else a
        dog_team = away if proj_margin >= 0 else home
        dog_row = a if proj_margin >= 0 else h

        if wx["is_bad"]:
            reason = f"Outdoor weather ({wx['label'].split('•')[0].strip()}) suppresses scoring by {abs(wx['total_adj']):.1f} pts and tilts the edge toward the stronger run game."
        elif fav_row["off_pass_rank"] <= 10 and dog_row["def_pass_rank"] >= 20:
            reason = f"{fav_team}'s #{fav_row['off_pass_rank']} pass offense has a prime mismatch against {dog_team}'s #{dog_row['def_pass_rank']} pass defense."
        elif fav_row["off_rush_rank"] <= 10 and dog_row["def_rush_rank"] >= 20:
            reason = f"{fav_team}'s #{fav_row['off_rush_rank']} ground attack should control tempo against {dog_team}'s #{dog_row['def_rush_rank']} run defense."
        else:
            reason = f"{fav_team} (#{fav_row['off_rank']} Off / #{fav_row['def_rank']} Def) leads {dog_team} (#{dog_row['off_rank']} Off / #{dog_row['def_rank']} Def) in Colten composite efficiency."

        away_sp_leg = {
            "id": f"sp_{away}_{home}", "conflict_key": f"game_spread_{away}_{home}", "game": m_key, "team": away,
            "player_ids": [], "type_group": "game", "market": "Spread", "label": away_sp_label,
            "model_prob": away_cover_p, "book_odds": -110, "detail": f"Colten Model cover: {away_cover_p*100:.0f}%",
        }
        home_sp_leg = {
            "id": f"sp_{home}_{away}", "conflict_key": f"game_spread_{away}_{home}", "game": m_key, "team": home,
            "player_ids": [], "type_group": "game", "market": "Spread", "label": home_sp_label,
            "model_prob": home_cover_p, "book_odds": -110, "detail": f"Colten Model cover: {home_cover_p*100:.0f}%",
        }
        away_ml_leg = {
            "id": f"ml_{away}_{home}", "conflict_key": f"game_ml_{away}_{home}", "game": m_key, "team": away,
            "player_ids": [], "type_group": "game", "market": "Moneyline", "label": f"{away} ML",
            "model_prob": model_away_win_p, "book_odds": away_ml, "detail": f"Model {model_away_win_p*100:.0f}% vs Vegas {vegas_away_win_p*100:.0f}%",
        }
        home_ml_leg = {
            "id": f"ml_{home}_{away}", "conflict_key": f"game_ml_{away}_{home}", "game": m_key, "team": home,
            "player_ids": [], "type_group": "game", "market": "Moneyline", "label": f"{home} ML",
            "model_prob": model_home_win_p, "book_odds": home_ml, "detail": f"Model {model_home_win_p*100:.0f}% vs Vegas {vegas_home_win_p*100:.0f}%",
        }
        over_leg = {
            "id": f"tot_over_{away}_{home}", "conflict_key": f"game_total_{away}_{home}", "game": m_key, "team": home,
            "player_ids": [], "type_group": "game", "market": "Total", "label": f"{away}/{home} Over {v_tot:.1f}",
            "model_prob": over_p, "book_odds": -110, "detail": f"Colten projects {proj_total:.1f} pts ({over_p*100:.0f}% Over)",
        }
        under_leg = {
            "id": f"tot_under_{away}_{home}", "conflict_key": f"game_total_{away}_{home}", "game": m_key, "team": away,
            "player_ids": [], "type_group": "game", "market": "Total", "label": f"{away}/{home} Under {v_tot:.1f}",
            "model_prob": under_p, "book_odds": -110, "detail": f"Colten projects {proj_total:.1f} pts ({under_p*100:.0f}% Under)",
        }

        games_list.append({
            "matchup": m_key, "away": away, "home": home, "away_pts": away_pts, "home_pts": home_pts,
            "proj_total": proj_total, "vegas_total": v_tot, "model_home_win_p": model_home_win_p,
            "model_away_win_p": model_away_win_p, "vegas_home_win_p": vegas_home_win_p,
            "vegas_away_win_p": vegas_away_win_p, "home_ml": home_ml, "away_ml": away_ml,
            "home_sp_label": home_sp_label, "away_sp_label": away_sp_label, "home_cover_p": home_cover_p,
            "away_cover_p": away_cover_p, "abs_spread_edge": abs(spread_edge), "over_p": over_p,
            "under_p": under_p, "reason": reason, "wx": wx, "factors": factors,
            "legs": {
                "away_sp": away_sp_leg, "home_sp": home_sp_leg, "away_ml": away_ml_leg,
                "home_ml": home_ml_leg, "over": over_leg, "under": under_leg,
            },
        })

        for best_leg in [
            home_ml_leg if model_home_win_p >= model_away_win_p else away_ml_leg,
            home_sp_leg if home_cover_p >= away_cover_p else away_sp_leg,
            over_leg if over_p >= under_p else under_leg,
        ]:
            cand = dict(best_leg)
            cand["ev"] = cand["model_prob"] * american_to_decimal(cand["book_odds"]) - 1.0
            candidate_legs.append(cand)
            legs_by_game[m_key].append(cand)

    games_list.sort(key=lambda x: x["abs_spread_edge"], reverse=True)

    # Derived stat columns
    team_col = pick_col(players, ["team", "recent_team"])
    name_col = pick_col(players, ["player_display_name", "player_name"])
    att_col = pick_col(players, ["attempts", "passing_attempts"])
    int_col = pick_col(players, ["passing_interceptions", "interceptions"])
    p_reg = players[players["season_type"] == "REG"].copy() if not players.empty else pd.DataFrame()

    if not p_reg.empty:
        for c in ["passing_yards", "rushing_yards", "receiving_yards", "rushing_tds", "receiving_tds", "passing_tds", "completions", "attempts", "carries", "receptions"]:
            if c not in p_reg.columns:
                p_reg[c] = 0.0
            p_reg[c] = p_reg[c].fillna(0.0).astype(float)
        if int_col and int_col != "passing_interceptions":
            p_reg["passing_interceptions"] = p_reg[int_col].fillna(0.0).astype(float)
        elif "passing_interceptions" not in p_reg.columns:
            p_reg["passing_interceptions"] = 0.0
        else:
            p_reg["passing_interceptions"] = p_reg["passing_interceptions"].fillna(0.0).astype(float)
        p_reg["rush_rec_yards"] = p_reg["rushing_yards"] + p_reg["receiving_yards"]
        p_reg["pass_rush_yards"] = p_reg["passing_yards"] + p_reg["rushing_yards"]
        p_reg["anytime_tds"] = p_reg["rushing_tds"] + p_reg["receiving_tds"]

    team_last_wk = p_reg.groupby(team_col)["week"].max().to_dict() if not p_reg.empty and team_col else {}

    def get_opp_mult(opp_team: str, play_kind: str, wx: dict) -> float:
        base = 1.0
        if opp_team in team_epa.index:
            if play_kind == "pass":
                diff = team_epa.loc[opp_team, "def_pass_blend"] - lg_pass
            elif play_kind == "rush":
                diff = team_epa.loc[opp_team, "def_rush_blend"] - lg_rush
            else:
                diff = team_epa.loc[opp_team, "def_colten"] - lg_epa
            base = float(np.clip(1.0 + diff * 0.75, 0.85, 1.15))

        # Layer Colten Weather multiplier directly onto player projections
        if play_kind == "pass":
            base *= wx["pass_mult"]
        elif play_kind == "rush":
            base *= wx["rush_mult"]
        else:
            base *= (0.5 * wx["pass_mult"] + 0.5 * wx["rush_mult"])
        return float(np.clip(base, 0.72, 1.22))

    props_by_game: dict[str, dict[str, list[dict]]] = {}
    td_scorers_by_game: dict[str, list[dict]] = {}
    td_combos_by_game: dict[str, list[dict]] = {}
    first_drive_by_game: dict[str, dict] = {}

    for g in games_list:
        away, home, m_key, wx = g["away"], g["home"], g["matchup"], g["wx"]
        props_by_game[m_key] = {k: [] for k in STANDARD_PROP_SPECS}
        td_scorers_by_game[m_key] = []
        td_combos_by_game[m_key] = []

        # Team 1st Drive
        team_fd_cards = []
        wx_fd_scale = max(0.84, 1.0 + wx["total_adj"] * 0.025)
        for off_tm, def_tm in [(away, home), (home, away)]:
            if not team_fd.empty and off_tm in team_fd.index and def_tm in team_fd.index:
                off_sc = float(team_fd.loc[off_tm, "off_fd_score"])
                def_sc = float(team_fd.loc[def_tm, "def_fd_score"])
                off_td = float(team_fd.loc[off_tm, "off_fd_td"])
                def_td = float(team_fd.loc[def_tm, "def_fd_td"])
            else:
                off_sc, def_sc, off_td, def_td = 0.36, 0.36, 0.22, 0.22

            p_score = float(np.clip((0.55 * off_sc + 0.45 * def_sc) * wx_fd_scale, 0.14, 0.72))
            p_td = float(np.clip((0.55 * off_td + 0.45 * def_td) * wx_fd_scale, 0.08, 0.55))
            mkt_sc = float(np.clip(0.5 * off_sc + 0.5 * 0.37, 0.18, 0.65))
            mkt_td = float(np.clip(0.5 * off_td + 0.5 * 0.22, 0.10, 0.48))

            score_yes = {
                "id": f"fd_score_{off_tm}_{def_tm}_yes", "conflict_key": f"fd_score_{off_tm}_{def_tm}",
                "game": m_key, "team": off_tm, "player_ids": [], "type_group": "first_drive",
                "market": "1st Drive Score", "label": f"{off_tm} 1st Drive Score (Yes)",
                "model_prob": p_score, "book_odds": vigged_odds_from_prob(mkt_sc, vig=0.06),
                "detail": f"Off {off_sc*100:.0f}% vs {def_tm} Def {def_sc*100:.0f}% ({p_score*100:.0f}%)",
            }
            score_no = {
                "id": f"fd_score_{off_tm}_{def_tm}_no", "conflict_key": f"fd_score_{off_tm}_{def_tm}",
                "game": m_key, "team": off_tm, "player_ids": [], "type_group": "first_drive",
                "market": "1st Drive Score", "label": f"{off_tm} 1st Drive Score (No)",
                "model_prob": 1.0 - p_score, "book_odds": vigged_odds_from_prob(1.0 - mkt_sc, vig=0.06),
                "detail": f"Model Punt/Stop chance: {(1.0-p_score)*100:.0f}%",
            }
            td_yes = {
                "id": f"fd_td_{off_tm}_{def_tm}_yes", "conflict_key": f"fd_td_{off_tm}_{def_tm}",
                "game": m_key, "team": off_tm, "player_ids": [], "type_group": "first_drive",
                "market": "1st Drive TD", "label": f"{off_tm} 1st Drive TD (Yes)",
                "model_prob": p_td, "book_odds": vigged_odds_from_prob(mkt_td, vig=0.07),
                "detail": f"Off TD {off_td*100:.0f}% vs {def_tm} Allowed {def_td*100:.0f}% ({p_td*100:.0f}%)",
            }
            team_fd_cards.append({
                "team": off_tm, "opp": def_tm, "p_score": p_score, "p_td": p_td,
                "off_sc": off_sc, "def_sc": def_sc, "score_yes": score_yes, "score_no": score_no, "td_yes": td_yes,
            })
            for l_cand in [score_yes, score_no, td_yes]:
                ev = l_cand["model_prob"] * american_to_decimal(l_cand["book_odds"]) - 1.0
                c = dict(l_cand)
                c["ev"] = ev
                legs_by_game[m_key].append(c)
                if ev >= 0.01 and l_cand["model_prob"] >= 0.34:
                    candidate_legs.append(c)

        fd_rec_cards = []
        fd_qb_cards = []
        if p_reg.empty or not team_col or not name_col:
            first_drive_by_game[m_key] = {"teams": team_fd_cards, "recs": [], "qbs": []}
            continue

        if active_team_map:
            active_ids_in_game = {pid for pid, tm in active_team_map.items() if tm in (away, home)}
            g_players = p_reg[p_reg["player_id"].astype(str).isin(active_ids_in_game)].copy()
            g_players["_cur_team"] = g_players["player_id"].astype(str).map(active_team_map)
        else:
            g_players = p_reg[p_reg[team_col].isin([away, home])].copy()
            g_players["_cur_team"] = g_players[team_col]

        active_roster_groups = []
        for (pid_raw, pteam), grp in g_players.groupby(["player_id", "_cur_team"]):
            pid = str(pid_raw)
            if pid in ruled_out_ids:
                continue
            if active_team_map and active_team_map.get(pid) != pteam:
                continue
            grp = grp.sort_values("week")
            pname = str(grp[name_col].dropna().iloc[-1]) if grp[name_col].notna().any() else pid
            ppos = str(grp["position"].dropna().iloc[-1]) if grp["position"].notna().any() else ""
            if ppos not in ("QB", "RB", "WR", "TE"):
                continue
            if ppos == "QB":
                expected_qb1 = qb1_by_team.get(pteam)
                if expected_qb1 is not None and pid != expected_qb1:
                    continue
                role_tag = "QB1"
            else:
                rk = depth_rank_map.get((pteam, pid), 99)
                last_played = int(grp["week"].max())
                tm_latest = int(team_last_wk.get(pteam, last_played))
                if (tm_latest - last_played) > 2 and rk > (2 if ppos in ("RB", "TE") else 3):
                    continue
                role_tag = f"{ppos}{rk}" if rk <= 3 else ppos

            opp = away if pteam == home else home
            active_roster_groups.append({
                "pid": pid, "player": pname, "team": pteam, "opp": opp, "pos": ppos,
                "role_tag": role_tag, "jersey": jersey_map.get(pid, ""), "headshot": headshot_map.get(pid, ""), "grp": grp,
            })

        # --- A. STANDARD OVER/UNDER PROPS (WEATHER-ADJUSTED) ---
        for plabel, (pos_group, stat_col, kind, min_avg, dist_type) in STANDARD_PROP_SPECS.items():
            allowed_pos = set(pos_group.split("/"))
            rows = []
            for pinfo in active_roster_groups:
                if pinfo["pos"] not in allowed_pos:
                    continue
                grp = pinfo["grp"]
                if pinfo["pos"] == "QB" and stat_col in ("passing_yards", "passing_tds", "pass_rush_yards", "completions", "attempts", "passing_interceptions"):
                    if att_col and att_col in grp.columns:
                        real_starts = grp[grp[att_col] >= 10]
                        if not real_starts.empty:
                            grp = real_starts
                    vals = grp[stat_col]
                    if len(vals) < 1:
                        continue
                    raw_s = float(vals.mean())
                    raw_l4 = float(vals.tail(4).mean())
                    if len(vals) < 3:
                        priors = {
                            "passing_yards": 210.0, "passing_tds": 1.25, "pass_rush_yards": 225.0,
                            "completions": 19.5, "attempts": 30.0, "passing_interceptions": 0.70,
                        }
                        w = len(vals) / 3.0
                        season_avg = w * raw_s + (1.0 - w) * priors.get(stat_col, raw_s)
                        last4_avg = season_avg
                    else:
                        season_avg, last4_avg = raw_s, raw_l4
                else:
                    vals = grp[stat_col]
                    if len(vals) < 2:
                        continue
                    season_avg = float(vals.mean())
                    last4_avg = float(vals.tail(4).mean())

                if season_avg < min_avg:
                    continue

                mult = get_opp_mult(pinfo["opp"], kind, wx)
                # INTs slightly rise in rain/wind rather than drop
                if stat_col == "passing_interceptions" and wx["is_bad"]:
                    mult = min(1.22, 1.0 + (1.0 - wx["pass_mult"]) * 0.85)

                proj = (0.60 * season_avg + 0.40 * last4_avg) * mult
                std_val = max(float(vals.std(ddof=0)), season_avg * 0.22, 0.75)

                if dist_type == "poisson_15":
                    est_line = 1.5
                    p_over = float(np.clip(poisson_ge_2(proj), 0.12, 0.86))
                    p_under = 1.0 - p_over
                    mkt_over = float(np.clip(poisson_ge_2(season_avg), 0.15, 0.82))
                    over_odds = vigged_odds_from_prob(mkt_over, vig=0.06)
                    under_odds = vigged_odds_from_prob(1.0 - mkt_over, vig=0.06)
                elif dist_type == "poisson_05":
                    est_line = 0.5
                    p_over = float(np.clip(poisson_ge_1(proj), 0.15, 0.84))
                    p_under = 1.0 - p_over
                    mkt_over = float(np.clip(poisson_ge_1(season_avg), 0.18, 0.80))
                    over_odds = vigged_odds_from_prob(mkt_over, vig=0.06)
                    under_odds = vigged_odds_from_prob(1.0 - mkt_over, vig=0.06)
                else:
                    est_line = math.floor(season_avg) + 0.5
                    p_over = float(np.clip(norm_cdf((proj - est_line) / std_val), 0.15, 0.85))
                    p_under = 1.0 - p_over
                    over_odds, under_odds = -115, -115

                conflict_key = f"prop_{pinfo['pid']}_{plabel}"
                over_leg = {
                    "id": f"prop_{pinfo['pid']}_{plabel}_Over", "conflict_key": conflict_key, "game": m_key,
                    "team": pinfo["team"], "player_ids": [pinfo["pid"]], "type_group": "prop", "market": plabel,
                    "label": f"{pinfo['player']} Over {est_line} {plabel}", "model_prob": p_over,
                    "book_odds": over_odds, "detail": f"Colten proj {proj:.1f} ({p_over*100:.0f}% Over)",
                }
                under_leg = {
                    "id": f"prop_{pinfo['pid']}_{plabel}_Under", "conflict_key": conflict_key, "game": m_key,
                    "team": pinfo["team"], "player_ids": [pinfo["pid"]], "type_group": "prop", "market": plabel,
                    "label": f"{pinfo['player']} Under {est_line} {plabel}", "model_prob": p_under,
                    "book_odds": under_odds, "detail": f"Colten proj {proj:.1f} ({p_under*100:.0f}% Under)",
                }

                rows.append({
                    "player_id": pinfo["pid"], "player": pinfo["player"], "team": pinfo["team"], "opp": pinfo["opp"],
                    "pos": pinfo["pos"], "role_tag": pinfo["role_tag"], "jersey": pinfo["jersey"],
                    "headshot": pinfo["headshot"], "prop_label": plabel, "dist_type": dist_type,
                    "conflict_key": conflict_key, "proj": proj, "est_line": est_line, "season_avg": season_avg,
                    "last4_avg": last4_avg, "std": std_val, "mult_pct": (mult - 1.0) * 100.0,
                    "p_over": p_over, "p_under": p_under, "over_odds": over_odds, "under_odds": under_odds,
                    "history": vals.tolist(), "over_leg": over_leg, "under_leg": under_leg,
                })

                # Add best side to Single-Team & Single-Game pools
                best_l = dict(over_leg if p_over >= p_under else under_leg)
                best_l["ev"] = best_l["model_prob"] * american_to_decimal(best_l["book_odds"]) - 1.0
                player_legs_by_team[pinfo["team"]].append(best_l)
                legs_by_game[m_key].append(best_l)

            rows.sort(key=lambda x: x["proj"], reverse=True)
            props_by_game[m_key][plabel] = rows

            if plabel in ("Pass Yds", "Pass TDs", "Pass + Rush", "Completions", "Rush Yds", "Carries", "Rec Yds", "Receptions", "Rush + Rec"):
                for pr in rows[:2]:
                    best_leg = pr["over_leg"] if pr["p_over"] >= pr["p_under"] else pr["under_leg"]
                    ev = best_leg["model_prob"] * american_to_decimal(best_leg["book_odds"]) - 1.0
                    if best_leg["model_prob"] >= 0.53 and ev >= -0.02:
                        cand = dict(best_leg)
                        cand["ev"] = ev
                        candidate_legs.append(cand)

        # --- B. ANYTIME TD & 2+ TDs (RED-ZONE + WEATHER ADJUSTED) ---
        td_cards = []
        for pinfo in active_roster_groups:
            grp = pinfo["grp"]
            if len(grp) < 2:
                continue
            td_vals = grp["anytime_tds"]
            season_td_pg = float(td_vals.mean())
            last4_td_pg = float(td_vals.tail(4).mean())
            if season_td_pg < 0.14 and last4_td_pg < 0.25:
                continue

            kind = "rush" if pinfo["pos"] in ("RB", "QB") else "pass"
            mult = get_opp_mult(pinfo["opp"], kind, wx)
            # Red-zone TD adjustment
            tm_rz = float(team_epa.loc[pinfo["team"], "rz_off_td"]) if pinfo["team"] in team_epa.index else lg_rz
            opp_rz = float(team_epa.loc[pinfo["opp"], "rz_def_td"]) if pinfo["opp"] in team_epa.index else lg_rz
            rz_mult = float(np.clip(1.0 + ((tm_rz + opp_rz) / 2.0 - lg_rz) * 0.65, 0.88, 1.14))

            lam = max((0.60 * season_td_pg + 0.40 * last4_td_pg) * mult * rz_mult, 0.08)
            p_atd = float(np.clip(poisson_ge_1(lam), 0.10, 0.80))
            p_2td = float(np.clip(poisson_ge_2(lam), 0.02, 0.48))

            mkt_atd = float(np.clip(poisson_ge_1(max(season_td_pg, 0.10)), 0.10, 0.76))
            mkt_2td = float(np.clip(poisson_ge_2(max(season_td_pg, 0.10)), 0.02, 0.42))
            atd_odds = vigged_odds_from_prob(mkt_atd, vig=0.07)
            two_td_odds = vigged_odds_from_prob(mkt_2td, vig=0.09)

            atd_leg = {
                "id": f"atd_{pinfo['pid']}", "conflict_key": f"td_{pinfo['pid']}", "game": m_key,
                "team": pinfo["team"], "player_ids": [pinfo["pid"]], "type_group": "td",
                "market": "Anytime TD", "label": f"{pinfo['player']} Anytime TD",
                "model_prob": p_atd, "book_odds": atd_odds,
                "detail": f"Colten {p_atd*100:.0f}% • {season_td_pg:.2f} TD/g (L4: {last4_td_pg:.2f})",
            }
            two_td_leg = {
                "id": f"td2_{pinfo['pid']}", "conflict_key": f"td_{pinfo['pid']}", "game": m_key,
                "team": pinfo["team"], "player_ids": [pinfo["pid"]], "type_group": "td",
                "market": "2+ TDs", "label": f"{pinfo['player']} 2+ TDs",
                "model_prob": p_2td, "book_odds": two_td_odds,
                "detail": f"Colten {p_2td*100:.0f}% • Fair {format_odds(prob_to_american(p_2td))}",
            }

            td_cards.append({
                "player_id": pinfo["pid"], "player": pinfo["player"], "team": pinfo["team"], "opp": pinfo["opp"],
                "pos": pinfo["pos"], "role_tag": pinfo["role_tag"], "jersey": pinfo["jersey"],
                "headshot": pinfo["headshot"], "lam": lam, "season_td_pg": season_td_pg,
                "last4_td_pg": last4_td_pg, "total_tds": int(td_vals.sum()), "games_played": len(td_vals),
                "mult_pct": (mult * rz_mult - 1.0) * 100.0, "p_atd": p_atd, "p_2td": p_2td,
                "atd_odds": atd_odds, "two_td_odds": two_td_odds, "atd_leg": atd_leg, "two_td_leg": two_td_leg,
            })

            atd_c = dict(atd_leg)
            atd_c["ev"] = atd_c["model_prob"] * american_to_decimal(atd_c["book_odds"]) - 1.0
            player_legs_by_team[pinfo["team"]].append(atd_c)
            legs_by_game[m_key].append(atd_c)

        td_cards.sort(key=lambda x: x["p_atd"], reverse=True)
        td_scorers_by_game[m_key] = td_cards
        for tc in td_cards[:4]:
            ev = tc["p_atd"] * american_to_decimal(tc["atd_odds"]) - 1.0
            if tc["p_atd"] >= 0.34 and ev >= -0.01:
                c = dict(tc["atd_leg"])
                c["ev"] = ev
                candidate_legs.append(c)

        # --- C. COMBINED PLAYER TDs ---
        combo_cards = []
        away_tds = [t for t in td_cards if t["team"] == away][:2]
        home_tds = [t for t in td_cards if t["team"] == home][:2]
        combo_pairs = []
        if len(away_tds) >= 2:
            combo_pairs.append(("Teammate Duo", away_tds[0], away_tds[1], True))
        if len(home_tds) >= 2:
            combo_pairs.append(("Teammate Duo", home_tds[0], home_tds[1], True))
        if away_tds and home_tds:
            combo_pairs.append(("Star Head-to-Head", away_tds[0], home_tds[0], False))
            if len(away_tds) >= 2 and len(home_tds) >= 2:
                combo_pairs.append(("Secondary Duo", away_tds[1], home_tds[1], False))

        for tag, p1, p2, same_team in combo_pairs:
            lam_sum = p1["lam"] + p2["lam"]
            base_sum = p1["season_td_pg"] + p2["season_td_pg"]
            p_comb_2 = float(np.clip(poisson_ge_2(lam_sum), 0.12, 0.85))
            mkt_comb_2 = float(np.clip(poisson_ge_2(max(base_sum, 0.25)), 0.12, 0.82))
            comb_2_odds = vigged_odds_from_prob(mkt_comb_2, vig=0.07)

            p_both_1 = float(np.clip(p1["p_atd"] * p2["p_atd"], 0.05, 0.65))
            mkt_both_1 = float(np.clip(poisson_ge_1(p1["season_td_pg"]) * poisson_ge_1(p2["season_td_pg"]), 0.05, 0.60))
            both_1_odds = vigged_odds_from_prob(mkt_both_1, vig=0.08)

            ckey = f"combo_td_{p1['player_id']}_{p2['player_id']}"
            comb_2_leg = {
                "id": f"comb2td_{p1['player_id']}_{p2['player_id']}", "conflict_key": ckey, "game": m_key,
                "team": p1["team"], "player_ids": [p1["player_id"], p2["player_id"]], "type_group": "td_combo",
                "market": "Combined TDs", "label": f"{p1['player']} + {p2['player']} Combined 2+ TDs",
                "model_prob": p_comb_2, "book_odds": comb_2_odds,
                "detail": f"Expected {lam_sum:.2f} combined TDs ({p_comb_2*100:.0f}%)",
            }
            both_1_leg = {
                "id": f"both1td_{p1['player_id']}_{p2['player_id']}", "conflict_key": ckey, "game": m_key,
                "team": p1["team"], "player_ids": [p1["player_id"], p2["player_id"]], "type_group": "td_combo",
                "market": "Both Score TD", "label": f"{p1['player']} & {p2['player']} Both Score TD",
                "model_prob": p_both_1, "book_odds": both_1_odds,
                "detail": f"Colten {p_both_1*100:.0f}% • Fair {format_odds(prob_to_american(p_both_1))}",
            }
            combo_cards.append({
                "tag": tag, "p1": p1, "p2": p2, "lam_sum": lam_sum, "p_comb_2": p_comb_2, "p_both_1": p_both_1,
                "comb_2_odds": comb_2_odds, "both_1_odds": both_1_odds, "comb_2_leg": comb_2_leg, "both_1_leg": both_1_leg,
            })

            ev_c = p_comb_2 * american_to_decimal(comb_2_odds) - 1.0
            c2 = dict(comb_2_leg)
            c2["ev"] = ev_c
            legs_by_game[m_key].append(c2)
            if same_team:
                player_legs_by_team[p1["team"]].append(c2)
            if p_comb_2 >= 0.36 and ev_c >= 0.0:
                candidate_legs.append(c2)

        td_combos_by_game[m_key] = combo_cards

        # --- D. PLAYER 1ST-DRIVE PROPS ---
        for pinfo in active_roster_groups:
            grp = pinfo["grp"]
            n_g = len(grp)
            if pinfo["pos"] in ("WR", "TE", "RB") and n_g >= 3 and grp["receptions"].mean() >= 2.5:
                fd_hits = rec_fd_games.get(pinfo["pid"], 0)
                raw_rate = min(fd_hits / n_g, 0.90)
                mult = get_opp_mult(pinfo["opp"], "pass", wx)
                p_fd_rec = float(np.clip(((fd_hits + 0.8) / (n_g + 2.5)) * mult, 0.14, 0.78))
                mkt_rate = float(np.clip((fd_hits + 1.0) / (n_g + 3.0), 0.16, 0.74))
                yes_odds = vigged_odds_from_prob(mkt_rate, vig=0.06)
                no_odds = vigged_odds_from_prob(1.0 - mkt_rate, vig=0.06)
                ckey = f"fd_rec_{pinfo['pid']}"

                yes_leg = {
                    "id": f"fd_rec_{pinfo['pid']}_yes", "conflict_key": ckey, "game": m_key, "team": pinfo["team"],
                    "player_ids": [pinfo["pid"]], "type_group": "first_drive", "market": "1st Drive Rec",
                    "label": f"{pinfo['player']} 1st Drive 1+ Rec", "model_prob": p_fd_rec, "book_odds": yes_odds,
                    "detail": f"Hit {fd_hits}/{n_g} gms ({raw_rate*100:.0f}%) • Colten {p_fd_rec*100:.0f}%",
                }
                no_leg = {
                    "id": f"fd_rec_{pinfo['pid']}_no", "conflict_key": ckey, "game": m_key, "team": pinfo["team"],
                    "player_ids": [pinfo["pid"]], "type_group": "first_drive", "market": "1st Drive Rec",
                    "label": f"{pinfo['player']} 1st Drive 0 Rec", "model_prob": 1.0 - p_fd_rec, "book_odds": no_odds,
                    "detail": f"Model No-Catch chance: {(1.0-p_fd_rec)*100:.0f}%",
                }
                fd_rec_cards.append({
                    "player_id": pinfo["pid"], "player": pinfo["player"], "team": pinfo["team"], "opp": pinfo["opp"],
                    "role_tag": pinfo["role_tag"], "jersey": pinfo["jersey"], "headshot": pinfo["headshot"],
                    "fd_hits": fd_hits, "n_g": n_g, "p_yes": p_fd_rec, "yes_odds": yes_odds, "no_odds": no_odds,
                    "yes_leg": yes_leg, "no_leg": no_leg,
                })
                yc = dict(yes_leg)
                yc["ev"] = yc["model_prob"] * american_to_decimal(yc["book_odds"]) - 1.0
                player_legs_by_team[pinfo["team"]].append(yc)
                legs_by_game[m_key].append(yc)

            elif pinfo["pos"] == "QB":
                qb_list = qb_fd_yds.get(pinfo["pid"], [])
                if len(qb_list) >= 2:
                    avg_fd_y = float(np.mean(qb_list))
                    std_fd_y = max(float(np.std(qb_list)), 14.0)
                    mult = get_opp_mult(pinfo["opp"], "pass", wx)
                    proj_fd_y = avg_fd_y * mult
                    line_fd_y = max(math.floor(avg_fd_y) + 0.5, 14.5)
                    p_ov = float(np.clip(norm_cdf((proj_fd_y - line_fd_y) / std_fd_y), 0.20, 0.80))
                    p_un = 1.0 - p_ov
                    ckey = f"fd_qbyds_{pinfo['pid']}"
                    ov_leg = {
                        "id": f"fd_qbyds_{pinfo['pid']}_ov", "conflict_key": ckey, "game": m_key, "team": pinfo["team"],
                        "player_ids": [pinfo["pid"]], "type_group": "first_drive", "market": "1st Drive Pass Yds",
                        "label": f"{pinfo['player']} 1st Drive Over {line_fd_y} Pass Yds", "model_prob": p_ov,
                        "book_odds": -115, "detail": f"Avg {avg_fd_y:.1f} yds on 1st drive • Proj {proj_fd_y:.1f}",
                    }
                    un_leg = {
                        "id": f"fd_qbyds_{pinfo['pid']}_un", "conflict_key": ckey, "game": m_key, "team": pinfo["team"],
                        "player_ids": [pinfo["pid"]], "type_group": "first_drive", "market": "1st Drive Pass Yds",
                        "label": f"{pinfo['player']} 1st Drive Under {line_fd_y} Pass Yds", "model_prob": p_un,
                        "book_odds": -115, "detail": f"Avg {avg_fd_y:.1f} yds on 1st drive • Proj {proj_fd_y:.1f}",
                    }
                    fd_qb_cards.append({
                        "player_id": pinfo["pid"], "player": pinfo["player"], "team": pinfo["team"], "opp": pinfo["opp"],
                        "role_tag": "QB1", "jersey": pinfo["jersey"], "headshot": pinfo["headshot"],
                        "avg_fd_y": avg_fd_y, "proj_fd_y": proj_fd_y, "line_fd_y": line_fd_y,
                        "p_ov": p_ov, "p_un": p_un, "ov_leg": ov_leg, "un_leg": un_leg,
                    })
                    qb_b = dict(ov_leg if p_ov >= p_un else un_leg)
                    qb_b["ev"] = qb_b["model_prob"] * american_to_decimal(qb_b["book_odds"]) - 1.0
                    player_legs_by_team[pinfo["team"]].append(qb_b)
                    legs_by_game[m_key].append(qb_b)

        fd_rec_cards.sort(key=lambda x: x["p_yes"], reverse=True)
        first_drive_by_game[m_key] = {"teams": team_fd_cards, "recs": fd_rec_cards[:8], "qbs": fd_qb_cards}
        for rcard in fd_rec_cards[:2]:
            ev = rcard["p_yes"] * american_to_decimal(rcard["yes_odds"]) - 1.0
            if rcard["p_yes"] >= 0.40 and ev >= 0.01:
                c = dict(rcard["yes_leg"])
                c["ev"] = ev
                candidate_legs.append(c)

    wx_tag = f"Live Weather ({wx_live_count} outdoor)" if wx_live_count > 0 else "Roof & Weather Engine"
    return {
        "team_meta": team_meta,
        "games_list": games_list,
        "props_by_game": props_by_game,
        "td_scorers_by_game": td_scorers_by_game,
        "td_combos_by_game": td_combos_by_game,
        "first_drive_by_game": first_drive_by_game,
        "candidate_legs": candidate_legs,
        "legs_by_game": legs_by_game,
        "player_legs_by_team": player_legs_by_team,
        "filter_note": " + ".join(filter_status + [wx_tag]),
    }

# ---------------------------------------------------------
# 8. INSTANT CALLBACKS & LOGO-PICKER COMPONENTS
# ---------------------------------------------------------
for key, default_val in [
    ("slip", {}),
    ("hidden_players", {}),
    ("active_nav", "🏈 Games"),
    ("parlay_scope", "🌐 Full Week"),
    ("parlay_mix", "All Markets"),
    ("avatar_style", "📸 Photos"),
]:
    if key not in st.session_state:
        st.session_state[key] = default_val

def toggle_leg(leg: dict):
    lid = leg["id"]
    if lid in st.session_state.slip:
        del st.session_state.slip[lid]
        return
    ckey = leg.get("conflict_key")
    if ckey:
        for k in [k for k, v in st.session_state.slip.items() if v.get("conflict_key") == ckey]:
            del st.session_state.slip[k]
    st.session_state.slip[lid] = leg

def add_leg_replace_conflict(leg: dict):
    ckey = leg.get("conflict_key")
    if ckey:
        for k in [k for k, v in st.session_state.slip.items() if v.get("conflict_key") == ckey]:
            del st.session_state.slip[k]
    st.session_state.slip[leg["id"]] = leg

def hide_player(pid: str, pname: str):
    st.session_state.hidden_players[pid] = pname
    for k in [k for k, v in st.session_state.slip.items() if pid in v.get("player_ids", [])]:
        del st.session_state.slip[k]

def unhide_player(pid: str):
    st.session_state.hidden_players.pop(pid, None)

def unhide_all_players():
    st.session_state.hidden_players = {}

def remove_leg(lid: str):
    st.session_state.slip.pop(lid, None)

def clear_slip():
    st.session_state.slip = {}

def set_nav(target: str):
    st.session_state.active_nav = target

def set_state_val(state_key: str, val):
    st.session_state[state_key] = val

def load_parlay_to_slip(legs: list[dict]):
    st.session_state.slip = {leg["id"]: leg for leg in legs}
    st.session_state.active_nav = "🎫 Bet Slip"

def shift_week(new_week: int):
    st.session_state.selected_week = new_week

def render_hidden_players_bar(prefix: str):
    hidden = st.session_state.hidden_players
    if not hidden:
        return
    with st.expander(f"👁️ Hidden Players ({len(hidden)}) — Excluded from Props & Parlays", expanded=False):
        h_cols = st.columns(2)
        for idx, (pid, pname) in enumerate(list(hidden.items())):
            with h_cols[idx % 2]:
                st.button(f"↩ Restore {pname}", key=f"{prefix}_unhide_{pid}", use_container_width=True, on_click=unhide_player, args=(pid,))
        st.button("Restore All Hidden Players", key=f"{prefix}_unhide_all", type="secondary", use_container_width=True, on_click=unhide_all_players)

def render_game_logo_picker(games_list: list[dict], team_meta: dict, state_key: str, prefix: str) -> dict:
    """Visual game picker showing real NFL team logos instead of plain text acronyms."""
    matchup_names = [g["matchup"] for g in games_list]
    if state_key not in st.session_state or st.session_state[state_key] not in matchup_names:
        st.session_state[state_key] = matchup_names[0]
    cur_g = next(g for g in games_list if g["matchup"] == st.session_state[state_key])

    alogo = team_logo_html(cur_g["away"], team_meta, "team-logo-md")
    hlogo = team_logo_html(cur_g["home"], team_meta, "team-logo-md")
    wx = cur_g["wx"]
    wx_cls = "wx-pill-alert" if wx["is_bad"] else "wx-pill"

    st.markdown(
        f"""
        <div class="sb-card" style="padding:10px 13px; border-left:4px solid #00E676;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                <div class="sb-teams-inline">
                    {alogo} <span>{cur_g['away']}</span>
                    <span style="color:#64748B; font-size:0.85rem;">@</span>
                    {hlogo} <span>{cur_g['home']}</span>
                </div>
                <span style="font-size:0.78rem; color:#94A3B8;">Model: <b style="color:#F8FAFC;">{cur_g['away_pts']:.1f} – {cur_g['home_pts']:.1f}</b></span>
            </div>
            <div class="{wx_cls}">{wx['icon']} {html.escape(wx['label'])}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("🔄 Tap to Switch Game (Team Logos)", expanded=False):
        cols = st.columns(2)
        for idx, g in enumerate(games_list):
            is_sel = g["matchup"] == st.session_state[state_key]
            a_md = team_logo_md(g["away"], team_meta)
            h_md = team_logo_md(g["home"], team_meta)
            wx_ic = f" {g['wx']['icon']}" if g["wx"]["is_bad"] else ""
            label = f"{'✓ ' if is_sel else ''}{a_md}{g['away']} @ {h_md}{g['home']}{wx_ic}"
            with cols[idx % 2]:
                st.button(
                    label,
                    key=f"{prefix}_gm_{g['matchup']}",
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                    on_click=set_state_val,
                    args=(state_key, g["matchup"]),
                )
    return cur_g

def render_team_logo_picker(games_list: list[dict], team_meta: dict, state_key: str, prefix: str) -> str:
    """Visual team picker with real NFL logos for Team-Specific Parlays."""
    teams_in_week = sorted({t for g in games_list for t in (g["away"], g["home"])})
    if state_key not in st.session_state or st.session_state[state_key] not in teams_in_week:
        st.session_state[state_key] = teams_in_week[0]
    cur_t = st.session_state[state_key]

    cur_game = next((g for g in games_list if cur_t in (g["away"], g["home"])), None)
    opp_txt = ""
    if cur_game:
        opp = cur_game["home"] if cur_game["away"] == cur_t else cur_game["away"]
        opp_txt = f"vs {opp} • {cur_game['wx']['icon']} {cur_game['wx']['label']}"

    tlogo = team_logo_html(cur_t, team_meta, "team-logo-md")
    nick = team_meta.get(cur_t, {}).get("nick", cur_t)
    st.markdown(
        f"""
        <div class="sb-card" style="padding:10px 13px; border-left:4px solid #38BDF8;">
            <div class="sb-teams-inline">{tlogo} <span>{html.escape(nick)} ({cur_t}) — Team Players Only</span></div>
            <div style="font-size:0.76rem; color:#94A3B8; margin-top:4px;">{html.escape(opp_txt)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("🛡️ Tap to Pick a Team (Team Logos)", expanded=False):
        cols = st.columns(3)
        for idx, tm in enumerate(teams_in_week):
            is_sel = tm == cur_t
            t_md = team_logo_md(tm, team_meta)
            with cols[idx % 3]:
                st.button(
                    f"{'✓ ' if is_sel else ''}{t_md}{tm}",
                    key=f"{prefix}_tm_{tm}",
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                    on_click=set_state_val,
                    args=(state_key, tm),
                )
    return cur_t

# ---------------------------------------------------------
# 9. LOAD CACHED WEEK BUNDLE & HEADER UI
# ---------------------------------------------------------
with st.spinner("Running The Colten Model (EPA + Weather + Rosters)..."):
    all_weeks, default_week = get_season_weeks(SEASON)
    if "selected_week" not in st.session_state or st.session_state.selected_week not in all_weeks:
        st.session_state.selected_week = default_week
    bundle = compute_week_bundle(SEASON, st.session_state.selected_week)

team_meta = bundle["team_meta"]
games_list = bundle["games_list"]
props_by_game = bundle["props_by_game"]
td_scorers_by_game = bundle["td_scorers_by_game"]
td_combos_by_game = bundle["td_combos_by_game"]
first_drive_by_game = bundle["first_drive_by_game"]
hidden_ids = set(st.session_state.hidden_players.keys())

st.markdown(
    f"""
<div class="hero-banner">
    <div class="hero-title">🏈 THE COLTEN MODEL <span style="color:#00E676; font-size:0.85rem;">• WEEK {st.session_state.selected_week}</span></div>
    <div class="hero-sub">EPA + Success Rate + Weather + Rest + Turnover Regression • {html.escape(bundle['filter_note'])}</div>
</div>
""",
    unsafe_allow_html=True,
)

# Week Selector
wk_idx = all_weeks.index(st.session_state.selected_week)
wc1, wc2, wc3 = st.columns([1, 2, 1])
with wc1:
    st.button("◀ Prev", use_container_width=True, disabled=(wk_idx == 0), on_click=shift_week, args=(all_weeks[max(0, wk_idx - 1)],))
with wc2:
    st.markdown(f"<div style='text-align:center; padding-top:7px; font-weight:800; color:#E2E8F0;'>2026 Week {st.session_state.selected_week}</div>", unsafe_allow_html=True)
with wc3:
    st.button("Next ▶", use_container_width=True, disabled=(wk_idx == len(all_weeks) - 1), on_click=shift_week, args=(all_weeks[min(len(all_weeks) - 1, wk_idx + 1)],))

# Navigation Bar
nav_options = ["🏈 Games", "🎯 Props", "⚡ Parlays", "🎫 Bet Slip"]
st.segmented_control("Navigate", options=nav_options, key="active_nav", selection_mode="single", label_visibility="collapsed")
active_view = st.session_state.active_nav or "🏈 Games"

# Floating Active Slip Banner
slip_count = len(st.session_state.slip)
if slip_count > 0 and active_view != "🎫 Bet Slip":
    slip_prob = float(np.prod([l["model_prob"] for l in st.session_state.slip.values()]))
    slip_fair = prob_to_american(slip_prob)
    sc1, sc2 = st.columns([3, 1.3])
    with sc1:
        st.markdown(
            f"""
            <div class="slip-strip">
                <span style="color:#00E676; font-weight:800;">🎫 {slip_count}-Leg Parlay Active</span><br/>
                <span style="color:#CBD5E1; font-size:0.79rem;">Colten Hit Chance: <b>{slip_prob*100:.1f}%</b> • Fair Odds: <b>{format_odds(slip_fair)}</b></span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sc2:
        st.button("Open Slip →", type="primary", use_container_width=True, on_click=set_nav, args=("🎫 Bet Slip",))

# =========================================================
# VIEW 1: GAMES (THE COLTEN MODEL + WEATHER + LOGOS)
# =========================================================
if active_view == "🏈 Games":
    with st.expander("🧠 Inside The Colten Model (Plain English)", expanded=False):
        st.markdown(
            """
            - **EPA + Play Success Rate:** Blends `nflfastR` EPA with play-by-play success rate so lucky fluke plays don't distort ratings.
            - **Live Stadium Weather:** Pulls kickoff-window wind, rain, snow, and freezing temps for open-air stadiums. Bad weather lowers totals and passing props while boosting run-heavy teams.
            - **Turnover Regression:** Fades teams relying on unsustainable fumble/INT luck and boosts unlucky teams with strong play efficiency.
            - **Rest, Red Zone & Divisional:** Credits bye/mini-bye rest advantages, red-zone TD conversion rates, Denver altitude, and tightens divisional spreads.
            """
        )

    if not games_list:
        st.info("No games found for this week.")
    else:
        for g in games_list:
            edge_pts = g["abs_spread_edge"]
            if edge_pts >= 3.0:
                badge = f'<span class="edge-badge-strong">🔥 STRONG EDGE (+{edge_pts:.1f} pts)</span>'
            elif edge_pts >= 1.5:
                badge = f'<span class="edge-badge-mild">✅ SLIGHT EDGE (+{edge_pts:.1f} pts)</span>'
            else:
                badge = '<span class="edge-badge-even">⚖️ CLOSE TO VEGAS</span>'

            fav_is_home = g["model_home_win_p"] >= g["model_away_win_p"]
            fav_name = g["home"] if fav_is_home else g["away"]
            m_pct = (g["model_home_win_p"] if fav_is_home else g["model_away_win_p"]) * 100
            v_pct = (g["vegas_home_win_p"] if fav_is_home else g["vegas_away_win_p"]) * 100

            away_logo = team_logo_html(g["away"], team_meta, "team-logo-md")
            home_logo = team_logo_html(g["home"], team_meta, "team-logo-md")
            wx = g["wx"]
            wx_cls = "wx-pill-alert" if wx["is_bad"] else "wx-pill"
            factor_html = "".join(f'<span class="factor-tag">{html.escape(f)}</span>' for f in g["factors"])

            st.markdown(
                f"""
                <div class="sb-card">
                    <div class="sb-matchup-row">
                        <div class="sb-teams-inline">
                            {away_logo} <span>{g['away']}</span>
                            <span style="color:#64748B; font-size:0.85rem;">@</span>
                            {home_logo} <span>{g['home']}</span>
                        </div>
                        {badge}
                    </div>
                    <div class="sb-score">
                        Colten Score: <b style="color:#F8FAFC;">{g['away']} {g['away_pts']:.1f} – {g['home']} {g['home_pts']:.1f}</b>
                        &nbsp;•&nbsp; Total: <b>{g['proj_total']:.1f}</b>
                    </div>
                    <div class="{wx_cls}">{wx['icon']} {html.escape(wx['label'])}</div>
                    <div class="factor-strip">{factor_html}</div>
                    <div class="prob-wrap">
                        <div class="prob-labels">
                            <span>🟢 Colten Win Chance ({fav_name})</span>
                            <b style="color:#00E676;">{m_pct:.0f}%</b>
                        </div>
                        <div class="prob-track"><div class="prob-fill-model" style="width:{m_pct:.0f}%;"></div></div>
                    </div>
                    <div class="prob-wrap">
                        <div class="prob-labels">
                            <span>🔵 Vegas Implied Chance ({fav_name})</span>
                            <b style="color:#38BDF8;">{v_pct:.0f}%</b>
                        </div>
                        <div class="prob-track"><div class="prob-fill-vegas" style="width:{v_pct:.0f}%;"></div></div>
                    </div>
                    <div style="font-size:0.78rem; color:#94A3B8; margin-top:6px;">💡 {html.escape(g['reason'])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            legs = g["legs"]
            r1c1, r1c2, r1c3 = st.columns(3)
            with r1c1:
                leg = legs["away_sp"]
                sel = leg["id"] in st.session_state.slip
                st.button(f"{'✓ ' if sel else ''}{g['away_sp_label']}\n({g['away_cover_p']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
            with r1c2:
                leg = legs["away_ml"]
                sel = leg["id"] in st.session_state.slip
                st.button(f"{'✓ ' if sel else ''}{g['away']} ML {format_odds(g['away_ml'])}\n({g['model_away_win_p']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
            with r1c3:
                leg = legs["over"]
                sel = leg["id"] in st.session_state.slip
                st.button(f"{'✓ ' if sel else ''}Over {g['vegas_total']:.1f}\n({g['over_p']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))

            r2c1, r2c2, r2c3 = st.columns(3)
            with r2c1:
                leg = legs["home_sp"]
                sel = leg["id"] in st.session_state.slip
                st.button(f"{'✓ ' if sel else ''}{g['home_sp_label']}\n({g['home_cover_p']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
            with r2c2:
                leg = legs["home_ml"]
                sel = leg["id"] in st.session_state.slip
                st.button(f"{'✓ ' if sel else ''}{g['home']} ML {format_odds(g['home_ml'])}\n({g['model_home_win_p']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
            with r2c3:
                leg = legs["under"]
                sel = leg["id"] in st.session_state.slip
                st.button(f"{'✓ ' if sel else ''}Under {g['vegas_total']:.1f}\n({g['under_p']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))

            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

# =========================================================
# VIEW 2: PROPS (LOGO GAME PICKER + 14 MARKETS + HIDE)
# =========================================================
elif active_view == "🎯 Props":
    if not games_list:
        st.info("No games available for this week.")
    else:
        render_hidden_players_bar("props")

        top_r1, top_r2 = st.columns([2.2, 1.4])
        with top_r1:
            st.markdown("**1. Selected Game**")
        with top_r2:
            st.segmented_control("Avatar", options=["📸 Photos", "👕 Jerseys"], key="avatar_style", selection_mode="single", label_visibility="collapsed")
        avatar_style = st.session_state.avatar_style or "📸 Photos"

        cur_g = render_game_logo_picker(games_list, team_meta, "prop_game", "props")
        cur_game = cur_g["matchup"]

        if "prop_cat" not in st.session_state or st.session_state.prop_cat not in ALL_PROP_CATEGORIES:
            st.session_state.prop_cat = ALL_PROP_CATEGORIES[0]

        st.markdown("**2. Tap a Prop Category**")
        sel_cat = st.pills("Category", options=ALL_PROP_CATEGORIES, default=st.session_state.prop_cat, selection_mode="single", label_visibility="collapsed")
        if sel_cat is not None:
            st.session_state.prop_cat = sel_cat
        cur_cat = st.session_state.prop_cat

        # --- ANYTIME TD ---
        if cur_cat == "🔥 Anytime TD":
            td_rows = [t for t in td_scorers_by_game.get(cur_game, []) if t["player_id"] not in hidden_ids]
            if not td_rows:
                st.info("No active TD scorers found for this game.")
            else:
                st.caption("Red-zone & weather-adjusted TD model. Tap **Anytime TD** or **2+ TDs** to add to your Bet Slip.")
                for tc in td_rows[:12]:
                    vis = player_visual_html(tc["headshot"], tc["jersey"], tc["team"], team_meta, avatar_style)
                    tlogo = team_logo_html(tc["team"], team_meta, "team-logo-sm")
                    adj_c = "#00E676" if tc["mult_pct"] >= 0 else "#F87171"

                    hc1, hc2 = st.columns([4.4, 1.0])
                    with hc1:
                        st.markdown(
                            f"""
                            <div class="sb-card" style="padding:10px 12px; display:flex; align-items:center; gap:11px; margin-bottom:4px;">
                                {vis}
                                <div style="flex:1; min-width:0;">
                                    <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
                                        <div style="font-weight:800; color:#F8FAFC; font-size:0.96rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(tc['player'])}</div>
                                        <span style="color:{adj_c}; font-weight:700; font-size:0.75rem; white-space:nowrap;">Adj {tc['mult_pct']:+.1f}%</span>
                                    </div>
                                    <div style="font-size:0.78rem; color:#94A3B8; margin-top:1px;">{tlogo} {tc['team']} {tc['role_tag']} vs {tc['opp']} • {tc['total_tds']} TDs in {tc['games_played']} gms</div>
                                    <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">Expected TDs: <b style="color:#00E676;">{tc['lam']:.2f}</b> • Fair Anytime: <b>{format_odds(prob_to_american(tc['p_atd']))}</b></div>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    with hc2:
                        st.button("✕ Hide", key=f"hide_atd_{tc['player_id']}", use_container_width=True, on_click=hide_player, args=(tc["player_id"], tc["player"]))
                    b1, b2 = st.columns(2)
                    with b1:
                        leg = tc["atd_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Anytime TD {format_odds(tc['atd_odds'])} ({tc['p_atd']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
                    with b2:
                        leg = tc["two_td_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}2+ TDs {format_odds(tc['two_td_odds'])} ({tc['p_2td']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))

        # --- TD COMBOS ---
        elif cur_cat == "🤝 TD Combos":
            combos = [c for c in td_combos_by_game.get(cur_game, []) if c["p1"]["player_id"] not in hidden_ids and c["p2"]["player_id"] not in hidden_ids]
            if not combos:
                st.info("Not enough active TD scorers to form player combos for this game.")
            else:
                for cc in combos:
                    p1, p2 = cc["p1"], cc["p2"]
                    v1 = player_visual_html(p1["headshot"], p1["jersey"], p1["team"], team_meta, avatar_style)
                    v2 = player_visual_html(p2["headshot"], p2["jersey"], p2["team"], team_meta, avatar_style)
                    l1 = team_logo_html(p1["team"], team_meta, "team-logo-sm")
                    l2 = team_logo_html(p2["team"], team_meta, "team-logo-sm")
                    st.markdown(
                        f"""
                        <div class="sb-card" style="padding:11px 13px;">
                            <div style="display:flex; align-items:center; justify-content:space-between; gap:8px;">
                                <div style="display:flex; align-items:center; gap:8px;">{v1}<span style="color:#00E676; font-weight:900; font-size:1.1rem;">+</span>{v2}</div>
                                <span class="edge-badge-mild">{html.escape(cc['tag'])}</span>
                            </div>
                            <div style="font-weight:800; color:#F8FAFC; font-size:0.95rem; margin-top:7px;">{l1} {html.escape(p1['player'])} + {l2} {html.escape(p2['player'])}</div>
                            <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">Combined Expected TDs: <b style="color:#00E676;">{cc['lam_sum']:.2f}</b> • 2+ Fair: <b>{format_odds(prob_to_american(cc['p_comb_2']))}</b></div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    b1, b2 = st.columns(2)
                    with b1:
                        leg = cc["comb_2_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Combined 2+ TDs {format_odds(cc['comb_2_odds'])} ({cc['p_comb_2']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
                    with b2:
                        leg = cc["both_1_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Both Score TD {format_odds(cc['both_1_odds'])} ({cc['p_both_1']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))

        # --- 1ST DRIVE ---
        elif cur_cat == "⚡ 1st Drive":
            fd_data = first_drive_by_game.get(cur_game, {"teams": [], "recs": [], "qbs": []})
            st.markdown("#### 🏟️ Team Opening Drive")
            for tc in fd_data["teams"]:
                tlogo = team_logo_html(tc["team"], team_meta, "team-logo-md")
                st.markdown(
                    f"""
                    <div class="sb-card" style="padding:10px 12px;">
                        <div class="sb-teams-inline">{tlogo} <span>{tc['team']} Opening Drive (vs {tc['opp']})</span></div>
                        <div style="font-size:0.80rem; color:#CBD5E1; margin-top:4px;">
                            2026 Score Rate: <b>{tc['off_sc']*100:.0f}%</b> vs {tc['opp']} Allowed <b>{tc['def_sc']*100:.0f}%</b>
                            • Colten Score: <b style="color:#00E676;">{tc['p_score']*100:.0f}%</b> • TD: <b style="color:#38BDF8;">{tc['p_td']*100:.0f}%</b>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                c1, c2, c3 = st.columns(3)
                with c1:
                    leg = tc["score_yes"]
                    sel = leg["id"] in st.session_state.slip
                    st.button(f"{'✓ ' if sel else ''}Score YES\n{format_odds(leg['book_odds'])} ({tc['p_score']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
                with c2:
                    leg = tc["score_no"]
                    sel = leg["id"] in st.session_state.slip
                    st.button(f"{'✓ ' if sel else ''}Score NO\n{format_odds(leg['book_odds'])} ({(1-tc['p_score'])*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
                with c3:
                    leg = tc["td_yes"]
                    sel = leg["id"] in st.session_state.slip
                    st.button(f"{'✓ ' if sel else ''}1st Drive TD\n{format_odds(leg['book_odds'])} ({tc['p_td']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))

            qbs_fd = [q for q in fd_data["qbs"] if q["player_id"] not in hidden_ids]
            if qbs_fd:
                st.markdown("#### 🎯 QB 1st Drive Passing Yards")
                for qc in qbs_fd:
                    vis = player_visual_html(qc["headshot"], qc["jersey"], qc["team"], team_meta, avatar_style)
                    tlogo = team_logo_html(qc["team"], team_meta, "team-logo-sm")
                    hc1, hc2 = st.columns([4.4, 1.0])
                    with hc1:
                        st.markdown(
                            f"""
                            <div class="sb-card" style="padding:10px 12px; display:flex; align-items:center; gap:11px; margin-bottom:4px;">
                                {vis}
                                <div style="flex:1;">
                                    <div style="font-weight:800; color:#F8FAFC; font-size:0.95rem;">{html.escape(qc['player'])}</div>
                                    <div style="font-size:0.78rem; color:#94A3B8;">{tlogo} {qc['team']} QB1 vs {qc['opp']}</div>
                                    <div style="font-size:0.80rem; color:#CBD5E1; margin-top:2px;">1st Drive Proj: <b style="color:#00E676;">{qc['proj_fd_y']:.1f} yds</b> • 2026 Avg: <b>{qc['avg_fd_y']:.1f}</b></div>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    with hc2:
                        st.button("✕ Hide", key=f"hide_fdqb_{qc['player_id']}", use_container_width=True, on_click=hide_player, args=(qc["player_id"], qc["player"]))
                    b1, b2 = st.columns(2)
                    with b1:
                        leg = qc["ov_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Over {qc['line_fd_y']} ({qc['p_ov']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
                    with b2:
                        leg = qc["un_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Under {qc['line_fd_y']} ({qc['p_un']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))

            recs_fd = [r for r in fd_data["recs"] if r["player_id"] not in hidden_ids]
            if recs_fd:
                st.markdown("#### 🙌 Player 1st Drive 1+ Reception")
                for rc in recs_fd:
                    vis = player_visual_html(rc["headshot"], rc["jersey"], rc["team"], team_meta, avatar_style)
                    tlogo = team_logo_html(rc["team"], team_meta, "team-logo-sm")
                    hc1, hc2 = st.columns([4.4, 1.0])
                    with hc1:
                        st.markdown(
                            f"""
                            <div class="sb-card" style="padding:10px 12px; display:flex; align-items:center; gap:11px; margin-bottom:4px;">
                                {vis}
                                <div style="flex:1;">
                                    <div style="font-weight:800; color:#F8FAFC; font-size:0.95rem;">{html.escape(rc['player'])}</div>
                                    <div style="font-size:0.78rem; color:#94A3B8;">{tlogo} {rc['team']} {rc['role_tag']} vs {rc['opp']}</div>
                                    <div style="font-size:0.80rem; color:#CBD5E1; margin-top:2px;">2026 1st-Drive Catch: <b>{rc['fd_hits']}/{rc['n_g']} gms</b> • Colten: <b style="color:#00E676;">{rc['p_yes']*100:.0f}%</b></div>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    with hc2:
                        st.button("✕ Hide", key=f"hide_fdrec_{rc['player_id']}", use_container_width=True, on_click=hide_player, args=(rc["player_id"], rc["player"]))
                    b1, b2 = st.columns(2)
                    with b1:
                        leg = rc["yes_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}1+ Catch {format_odds(rc['yes_odds'])} ({rc['p_yes']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
                    with b2:
                        leg = rc["no_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}0 Catches {format_odds(rc['no_odds'])} ({(1-rc['p_yes'])*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))

        # --- STANDARD STAT PROPS ---
        else:
            prop_rows = [p for p in props_by_game.get(cur_game, {}).get(cur_cat, []) if p["player_id"] not in hidden_ids]
            if not prop_rows:
                st.info("No active qualifying starters found for this category.")
            else:
                for pr in prop_rows[:12]:
                    vis = player_visual_html(pr["headshot"], pr["jersey"], pr["team"], team_meta, avatar_style)
                    tlogo = team_logo_html(pr["team"], team_meta, "team-logo-sm")
                    adj_c = "#00E676" if pr["mult_pct"] >= 0 else "#F87171"

                    hc1, hc2 = st.columns([4.4, 1.0])
                    with hc1:
                        st.markdown(
                            f"""
                            <div class="sb-card" style="padding:10px 12px; display:flex; align-items:center; gap:11px; margin-bottom:4px;">
                                {vis}
                                <div style="flex:1; min-width:0;">
                                    <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
                                        <div style="font-weight:800; color:#F8FAFC; font-size:0.96rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(pr['player'])}</div>
                                        <span style="color:{adj_c}; font-weight:700; font-size:0.75rem; white-space:nowrap;">Matchup/Wx {pr['mult_pct']:+.1f}%</span>
                                    </div>
                                    <div style="font-size:0.78rem; color:#94A3B8; margin-top:1px;">{tlogo} {pr['team']} {pr['role_tag']} vs {pr['opp']}</div>
                                    <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">Colten Proj: <b style="color:#00E676;">{pr['proj']:.1f}</b> • L4 Avg: <b>{pr['last4_avg']:.1f}</b> • Est: <b>{pr['est_line']}</b></div>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    with hc2:
                        st.button("✕ Hide", key=f"hide_{cur_cat}_{pr['player_id']}", use_container_width=True, on_click=hide_player, args=(pr["player_id"], pr["player"]))
                    pc1, pc2 = st.columns(2)
                    with pc1:
                        leg = pr["over_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Over {pr['est_line']} {format_odds(pr['over_odds'])} ({pr['p_over']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))
                    with pc2:
                        leg = pr["under_leg"]
                        sel = leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Under {pr['est_line']} {format_odds(pr['under_odds'])} ({pr['p_under']*100:.0f}%)", key=f"btn_{leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(leg,))

                st.divider()
                st.markdown("#### 🔍 Check a Specific FanDuel / DraftKings Prop Line")
                p_names = [p["player"] for p in prop_rows[:8]]
                if "chk_player" not in st.session_state or st.session_state.chk_player not in p_names:
                    st.session_state.chk_player = p_names[0]
                picked_p = st.pills("Pick Player", options=p_names, default=st.session_state.chk_player, selection_mode="single", label_visibility="collapsed")
                if picked_p is not None:
                    st.session_state.chk_player = picked_p

                pr_sel = next(p for p in prop_rows if p["player"] == st.session_state.chk_player)
                custom_line = st.number_input(f"Enter FanDuel/DraftKings line for {pr_sel['player']} ({cur_cat})", min_value=0.5, value=float(pr_sel["est_line"]), step=0.5)
                if pr_sel["dist_type"] == "poisson_15" and abs(custom_line - 1.5) < 0.1:
                    p_over_c = float(np.clip(poisson_ge_2(pr_sel["proj"]), 0.08, 0.92))
                elif pr_sel["dist_type"] == "poisson_05" and abs(custom_line - 0.5) < 0.1:
                    p_over_c = float(np.clip(poisson_ge_1(pr_sel["proj"]), 0.08, 0.92))
                else:
                    p_over_c = float(np.clip(norm_cdf((pr_sel["proj"] - custom_line) / pr_sel["std"]), 0.08, 0.92))
                p_under_c = 1.0 - p_over_c
                best_side = "OVER" if p_over_c >= p_under_c else "UNDER"
                best_prob = max(p_over_c, p_under_c)
                hit_cnt = sum(v > custom_line for v in pr_sel["history"])
                tot_g = len(pr_sel["history"])

                cc1, cc2, cc3 = st.columns(3)
                cc1.metric("Colten Projection", f"{pr_sel['proj']:.1f}")
                cc2.metric("Best Lean", f"{best_side} ({best_prob*100:.0f}%)")
                cc3.metric("2026 Over Rate", f"{hit_cnt}/{tot_g}", f"{(hit_cnt/tot_g)*100:.0f}%")

                custom_leg = {
                    "id": f"custom_prop_{pr_sel['player_id']}_{cur_cat}_{custom_line}_{best_side}",
                    "conflict_key": pr_sel["conflict_key"], "game": cur_game, "team": pr_sel["team"],
                    "player_ids": [pr_sel["player_id"]], "type_group": "prop", "market": cur_cat,
                    "label": f"{pr_sel['player']} {best_side.title()} {custom_line} {cur_cat}",
                    "model_prob": best_prob, "book_odds": -115, "detail": f"Colten proj {pr_sel['proj']:.1f} ({best_prob*100:.0f}%)",
                }
                st.button(f"➕ Add {custom_leg['label']} to Bet Slip", type="primary", use_container_width=True, on_click=add_leg_replace_conflict, args=(custom_leg,))

# =========================================================
# VIEW 3: PARLAY STUDIO (WEEK / SINGLE GAME / SINGLE TEAM)
# =========================================================
elif active_view == "⚡ Parlays":
    st.markdown("### ⚡ Colten Model Parlay Studio")
    render_hidden_players_bar("parlays")

    # Scope Picker: Full Week | Single Game | Single Team
    st.segmented_control(
        "Parlay Scope",
        options=["🌐 Full Week", "🏟️ Single Game", "🛡️ Single Team"],
        key="parlay_scope",
        selection_mode="single",
        label_visibility="collapsed",
    )
    scope = st.session_state.parlay_scope or "🌐 Full Week"

    def render_parlay_card(title: str, subtitle: str, accent: str, legs: list[dict], btn_key: str):
        if not legs:
            st.warning(f"Not enough active legs available to build {title}.")
            return
        comb_prob = float(np.prod([l["model_prob"] for l in legs]))
        comb_dec = float(np.prod([american_to_decimal(l["book_odds"]) for l in legs]))
        est_book_odds = decimal_to_american(comb_dec)
        model_fair_odds = prob_to_american(comb_prob)
        book_imp_prob = (1.0 / comb_dec) * 100
        payout_10 = 10.0 * comb_dec

        leg_html = ""
        for l in legs:
            tlogo = team_logo_html(l.get("team", ""), team_meta, "team-logo-sm")
            leg_html += (
                f"<div style='padding:6px 0; border-bottom:1px solid #1E293B; display:flex; justify-content:space-between; align-items:center; gap:8px;'>"
                f"<div style='display:flex; align-items:center; gap:8px;'>{tlogo}"
                f"<div><b style='color:#F8FAFC; font-size:0.88rem;'>{html.escape(l['label'])}</b><br/>"
                f"<span style='font-size:0.74rem; color:#94A3B8;'>{html.escape(l['game'])} • {html.escape(l['market'])} • {html.escape(l['detail'])}</span></div></div>"
                f"<div style='text-align:right; white-space:nowrap;'><span style='color:{accent}; font-weight:800;'>{format_odds(l['book_odds'])}</span><br/>"
                f"<span style='font-size:0.73rem; color:#CBD5E1;'>{l['model_prob']*100:.0f}%</span></div></div>"
            )

        st.markdown(
            f"""
            <div class="sb-card" style="border-left: 5px solid {accent};">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                    <div>
                        <div style="font-size:1.04rem; font-weight:800; color:#FFFFFF;">{title}</div>
                        <div style="font-size:0.77rem; color:#94A3B8;">{subtitle} • {len(legs)} Legs</div>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:1.22rem; font-weight:900; color:{accent};">{format_odds(est_book_odds)}</div>
                        <div style="font-size:0.74rem; color:#CBD5E1;">$10 wins <b>${payout_10:,.2f}</b></div>
                    </div>
                </div>
                <div style="display:flex; gap:12px; margin:10px 0 8px 0; background:#0F1722; padding:8px 10px; border-radius:10px; font-size:0.79rem; flex-wrap:wrap;">
                    <div>Colten Fair Odds: <b style="color:#00E676;">{format_odds(model_fair_odds)}</b></div>
                    <div>Colten Hit %: <b style="color:#00E676;">{comb_prob*100:.1f}%</b></div>
                    <div>Book Implied: <b style="color:#38BDF8;">{book_imp_prob:.1f}%</b></div>
                </div>
                {leg_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.button(
            f"🎫 Load into Bet Slip & Compare FD/DK",
            key=btn_key,
            type="primary",
            use_container_width=True,
            on_click=load_parlay_to_slip,
            args=(legs,),
        )

    # Determine active leg pool & rules based on scope
    if scope == "🌐 Full Week":
        st.markdown("**Market Mix**")
        sel_mix = st.pills("Parlay Mix", options=["All Markets", "Props, TDs & 1st Drive", "Games Only"], default=st.session_state.parlay_mix, selection_mode="single", label_visibility="collapsed")
        if sel_mix is not None:
            st.session_state.parlay_mix = sel_mix

        pool = [l for l in bundle["candidate_legs"] if not any(pid in hidden_ids for pid in l.get("player_ids", []))]
        if st.session_state.parlay_mix == "Games Only":
            pool = [l for l in pool if l["type_group"] == "game"]
        elif st.session_state.parlay_mix == "Props, TDs & 1st Drive":
            pool = [l for l in pool if l["type_group"] != "game"]

        allow_sg = False
        max_per_p = 1
        c_min, c_max, c_def = 2, 5, 2
        m_min, m_max, m_def = 3, 7, 4
        j_min, j_max, j_def = 6, 16, 8
        scope_tag = "week"

    elif scope == "🏟️ Single Game":
        sg_obj = render_game_logo_picker(games_list, team_meta, "parlay_sg_game", "parlay_sg")
        pool = [
            l for l in bundle["legs_by_game"].get(sg_obj["matchup"], [])
            if not any(pid in hidden_ids for pid in l.get("player_ids", []))
        ]
        allow_sg = True
        max_per_p = 1
        c_min, c_max, c_def = 2, 4, 2
        m_min, m_max, m_def = 3, 6, 4
        j_min, j_max, j_def = 5, 10, 6
        scope_tag = f"sg_{sg_obj['away']}_{sg_obj['home']}"

    else:  # 🛡️ Single Team (Players from that team ONLY)
        picked_tm = render_team_logo_picker(games_list, team_meta, "parlay_tm_team", "parlay_tm")
        pool = [
            l for l in bundle["player_legs_by_team"].get(picked_tm, [])
            if not any(pid in hidden_ids for pid in l.get("player_ids", []))
        ]
        allow_sg = True
        max_per_p = 1
        c_min, c_max, c_def = 2, 4, 2
        m_min, m_max, m_def = 3, 6, 4
        j_min, j_max, j_def = 5, 10, 6
        scope_tag = f"tm_{picked_tm}"

    if not pool:
        st.warning("No qualifying active legs found for this selection.")
    else:
        # --- TIER 1: CONSERVATIVE (+100 to +300) — 3 VARIATIONS + SLIDER ---
        st.markdown("#### 🛡️ Conservative Parlays (+100 to +300)")
        c_legs = st.slider("Conservative Legs", min_value=c_min, max_value=c_max, value=c_def, key=f"sl_c_{scope_tag}")

        c_opt1 = build_parlay_variant(pool, c_legs, 2.00, 4.00, "safe", allow_same_game=allow_sg, max_per_player=max_per_p)
        used_c1 = {l["id"] for l in c_opt1}
        c_opt2 = build_parlay_variant(pool, c_legs, 2.00, 4.00, "edge", allow_same_game=allow_sg, penalize_ids=used_c1, max_per_player=max_per_p)
        used_c12 = used_c1 | {l["id"] for l in c_opt2}
        c_opt3_style = "td_upside" if scope == "🛡️ Single Team" else "props"
        c_opt3 = build_parlay_variant(pool, c_legs, 2.00, 4.00, c_opt3_style, allow_same_game=allow_sg, penalize_ids=used_c12, max_per_player=max_per_p)

        ct1, ct2, ct3 = st.tabs(["1️⃣ Safe Floor", "2️⃣ Colten Edge", "3️⃣ Props & TDs"])
        with ct1:
            render_parlay_card("🛡️ Conservative #1 • Safe Floor", "Highest hit-probability anchors", "#00E676", c_opt1, f"ld_{scope_tag}_c1")
        with ct2:
            render_parlay_card("🛡️ Conservative #2 • Colten +EV Edge", "Best math edge vs. Vegas lines", "#00E676", c_opt2, f"ld_{scope_tag}_c2")
        with ct3:
            render_parlay_card("🛡️ Conservative #3 • Props & TDs", "Player-prop focused conservative build", "#00E676", c_opt3, f"ld_{scope_tag}_c3")

        st.divider()

        # --- TIER 2: MIDDLE GROUND (+301 to +1,000) — 3 VARIATIONS + SLIDER ---
        st.markdown("#### ⚖️ Middle Ground Parlays (+301 to +1,000)")
        m_legs = st.slider("Middle Ground Legs", min_value=m_min, max_value=m_max, value=m_def, key=f"sl_m_{scope_tag}")

        m_opt1 = build_parlay_variant(pool, m_legs, 4.01, 11.00, "edge", allow_same_game=allow_sg, max_per_player=max_per_p)
        used_m1 = {l["id"] for l in m_opt1}
        m_opt2_style = "props" if scope == "🛡️ Single Team" else "game_anchor"
        m_opt2 = build_parlay_variant(pool, m_legs, 4.01, 11.00, m_opt2_style, allow_same_game=allow_sg, penalize_ids=used_m1, max_per_player=max_per_p)
        used_m12 = used_m1 | {l["id"] for l in m_opt2}
        m_opt3 = build_parlay_variant(pool, m_legs, 4.01, 11.00, "td_upside", allow_same_game=allow_sg, penalize_ids=used_m12, max_per_player=max_per_p)

        mt1, mt2, mt3 = st.tabs(["1️⃣ Balanced Value", "2️⃣ Weather & Matchup", "3️⃣ TD & Yardage"])
        with mt1:
            render_parlay_card("⚖️ Middle #1 • Balanced Value", "Top positive-EV blend for +301 to +1,000", "#38BDF8", m_opt1, f"ld_{scope_tag}_m1")
        with mt2:
            render_parlay_card("⚖️ Middle #2 • Matchup & Weather", "Anchored by Colten Model game/weather angles", "#38BDF8", m_opt2, f"ld_{scope_tag}_m2")
        with mt3:
            render_parlay_card("⚖️ Middle #3 • TD & Yardage Upside", "Touchdown & player-prop payout mix", "#38BDF8", m_opt3, f"ld_{scope_tag}_m3")

        st.divider()

        # --- TIER 3: SUPER JUICED (+1,000+ up to Max Slate) — SINGLE CUSTOMIZABLE CARD + SLIDER ---
        st.markdown("#### 🚀 Super Juiced Longshot (+1,000+)")
        j_legs = st.slider("Super Juiced Legs", min_value=j_min, max_value=j_max, value=j_def, key=f"sl_j_{scope_tag}")
        j_opt = build_parlay_variant(
            pool,
            j_legs,
            11.01,
            99999.0,
            "juiced",
            allow_same_game=True,
            max_per_player=(2 if scope == "🛡️ Single Team" else 1),
        )
        render_parlay_card("🚀 Super Juiced Longshot", "Max-upside positive-edge lotto (slide legs up or down)", "#F59E0B", j_opt, f"ld_{scope_tag}_j")

# =========================================================
# VIEW 4: BET SLIP & FANDUEL / DRAFTKINGS COMPARATOR
# =========================================================
elif active_view == "🎫 Bet Slip":
    st.markdown("### 🎫 Your Parlay Bet Slip")
    slip_legs = list(st.session_state.slip.values())

    if not slip_legs:
        st.markdown(
            """
            <div class="sb-card" style="text-align:center; padding:26px 14px;">
                <div style="font-size:1.8rem;">🎫</div>
                <div style="font-weight:800; font-size:1.05rem; margin-top:6px;">Your Bet Slip is Empty</div>
                <div style="color:#94A3B8; font-size:0.85rem; margin-top:4px;">
                    Tap any Game, Prop, TD, or 1st Drive pick—or load one from the Parlay Studio—to compare against FanDuel and DraftKings.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        b1, b2 = st.columns(2)
        with b1:
            st.button("🏈 Browse Games", type="primary", use_container_width=True, on_click=set_nav, args=("🏈 Games",))
        with b2:
            st.button("⚡ Open Parlay Studio", type="secondary", use_container_width=True, on_click=set_nav, args=("⚡ Parlays",))
    else:
        for leg in slip_legs:
            tlogo = team_logo_html(leg.get("team", ""), team_meta, "team-logo-sm")
            lc1, lc2 = st.columns([4.5, 1])
            with lc1:
                st.markdown(
                    f"""
                    <div class="sb-card" style="padding:9px 12px; margin-bottom:4px; display:flex; align-items:center; gap:9px;">
                        {tlogo}
                        <div>
                            <div style="font-weight:800; color:#F8FAFC; font-size:0.92rem;">{html.escape(leg['label'])}</div>
                            <div style="font-size:0.76rem; color:#94A3B8;">{html.escape(leg['game'])} • {html.escape(leg['detail'])} • Colten: <b style="color:#00E676;">{leg['model_prob']*100:.0f}%</b></div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with lc2:
                st.button("✕", key=f"rm_{leg['id']}", use_container_width=True, on_click=remove_leg, args=(leg["id"],))

        st.button("🗑️ Clear All Legs", use_container_width=True, on_click=clear_slip)

        comb_prob = float(np.prod([l["model_prob"] for l in slip_legs]))
        model_fair_odds = prob_to_american(comb_prob)
        est_dec = float(np.prod([american_to_decimal(l["book_odds"]) for l in slip_legs]))
        est_odds = decimal_to_american(est_dec)

        st.divider()
        st.markdown("#### 📊 Colten Model Fair Price")
        m1, m2, m3 = st.columns(3)
        m1.metric("Legs", f"{len(slip_legs)}")
        m2.metric("Colten Hit %", f"{comb_prob*100:.1f}%")
        m3.metric("Colten Fair Odds", format_odds(model_fair_odds))
        st.caption(
            f"Plain English: The Colten Model expects this parlay to hit about **{comb_prob*100:.1f}%** of the time. "
            f"Any sportsbook paying **better than {format_odds(model_fair_odds)}** is giving you a positive mathematical edge (+EV)."
        )

        st.divider()
        st.markdown("#### 🆚 Compare Against FanDuel & DraftKings")
        stake_choice = st.pills("Bet Amount", options=["$5", "$10", "$25", "$50", "$100"], default="$10", selection_mode="single")
        stake = float(stake_choice.replace("$", "")) if stake_choice else 10.0

        oc1, oc2 = st.columns(2)
        with oc1:
            fd_odds = st.number_input("FanDuel Parlay Odds (e.g. 350 or -110)", value=int(est_odds), step=10)
        with oc2:
            dk_odds = st.number_input(
                "DraftKings Parlay Odds (e.g. 340 or -115)",
                value=int(est_odds - 15 if est_odds > 150 else est_odds - 5),
                step=10,
            )

        def eval_book(book_name: str, odds_val: int, color: str):
            if odds_val == 0:
                return None
            dec = american_to_decimal(odds_val)
            imp_p = american_to_implied_prob(odds_val) * 100
            ev_pct = (comb_prob * dec - 1.0) * 100
            payout = stake * dec
            profit = payout - stake

            if ev_pct >= 2.0:
                cls = "verdict-good"
                headline = f"✅ {book_name} BEATS THE COLTEN MODEL (+{ev_pct:.1f}% Edge)"
                plain = f"{book_name} is paying MORE than fair odds ({format_odds(model_fair_odds)}). Good value bet!"
            elif ev_pct >= -3.0:
                cls = "verdict-mid"
                headline = f"⚖️ {book_name} IS FAIR ({ev_pct:+.1f}% Edge)"
                plain = f"Right around fair value ({format_odds(model_fair_odds)}). Solid if you like the matchups."
            else:
                cls = "verdict-bad"
                headline = f"🚫 {book_name} UNDERPAYS ({ev_pct:.1f}% Edge)"
                plain = f"{book_name} is paying less than the true risk. Shop another book or trim the weakest leg."

            st.markdown(
                f"""
                <div class="{cls}">
                    <div style="font-weight:800; font-size:0.98rem; color:#FFFFFF;">{headline}</div>
                    <div style="font-size:0.82rem; color:#E2E8F0; margin-top:4px;">{plain}</div>
                    <div style="display:flex; justify-content:space-between; margin-top:8px; font-size:0.80rem; color:#CBD5E1; flex-wrap:wrap; gap:6px;">
                        <span>Odds: <b style="color:{color};">{format_odds(odds_val)}</b></span>
                        <span>Colten % vs Book %: <b>{comb_prob*100:.1f}%</b> vs <b>{imp_p:.1f}%</b></span>
                        <span>${stake:.0f} Pays: <b style="color:#00E676;">${payout:,.2f}</b> (+${profit:,.2f})</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            return ev_pct

        fd_ev = eval_book("FanDuel", int(fd_odds), "#38BDF8")
        dk_ev = eval_book("DraftKings", int(dk_odds), "#00E676")

        if fd_ev is not None and dk_ev is not None:
            if fd_ev > dk_ev:
                st.success(f"🏆 **Best Book:** Place this on **FanDuel ({format_odds(int(fd_odds))})** — beats DraftKings by **{fd_ev - dk_ev:.1f}%**.")
            elif dk_ev > fd_ev:
                st.success(f"🏆 **Best Book:** Place this on **DraftKings ({format_odds(int(dk_odds))})** — beats FanDuel by **{dk_ev - fd_ev:.1f}%**.")
            else:
                st.info("🤝 **Tie:** Both FanDuel and DraftKings offer identical value on this parlay.")
