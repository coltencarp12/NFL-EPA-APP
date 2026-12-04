import html
import math
import streamlit as st
import nflreadpy as nfl
import pandas as pd
import numpy as np

# ---------------------------------------------------------
# 1. PAGE CONFIG & SPORTSBOOK STYLING + ANIMATED JERSEYS
# ---------------------------------------------------------
st.set_page_config(
    page_title="Gridiron Edge • NFL Model",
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

/* Player Avatar (Official NFL Headshot + Jersey Number Pill) */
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

/* Animated SVG Jersey Graphic */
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

/* Sportsbook Light-Up Buttons */
div.stButton > button {
    border-radius: 11px !important;
    font-weight: 700 !important;
    font-size: 0.84rem !important;
    padding: 0.50rem 0.55rem !important;
    transition: transform 0.06s ease, box-shadow 0.12s ease, border-color 0.12s ease !important;
    line-height: 1.25 !important;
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
# 2. MATH, ODDS & GRAPHICS HELPERS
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
    info = team_meta.get(team, {})
    url = info.get("logo", "")
    if url:
        return f'<img src="{html.escape(url)}" class="{cls}" alt="{html.escape(team)}" />'
    return ""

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

# All Standard Over/Under Prop Specs
# label -> (pos_group, stat_col, play_kind, min_avg, dist_type)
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
# 3. CACHED DATA LOADERS & WEEKLY ENGINE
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
        entry = {
            "logo": str(row[logo_c]) if logo_c and pd.notna(row[logo_c]) else "",
            "color": str(row[c1_c]) if c1_c and pd.notna(row[c1_c]) else "#1E293B",
            "color2": str(row[c2_c]) if c2_c and pd.notna(row[c2_c]) else "#00E676",
            "nick": str(row[name_c]) if name_c and pd.notna(row[name_c]) else ab,
        }
        meta[ab] = entry
    # Alias safety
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

    # 1. Roster Active Check + Jersey Numbers + Headshots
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

            # Pull jersey numbers & headshots before status filter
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

    # Supplement headshots from load_player_stats if missing
    if not players.empty and "player_id" in players.columns and "headshot_url" in players.columns:
        hs_rows = players[["player_id", "headshot_url"]].dropna().drop_duplicates(subset=["player_id"], keep="last")
        for _, row in hs_rows.iterrows():
            pid = str(row["player_id"])
            url = str(row["headshot_url"]).strip()
            if pid not in headshot_map and url.startswith("http"):
                headshot_map[pid] = url

    # 2. Injury Report Check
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

    # 3. Depth Chart Check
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

    # 4. Fallback QB1 from recent starts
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

def build_team_epa(pbp: pd.DataFrame):
    df = pbp[
        (pbp["season_type"] == "REG")
        & (pbp["play_type"].isin(["pass", "run"]))
        & (pbp["posteam"].notna())
        & (pbp["defteam"].notna())
        & (pbp["posteam"] != "")
        & (pbp["defteam"] != "")
    ].dropna(subset=["epa"])

    max_wk = int(df["week"].max())
    recent = df[df["week"] >= max(1, max_wk - 3)]

    def agg(data: pd.DataFrame, col: str, prefix: str) -> pd.DataFrame:
        all_p = data.groupby(col)["epa"].mean().rename(f"{prefix}_epa")
        pas = data[data["play_type"] == "pass"].groupby(col)["epa"].mean().rename(f"{prefix}_pass")
        rus = data[data["play_type"] == "run"].groupby(col)["epa"].mean().rename(f"{prefix}_rush")
        return pd.concat([all_p, pas, rus], axis=1)

    off_all = agg(df, "posteam", "off")
    off_rec = agg(recent, "posteam", "off_rec")
    def_all = agg(df, "defteam", "def")
    def_rec = agg(recent, "defteam", "def_rec")
    plays_pg = df.groupby(["posteam", "game_id"]).size().groupby("posteam").mean().rename("plays_pg")

    stats = pd.concat([off_all, off_rec, def_all, def_rec, plays_pg], axis=1)
    stats["plays_pg"] = stats["plays_pg"].fillna(62.0)

    for side in ["off", "def"]:
        for m in ["epa", "pass", "rush"]:
            base_col = stats[f"{side}_{m}"].fillna(0.0)
            rec_col = stats[f"{side}_rec_{m}"].fillna(base_col)
            stats[f"{side}_{m}_blend"] = 0.60 * base_col + 0.40 * rec_col

    stats["off_rank"] = stats["off_epa_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_rank"] = stats["def_epa_blend"].rank(ascending=True).fillna(16).astype(int)
    stats["off_pass_rank"] = stats["off_pass_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_pass_rank"] = stats["def_pass_blend"].rank(ascending=True).fillna(16).astype(int)
    stats["off_rush_rank"] = stats["off_rush_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_rush_rank"] = stats["def_rush_blend"].rank(ascending=True).fillna(16).astype(int)

    lg_epa = float(df["epa"].mean())
    lg_pass = float(df[df["play_type"] == "pass"]["epa"].mean())
    lg_rush = float(df[df["play_type"] == "run"]["epa"].mean())
    return stats, lg_epa, lg_pass, lg_rush

def build_first_drive_metrics(pbp: pd.DataFrame):
    """Extracts every team's opening offensive drive stats + player 1st-drive receptions & QB pass yds."""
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

    # Each team's first offensive drive per game
    first_drv_keys = scrim.groupby(["game_id", "posteam"], as_index=False)["fixed_drive"].min()
    fd = reg.merge(first_drv_keys, on=["game_id", "posteam", "fixed_drive"], how="inner")

    # Team 1st drive outcomes
    drv_res = fd.groupby(["game_id", "posteam", "defteam"], as_index=False)["fixed_drive_result"].first()
    res_up = drv_res["fixed_drive_result"].fillna("").astype(str).str.upper()
    drv_res["scored"] = res_up.isin(["TOUCHDOWN", "FIELD GOAL"]).astype(float)
    drv_res["td"] = (res_up == "TOUCHDOWN").astype(float)

    off_fd = drv_res.groupby("posteam")[["scored", "td"]].mean().rename(
        columns={"scored": "off_fd_score", "td": "off_fd_td"}
    )
    def_fd = drv_res.groupby("defteam")[["scored", "td"]].mean().rename(
        columns={"scored": "def_fd_score", "td": "def_fd_td"}
    )
    team_fd = pd.concat([off_fd, def_fd], axis=1).fillna(0.35)

    # Player 1st-drive reception game counts (how many games with 1+ catch on 1st drive)
    rec_fd_games: dict[str, int] = {}
    if "complete_pass" in fd.columns and "receiver_player_id" in fd.columns:
        recs = fd[(fd["complete_pass"] == 1) & (fd["receiver_player_id"].notna())]
        rec_fd_games = recs.groupby("receiver_player_id")["game_id"].nunique().to_dict()

    # QB 1st-drive passing yards per game
    qb_fd_yds: dict[str, list[float]] = {}
    if "passer_player_id" in fd.columns and "passing_yards" in fd.columns:
        p_plays = fd[fd["passer_player_id"].notna()].copy()
        p_plays["passing_yards"] = p_plays["passing_yards"].fillna(0.0)
        qb_g = p_plays.groupby(["passer_player_id", "game_id"])["passing_yards"].sum().reset_index()
        for pid, grp in qb_g.groupby("passer_player_id"):
            qb_fd_yds[str(pid)] = grp["passing_yards"].tolist()

    return team_fd, {str(k): int(v) for k, v in rec_fd_games.items()}, qb_fd_yds

def build_parlay(legs_pool: list[dict], min_dec: float, max_dec: float, mode: str, target_legs: int = 8) -> list[dict]:
    selected = []
    used_games = set()
    used_slots = set()
    used_conflicts = set()
    cur_dec = 1.0

    if mode == "conservative":
        ranked = sorted(
            [l for l in legs_pool if l["model_prob"] >= 0.56 and l["book_odds"] <= 135],
            key=lambda x: (x["model_prob"] * 0.72 + max(x["ev"], -0.05) * 0.28),
            reverse=True,
        )
        for leg in ranked:
            if leg["game"] in used_games or leg["conflict_key"] in used_conflicts:
                continue
            nxt = cur_dec * american_to_decimal(leg["book_odds"])
            if nxt <= max_dec:
                selected.append(leg)
                used_games.add(leg["game"])
                used_conflicts.add(leg["conflict_key"])
                cur_dec = nxt
            if cur_dec >= min_dec:
                break
        if cur_dec < min_dec:
            for leg in sorted(legs_pool, key=lambda x: x["model_prob"], reverse=True):
                if leg["game"] in used_games or leg["conflict_key"] in used_conflicts:
                    continue
                nxt = cur_dec * american_to_decimal(leg["book_odds"])
                if min_dec <= nxt <= max_dec:
                    selected.append(leg)
                    used_games.add(leg["game"])
                    used_conflicts.add(leg["conflict_key"])
                    cur_dec = nxt
                    break
        return selected

    if mode == "balanced":
        ranked = sorted(
            [l for l in legs_pool if l["model_prob"] >= 0.44 and -240 <= l["book_odds"] <= 220],
            key=lambda x: x["ev"],
            reverse=True,
        )
        for leg in ranked:
            if leg["game"] in used_games or leg["conflict_key"] in used_conflicts:
                continue
            nxt = cur_dec * american_to_decimal(leg["book_odds"])
            if nxt <= max_dec:
                selected.append(leg)
                used_games.add(leg["game"])
                used_conflicts.add(leg["conflict_key"])
                cur_dec = nxt
            if cur_dec >= min_dec:
                break
        return selected

    # Juiced (+1,000+ up to Max Slate) — allows rich mix of Games + Props + TDs + 1st Drives
    ranked = sorted(
        [l for l in legs_pool if l["model_prob"] >= 0.30 and l["book_odds"] >= -185],
        key=lambda x: (x["ev"], x["model_prob"]),
        reverse=True,
    )
    for leg in ranked:
        slot = (leg["game"], leg["type_group"])
        if slot in used_slots or leg["conflict_key"] in used_conflicts:
            continue
        selected.append(leg)
        used_slots.add(slot)
        used_conflicts.add(leg["conflict_key"])
        cur_dec *= american_to_decimal(leg["book_odds"])
        if len(selected) >= target_legs and cur_dec >= min_dec:
            break
    return selected

@st.cache_data(ttl=3600, show_spinner=False)
def compute_week_bundle(season: int, selected_week: int) -> dict:
    pbp, sched, players, teams, rosters, depth, injuries = load_raw_nfl_data(season)
    if "season" in sched.columns:
        sched = sched[sched["season"] == season]
    reg_sched = sched[sched["game_type"] == "REG"].copy()
    completed = reg_sched.dropna(subset=["home_score", "away_score"])
    lg_ppg = float((completed["home_score"].mean() + completed["away_score"].mean()) / 2) if not completed.empty else 22.5

    team_meta = build_team_meta(teams)
    team_epa, lg_epa, lg_pass, lg_rush = build_team_epa(pbp)
    team_fd, rec_fd_games, qb_fd_yds = build_first_drive_metrics(pbp)
    active_team_map, ruled_out_ids, qb1_by_team, depth_rank_map, jersey_map, headshot_map, filter_status = (
        build_active_player_filters(rosters, depth, injuries, players)
    )

    week_games = reg_sched[reg_sched["week"] == selected_week].copy()
    games_list = []
    candidate_legs = []

    for _, g in week_games.iterrows():
        home, away = g["home_team"], g["away_team"]
        if home not in team_epa.index or away not in team_epa.index:
            continue

        h = team_epa.loc[home]
        a = team_epa.loc[away]
        hfa = 0.0 if g.get("location") == "Neutral" else 1.5
        avg_plays = float((h["plays_pg"] + a["plays_pg"]) / 2)

        h_match_epa = 0.5 * (h["off_epa_blend"] + a["def_epa_blend"])
        a_match_epa = 0.5 * (a["off_epa_blend"] + h["def_epa_blend"])

        home_pts = lg_ppg + (h_match_epa - lg_epa) * avg_plays + (hfa / 2)
        away_pts = lg_ppg + (a_match_epa - lg_epa) * avg_plays - (hfa / 2)

        proj_margin = home_pts - away_pts
        proj_total = home_pts + away_pts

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
            v_sp = proj_margin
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
            total_edge = 0.0
            over_p = 0.50
            under_p = 0.50

        fav_team = home if proj_margin >= 0 else away
        fav_row = h if proj_margin >= 0 else a
        dog_team = away if proj_margin >= 0 else home
        dog_row = a if proj_margin >= 0 else h

        if fav_row["off_pass_rank"] <= 10 and dog_row["def_pass_rank"] >= 20:
            reason = f"{fav_team}'s #{fav_row['off_pass_rank']} passing attack has a major mismatch against {dog_team}'s #{dog_row['def_pass_rank']} pass defense."
        elif fav_row["off_rush_rank"] <= 10 and dog_row["def_rush_rank"] >= 20:
            reason = f"{fav_team}'s #{fav_row['off_rush_rank']} run game should control the clock against {dog_team}'s #{dog_row['def_rush_rank']} run defense."
        elif fav_row["def_rank"] <= 10 and dog_row["off_rank"] >= 20:
            reason = f"{fav_team}'s #{fav_row['def_rank']} defense holds a clear advantage over {dog_team}'s #{dog_row['off_rank']} offense."
        else:
            reason = f"{fav_team} (#{fav_row['off_rank']} Off / #{fav_row['def_rank']} Def) edges out {dog_team} (#{dog_row['off_rank']} Off / #{dog_row['def_rank']} Def) in recent EPA efficiency."

        matchup_key = f"{away} @ {home}"

        away_sp_leg = {
            "id": f"sp_{away}_{home}",
            "conflict_key": f"game_spread_{away}_{home}",
            "game": matchup_key,
            "team": away,
            "player_ids": [],
            "type_group": "game",
            "market": "Spread",
            "label": away_sp_label,
            "model_prob": away_cover_p,
            "book_odds": -110,
            "detail": f"Model cover chance: {away_cover_p*100:.0f}%",
        }
        home_sp_leg = {
            "id": f"sp_{home}_{away}",
            "conflict_key": f"game_spread_{away}_{home}",
            "game": matchup_key,
            "team": home,
            "player_ids": [],
            "type_group": "game",
            "market": "Spread",
            "label": home_sp_label,
            "model_prob": home_cover_p,
            "book_odds": -110,
            "detail": f"Model cover chance: {home_cover_p*100:.0f}%",
        }
        away_ml_leg = {
            "id": f"ml_{away}_{home}",
            "conflict_key": f"game_ml_{away}_{home}",
            "game": matchup_key,
            "team": away,
            "player_ids": [],
            "type_group": "game",
            "market": "Moneyline",
            "label": f"{away} ML",
            "model_prob": model_away_win_p,
            "book_odds": away_ml,
            "detail": f"Model {model_away_win_p*100:.0f}% vs Vegas {vegas_away_win_p*100:.0f}%",
        }
        home_ml_leg = {
            "id": f"ml_{home}_{away}",
            "conflict_key": f"game_ml_{away}_{home}",
            "game": matchup_key,
            "team": home,
            "player_ids": [],
            "type_group": "game",
            "market": "Moneyline",
            "label": f"{home} ML",
            "model_prob": model_home_win_p,
            "book_odds": home_ml,
            "detail": f"Model {model_home_win_p*100:.0f}% vs Vegas {vegas_home_win_p*100:.0f}%",
        }
        over_leg = {
            "id": f"tot_over_{away}_{home}",
            "conflict_key": f"game_total_{away}_{home}",
            "game": matchup_key,
            "team": home,
            "player_ids": [],
            "type_group": "game",
            "market": "Total",
            "label": f"{away}/{home} Over {v_tot:.1f}",
            "model_prob": over_p,
            "book_odds": -110,
            "detail": f"Model projects {proj_total:.1f} pts ({over_p*100:.0f}% Over)",
        }
        under_leg = {
            "id": f"tot_under_{away}_{home}",
            "conflict_key": f"game_total_{away}_{home}",
            "game": matchup_key,
            "team": away,
            "player_ids": [],
            "type_group": "game",
            "market": "Total",
            "label": f"{away}/{home} Under {v_tot:.1f}",
            "model_prob": under_p,
            "book_odds": -110,
            "detail": f"Model projects {proj_total:.1f} pts ({under_p*100:.0f}% Under)",
        }

        games_list.append({
            "matchup": matchup_key,
            "away": away,
            "home": home,
            "away_pts": away_pts,
            "home_pts": home_pts,
            "proj_total": proj_total,
            "vegas_total": v_tot,
            "model_home_win_p": model_home_win_p,
            "model_away_win_p": model_away_win_p,
            "vegas_home_win_p": vegas_home_win_p,
            "vegas_away_win_p": vegas_away_win_p,
            "home_ml": home_ml,
            "away_ml": away_ml,
            "home_sp_label": home_sp_label,
            "away_sp_label": away_sp_label,
            "home_cover_p": home_cover_p,
            "away_cover_p": away_cover_p,
            "abs_spread_edge": abs(spread_edge),
            "over_p": over_p,
            "under_p": under_p,
            "reason": reason,
            "legs": {
                "away_sp": away_sp_leg,
                "home_sp": home_sp_leg,
                "away_ml": away_ml_leg,
                "home_ml": home_ml_leg,
                "over": over_leg,
                "under": under_leg,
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

    games_list.sort(key=lambda x: x["abs_spread_edge"], reverse=True)

    # Prepare derived stat columns on player_stats safely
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

    def get_opp_mult(opp_team: str, play_kind: str) -> float:
        if opp_team not in team_epa.index:
            return 1.0
        if play_kind == "pass":
            diff = team_epa.loc[opp_team, "def_pass_blend"] - lg_pass
        elif play_kind == "rush":
            diff = team_epa.loc[opp_team, "def_rush_blend"] - lg_rush
        else:
            diff = team_epa.loc[opp_team, "def_epa_blend"] - lg_epa
        return float(np.clip(1.0 + diff * 0.75, 0.85, 1.15))

    # Containers per game
    props_by_game: dict[str, dict[str, list[dict]]] = {}
    td_scorers_by_game: dict[str, list[dict]] = {}
    td_combos_by_game: dict[str, list[dict]] = {}
    first_drive_by_game: dict[str, dict] = {}

    for g in games_list:
        away, home = g["away"], g["home"]
        m_key = g["matchup"]
        props_by_game[m_key] = {k: [] for k in STANDARD_PROP_SPECS}
        td_scorers_by_game[m_key] = []
        td_combos_by_game[m_key] = []

        # --- TEAM 1ST DRIVE METRICS ---
        team_fd_cards = []
        for off_tm, def_tm in [(away, home), (home, away)]:
            if not team_fd.empty and off_tm in team_fd.index and def_tm in team_fd.index:
                off_sc = float(team_fd.loc[off_tm, "off_fd_score"])
                def_sc = float(team_fd.loc[def_tm, "def_fd_score"])
                off_td = float(team_fd.loc[off_tm, "off_fd_td"])
                def_td = float(team_fd.loc[def_tm, "def_fd_td"])
            else:
                off_sc, def_sc, off_td, def_td = 0.36, 0.36, 0.22, 0.22

            p_score = float(np.clip(0.55 * off_sc + 0.45 * def_sc, 0.14, 0.72))
            p_td = float(np.clip(0.55 * off_td + 0.45 * def_td, 0.08, 0.55))
            # Market anchor = league average blended with team baseline
            mkt_sc = float(np.clip(0.5 * off_sc + 0.5 * 0.37, 0.18, 0.65))
            mkt_td = float(np.clip(0.5 * off_td + 0.5 * 0.22, 0.10, 0.48))

            score_yes = {
                "id": f"fd_score_{off_tm}_{def_tm}_yes",
                "conflict_key": f"fd_score_{off_tm}_{def_tm}",
                "game": m_key,
                "team": off_tm,
                "player_ids": [],
                "type_group": "first_drive",
                "market": "1st Drive Score",
                "label": f"{off_tm} 1st Drive Score (Yes)",
                "model_prob": p_score,
                "book_odds": vigged_odds_from_prob(mkt_sc, vig=0.06),
                "detail": f"Off {off_sc*100:.0f}% vs {def_tm} Def {def_sc*100:.0f}% ({p_score*100:.0f}%)",
            }
            score_no = {
                "id": f"fd_score_{off_tm}_{def_tm}_no",
                "conflict_key": f"fd_score_{off_tm}_{def_tm}",
                "game": m_key,
                "team": off_tm,
                "player_ids": [],
                "type_group": "first_drive",
                "market": "1st Drive Score",
                "label": f"{off_tm} 1st Drive Score (No)",
                "model_prob": 1.0 - p_score,
                "book_odds": vigged_odds_from_prob(1.0 - mkt_sc, vig=0.06),
                "detail": f"Model Punt/Stop chance: {(1.0-p_score)*100:.0f}%",
            }
            td_yes = {
                "id": f"fd_td_{off_tm}_{def_tm}_yes",
                "conflict_key": f"fd_td_{off_tm}_{def_tm}",
                "game": m_key,
                "team": off_tm,
                "player_ids": [],
                "type_group": "first_drive",
                "market": "1st Drive TD",
                "label": f"{off_tm} 1st Drive TD (Yes)",
                "model_prob": p_td,
                "book_odds": vigged_odds_from_prob(mkt_td, vig=0.07),
                "detail": f"Off TD {off_td*100:.0f}% vs {def_tm} Allowed {def_td*100:.0f}% ({p_td*100:.0f}%)",
            }
            team_fd_cards.append({
                "team": off_tm,
                "opp": def_tm,
                "p_score": p_score,
                "p_td": p_td,
                "off_sc": off_sc,
                "def_sc": def_sc,
                "score_yes": score_yes,
                "score_no": score_no,
                "td_yes": td_yes,
            })

            for l_cand in [score_yes, score_no, td_yes]:
                ev = l_cand["model_prob"] * american_to_decimal(l_cand["book_odds"]) - 1.0
                if ev >= 0.01 and l_cand["model_prob"] >= 0.34:
                    c = dict(l_cand)
                    c["ev"] = ev
                    candidate_legs.append(c)

        fd_rec_cards = []
        fd_qb_cards = []

        if p_reg.empty or not team_col or not name_col:
            first_drive_by_game[m_key] = {"teams": team_fd_cards, "recs": [], "qbs": []}
            continue

        # Active players on away or home
        if active_team_map:
            active_ids_in_game = {pid for pid, tm in active_team_map.items() if tm in (away, home)}
            g_players = p_reg[p_reg["player_id"].astype(str).isin(active_ids_in_game)].copy()
            g_players["_cur_team"] = g_players["player_id"].astype(str).map(active_team_map)
        else:
            g_players = p_reg[p_reg[team_col].isin([away, home])].copy()
            g_players["_cur_team"] = g_players[team_col]

        # Build verified active player records once per game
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
                played_recently = (tm_latest - last_played) <= 2
                max_allowed_rk = 2 if ppos in ("RB", "TE") else 3
                if not played_recently and rk > max_allowed_rk:
                    continue
                role_tag = f"{ppos}{rk}" if rk <= 3 else ppos

            opp = away if pteam == home else home
            active_roster_groups.append({
                "pid": pid,
                "player": pname,
                "team": pteam,
                "opp": opp,
                "pos": ppos,
                "role_tag": role_tag,
                "jersey": jersey_map.get(pid, ""),
                "headshot": headshot_map.get(pid, ""),
                "grp": grp,
            })

        # --- A. STANDARD OVER/UNDER PROPS ---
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
                            "passing_yards": 210.0,
                            "passing_tds": 1.25,
                            "pass_rush_yards": 225.0,
                            "completions": 19.5,
                            "attempts": 30.0,
                            "passing_interceptions": 0.70,
                        }
                        w = len(vals) / 3.0
                        season_avg = w * raw_s + (1.0 - w) * priors.get(stat_col, raw_s)
                        last4_avg = season_avg
                    else:
                        season_avg = raw_s
                        last4_avg = raw_l4
                else:
                    vals = grp[stat_col]
                    if len(vals) < 2:
                        continue
                    season_avg = float(vals.mean())
                    last4_avg = float(vals.tail(4).mean())

                if season_avg < min_avg:
                    continue

                mult = get_opp_mult(pinfo["opp"], kind)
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
                    z = (proj - est_line) / std_val
                    p_over = float(np.clip(norm_cdf(z), 0.15, 0.85))
                    p_under = 1.0 - p_over
                    over_odds = -115
                    under_odds = -115

                conflict_key = f"prop_{pinfo['pid']}_{plabel}"
                over_leg = {
                    "id": f"prop_{pinfo['pid']}_{plabel}_Over",
                    "conflict_key": conflict_key,
                    "game": m_key,
                    "team": pinfo["team"],
                    "player_ids": [pinfo["pid"]],
                    "type_group": "prop",
                    "market": plabel,
                    "label": f"{pinfo['player']} Over {est_line} {plabel}",
                    "model_prob": p_over,
                    "book_odds": over_odds,
                    "detail": f"Model projects {proj:.1f} ({p_over*100:.0f}% Over)",
                }
                under_leg = {
                    "id": f"prop_{pinfo['pid']}_{plabel}_Under",
                    "conflict_key": conflict_key,
                    "game": m_key,
                    "team": pinfo["team"],
                    "player_ids": [pinfo["pid"]],
                    "type_group": "prop",
                    "market": plabel,
                    "label": f"{pinfo['player']} Under {est_line} {plabel}",
                    "model_prob": p_under,
                    "book_odds": under_odds,
                    "detail": f"Model projects {proj:.1f} ({p_under*100:.0f}% Under)",
                }

                rows.append({
                    "player_id": pinfo["pid"],
                    "player": pinfo["player"],
                    "team": pinfo["team"],
                    "opp": pinfo["opp"],
                    "pos": pinfo["pos"],
                    "role_tag": pinfo["role_tag"],
                    "jersey": pinfo["jersey"],
                    "headshot": pinfo["headshot"],
                    "prop_label": plabel,
                    "dist_type": dist_type,
                    "conflict_key": conflict_key,
                    "proj": proj,
                    "est_line": est_line,
                    "season_avg": season_avg,
                    "last4_avg": last4_avg,
                    "std": std_val,
                    "mult_pct": (mult - 1.0) * 100.0,
                    "p_over": p_over,
                    "p_under": p_under,
                    "over_odds": over_odds,
                    "under_odds": under_odds,
                    "history": vals.tolist(),
                    "over_leg": over_leg,
                    "under_leg": under_leg,
                })

            rows.sort(key=lambda x: x["proj"], reverse=True)
            props_by_game[m_key][plabel] = rows

            # Feed top standard props into Auto-Parlays
            if plabel in ("Pass Yds", "Pass TDs", "Pass + Rush", "Completions", "Rush Yds", "Carries", "Rec Yds", "Receptions", "Rush + Rec"):
                for pr in rows[:2]:
                    best_leg = pr["over_leg"] if pr["p_over"] >= pr["p_under"] else pr["under_leg"]
                    ev = best_leg["model_prob"] * american_to_decimal(best_leg["book_odds"]) - 1.0
                    if best_leg["model_prob"] >= 0.54 and ev >= -0.02:
                        cand = dict(best_leg)
                        cand["ev"] = ev
                        candidate_legs.append(cand)

        # --- B. ANYTIME TD & 2+ TDs ---
        td_cards = []
        for pinfo in active_roster_groups:
            grp = pinfo["grp"]
            if len(grp) < 2:
                continue
            td_vals = grp["anytime_tds"]
            # Also consider red-zone/volume baseline for RBs/WRs/TEs so high-usage stars always show
            season_td_pg = float(td_vals.mean())
            last4_td_pg = float(td_vals.tail(4).mean())
            if season_td_pg < 0.14 and last4_td_pg < 0.25:
                continue

            kind = "rush" if pinfo["pos"] in ("RB", "QB") else "pass"
            mult = get_opp_mult(pinfo["opp"], kind)
            lam = max((0.60 * season_td_pg + 0.40 * last4_td_pg) * mult, 0.08)
            p_atd = float(np.clip(poisson_ge_1(lam), 0.10, 0.80))
            p_2td = float(np.clip(poisson_ge_2(lam), 0.02, 0.48))

            mkt_atd = float(np.clip(poisson_ge_1(max(season_td_pg, 0.10)), 0.10, 0.76))
            mkt_2td = float(np.clip(poisson_ge_2(max(season_td_pg, 0.10)), 0.02, 0.42))
            atd_odds = vigged_odds_from_prob(mkt_atd, vig=0.07)
            two_td_odds = vigged_odds_from_prob(mkt_2td, vig=0.09)

            atd_leg = {
                "id": f"atd_{pinfo['pid']}",
                "conflict_key": f"td_{pinfo['pid']}",
                "game": m_key,
                "team": pinfo["team"],
                "player_ids": [pinfo["pid"]],
                "type_group": "td",
                "market": "Anytime TD",
                "label": f"{pinfo['player']} Anytime TD",
                "model_prob": p_atd,
                "book_odds": atd_odds,
                "detail": f"Model {p_atd*100:.0f}% • {season_td_pg:.2f} TD/g (Last 4: {last4_td_pg:.2f})",
            }
            two_td_leg = {
                "id": f"td2_{pinfo['pid']}",
                "conflict_key": f"td_{pinfo['pid']}",
                "game": m_key,
                "team": pinfo["team"],
                "player_ids": [pinfo["pid"]],
                "type_group": "td",
                "market": "2+ TDs",
                "label": f"{pinfo['player']} 2+ TDs",
                "model_prob": p_2td,
                "book_odds": two_td_odds,
                "detail": f"Model {p_2td*100:.0f}% • Fair {format_odds(prob_to_american(p_2td))}",
            }

            td_cards.append({
                "player_id": pinfo["pid"],
                "player": pinfo["player"],
                "team": pinfo["team"],
                "opp": pinfo["opp"],
                "pos": pinfo["pos"],
                "role_tag": pinfo["role_tag"],
                "jersey": pinfo["jersey"],
                "headshot": pinfo["headshot"],
                "lam": lam,
                "season_td_pg": season_td_pg,
                "last4_td_pg": last4_td_pg,
                "total_tds": int(td_vals.sum()),
                "games_played": len(td_vals),
                "mult_pct": (mult - 1.0) * 100.0,
                "p_atd": p_atd,
                "p_2td": p_2td,
                "atd_odds": atd_odds,
                "two_td_odds": two_td_odds,
                "atd_leg": atd_leg,
                "two_td_leg": two_td_leg,
            })

        td_cards.sort(key=lambda x: x["p_atd"], reverse=True)
        td_scorers_by_game[m_key] = td_cards

        for tc in td_cards[:4]:
            ev = tc["p_atd"] * american_to_decimal(tc["atd_odds"]) - 1.0
            if tc["p_atd"] >= 0.34 and ev >= 0.0:
                c = dict(tc["atd_leg"])
                c["ev"] = ev
                candidate_legs.append(c)

        # --- C. COMBINED PLAYER TDs (TEAMMATE DUOS + CROSS-TEAM STARS) ---
        combo_cards = []
        away_tds = [t for t in td_cards if t["team"] == away][:2]
        home_tds = [t for t in td_cards if t["team"] == home][:2]

        combo_pairs = []
        if len(away_tds) >= 2:
            combo_pairs.append(("Teammate Duo", away_tds[0], away_tds[1]))
        if len(home_tds) >= 2:
            combo_pairs.append(("Teammate Duo", home_tds[0], home_tds[1]))
        if away_tds and home_tds:
            combo_pairs.append(("Star Head-to-Head", away_tds[0], home_tds[0]))
            if len(away_tds) >= 2 and len(home_tds) >= 2:
                combo_pairs.append(("Secondary Duo", away_tds[1], home_tds[1]))

        for tag, p1, p2 in combo_pairs:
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
                "id": f"comb2td_{p1['player_id']}_{p2['player_id']}",
                "conflict_key": ckey,
                "game": m_key,
                "team": p1["team"],
                "player_ids": [p1["player_id"], p2["player_id"]],
                "type_group": "td_combo",
                "market": "Combined TDs",
                "label": f"{p1['player']} + {p2['player']} Combined 2+ TDs",
                "model_prob": p_comb_2,
                "book_odds": comb_2_odds,
                "detail": f"Expected {lam_sum:.2f} combined TDs ({p_comb_2*100:.0f}%)",
            }
            both_1_leg = {
                "id": f"both1td_{p1['player_id']}_{p2['player_id']}",
                "conflict_key": ckey,
                "game": m_key,
                "team": p1["team"],
                "player_ids": [p1["player_id"], p2["player_id"]],
                "type_group": "td_combo",
                "market": "Both Score TD",
                "label": f"{p1['player']} & {p2['player']} Both Score TD",
                "model_prob": p_both_1,
                "book_odds": both_1_odds,
                "detail": f"Model {p_both_1*100:.0f}% • Fair {format_odds(prob_to_american(p_both_1))}",
            }

            combo_cards.append({
                "tag": tag,
                "p1": p1,
                "p2": p2,
                "lam_sum": lam_sum,
                "p_comb_2": p_comb_2,
                "p_both_1": p_both_1,
                "comb_2_odds": comb_2_odds,
                "both_1_odds": both_1_odds,
                "comb_2_leg": comb_2_leg,
                "both_1_leg": both_1_leg,
            })

            ev_c = p_comb_2 * american_to_decimal(comb_2_odds) - 1.0
            if p_comb_2 >= 0.36 and ev_c >= 0.0:
                c = dict(comb_2_leg)
                c["ev"] = ev_c
                candidate_legs.append(c)

        td_combos_by_game[m_key] = combo_cards

        # --- D. PLAYER 1ST-DRIVE PROPS (RECEPTIONS & QB PASS YDS) ---
        for pinfo in active_roster_groups:
            grp = pinfo["grp"]
            n_g = len(grp)
            if pinfo["pos"] in ("WR", "TE", "RB") and n_g >= 3 and grp["receptions"].mean() >= 2.5:
                fd_hits = rec_fd_games.get(pinfo["pid"], 0)
                raw_rate = min(fd_hits / n_g, 0.90)
                mult = get_opp_mult(pinfo["opp"], "pass")
                # Light Bayesian smoothing toward 32%
                p_fd_rec = float(np.clip(((fd_hits + 0.8) / (n_g + 2.5)) * mult, 0.14, 0.78))
                mkt_rate = float(np.clip((fd_hits + 1.0) / (n_g + 3.0), 0.16, 0.74))
                yes_odds = vigged_odds_from_prob(mkt_rate, vig=0.06)
                no_odds = vigged_odds_from_prob(1.0 - mkt_rate, vig=0.06)
                ckey = f"fd_rec_{pinfo['pid']}"

                yes_leg = {
                    "id": f"fd_rec_{pinfo['pid']}_yes",
                    "conflict_key": ckey,
                    "game": m_key,
                    "team": pinfo["team"],
                    "player_ids": [pinfo["pid"]],
                    "type_group": "first_drive",
                    "market": "1st Drive Rec",
                    "label": f"{pinfo['player']} 1st Drive 1+ Rec",
                    "model_prob": p_fd_rec,
                    "book_odds": yes_odds,
                    "detail": f"Hit in {fd_hits}/{n_g} games ({raw_rate*100:.0f}%) • Model {p_fd_rec*100:.0f}%",
                }
                no_leg = {
                    "id": f"fd_rec_{pinfo['pid']}_no",
                    "conflict_key": ckey,
                    "game": m_key,
                    "team": pinfo["team"],
                    "player_ids": [pinfo["pid"]],
                    "type_group": "first_drive",
                    "market": "1st Drive Rec",
                    "label": f"{pinfo['player']} 1st Drive 0 Rec",
                    "model_prob": 1.0 - p_fd_rec,
                    "book_odds": no_odds,
                    "detail": f"Model No-Catch chance: {(1.0-p_fd_rec)*100:.0f}%",
                }
                fd_rec_cards.append({
                    "player_id": pinfo["pid"],
                    "player": pinfo["player"],
                    "team": pinfo["team"],
                    "opp": pinfo["opp"],
                    "role_tag": pinfo["role_tag"],
                    "jersey": pinfo["jersey"],
                    "headshot": pinfo["headshot"],
                    "fd_hits": fd_hits,
                    "n_g": n_g,
                    "p_yes": p_fd_rec,
                    "yes_odds": yes_odds,
                    "no_odds": no_odds,
                    "yes_leg": yes_leg,
                    "no_leg": no_leg,
                })

            elif pinfo["pos"] == "QB":
                qb_list = qb_fd_yds.get(pinfo["pid"], [])
                if len(qb_list) >= 2:
                    avg_fd_y = float(np.mean(qb_list))
                    std_fd_y = max(float(np.std(qb_list)), 14.0)
                    mult = get_opp_mult(pinfo["opp"], "pass")
                    proj_fd_y = avg_fd_y * mult
                    line_fd_y = max(math.floor(avg_fd_y) + 0.5, 14.5)
                    p_ov = float(np.clip(norm_cdf((proj_fd_y - line_fd_y) / std_fd_y), 0.20, 0.80))
                    p_un = 1.0 - p_ov
                    ckey = f"fd_qbyds_{pinfo['pid']}"
                    ov_leg = {
                        "id": f"fd_qbyds_{pinfo['pid']}_ov",
                        "conflict_key": ckey,
                        "game": m_key,
                        "team": pinfo["team"],
                        "player_ids": [pinfo["pid"]],
                        "type_group": "first_drive",
                        "market": "1st Drive Pass Yds",
                        "label": f"{pinfo['player']} 1st Drive Over {line_fd_y} Pass Yds",
                        "model_prob": p_ov,
                        "book_odds": -115,
                        "detail": f"Avg {avg_fd_y:.1f} yds on 1st drive • Proj {proj_fd_y:.1f}",
                    }
                    un_leg = {
                        "id": f"fd_qbyds_{pinfo['pid']}_un",
                        "conflict_key": ckey,
                        "game": m_key,
                        "team": pinfo["team"],
                        "player_ids": [pinfo["pid"]],
                        "type_group": "first_drive",
                        "market": "1st Drive Pass Yds",
                        "label": f"{pinfo['player']} 1st Drive Under {line_fd_y} Pass Yds",
                        "model_prob": p_un,
                        "book_odds": -115,
                        "detail": f"Avg {avg_fd_y:.1f} yds on 1st drive • Proj {proj_fd_y:.1f}",
                    }
                    fd_qb_cards.append({
                        "player_id": pinfo["pid"],
                        "player": pinfo["player"],
                        "team": pinfo["team"],
                        "opp": pinfo["opp"],
                        "role_tag": "QB1",
                        "jersey": pinfo["jersey"],
                        "headshot": pinfo["headshot"],
                        "avg_fd_y": avg_fd_y,
                        "proj_fd_y": proj_fd_y,
                        "line_fd_y": line_fd_y,
                        "p_ov": p_ov,
                        "p_un": p_un,
                        "ov_leg": ov_leg,
                        "un_leg": un_leg,
                    })

        fd_rec_cards.sort(key=lambda x: x["p_yes"], reverse=True)
        first_drive_by_game[m_key] = {
            "teams": team_fd_cards,
            "recs": fd_rec_cards[:8],
            "qbs": fd_qb_cards,
        }

        for rcard in fd_rec_cards[:2]:
            ev = rcard["p_yes"] * american_to_decimal(rcard["yes_odds"]) - 1.0
            if rcard["p_yes"] >= 0.40 and ev >= 0.01:
                c = dict(rcard["yes_leg"])
                c["ev"] = ev
                candidate_legs.append(c)

    return {
        "team_meta": team_meta,
        "games_list": games_list,
        "props_by_game": props_by_game,
        "td_scorers_by_game": td_scorers_by_game,
        "td_combos_by_game": td_combos_by_game,
        "first_drive_by_game": first_drive_by_game,
        "candidate_legs": candidate_legs,
        "filter_note": " + ".join(filter_status) if filter_status else "Recent Box-Score Active Filter",
    }

# ---------------------------------------------------------
# 4. INSTANT CALLBACKS (CONFLICT LOCK + HIDE PLAYER)
# ---------------------------------------------------------
if "slip" not in st.session_state:
    st.session_state.slip = {}
if "hidden_players" not in st.session_state:
    st.session_state.hidden_players = {}  # pid -> player_name
if "active_nav" not in st.session_state:
    st.session_state.active_nav = "🏈 Games"
if "juiced_size" not in st.session_state:
    st.session_state.juiced_size = "8 Legs"
if "parlay_mix" not in st.session_state:
    st.session_state.parlay_mix = "All Markets"
if "avatar_style" not in st.session_state:
    st.session_state.avatar_style = "📸 Photos"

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
    # Strip hidden player from active Bet Slip automatically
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

def load_parlay_to_slip(legs: list[dict]):
    st.session_state.slip = {leg["id"]: leg for leg in legs}
    st.session_state.active_nav = "🎫 Bet Slip"

def shift_week(new_week: int):
    st.session_state.selected_week = new_week

def render_hidden_players_bar(prefix: str):
    hidden = st.session_state.hidden_players
    if not hidden:
        return
    with st.expander(f"👁️ Hidden Players ({len(hidden)}) — Excluded from Props & Auto-Parlays", expanded=False):
        h_cols = st.columns(2)
        for idx, (pid, pname) in enumerate(list(hidden.items())):
            with h_cols[idx % 2]:
                st.button(
                    f"↩ Restore {pname}",
                    key=f"{prefix}_unhide_{pid}",
                    use_container_width=True,
                    on_click=unhide_player,
                    args=(pid,),
                )
        st.button(
            "Restore All Hidden Players",
            key=f"{prefix}_unhide_all",
            type="secondary",
            use_container_width=True,
            on_click=unhide_all_players,
        )

# ---------------------------------------------------------
# 5. LOAD CACHED WEEK BUNDLE & HEADER UI
# ---------------------------------------------------------
with st.spinner("Loading 2026 nflverse data, logos & active rosters..."):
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
    <div class="hero-title">🏈 GRIDIRON EDGE <span style="color:#00E676; font-size:0.85rem;">• WEEK {st.session_state.selected_week}</span></div>
    <div class="hero-sub">nflfastR EPA Model vs. Vegas • Verified via {html.escape(bundle['filter_note'])}</div>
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
    st.markdown(
        f"<div style='text-align:center; padding-top:7px; font-weight:800; color:#E2E8F0;'>2026 Week {st.session_state.selected_week}</div>",
        unsafe_allow_html=True,
    )
with wc3:
    st.button(
        "Next ▶",
        use_container_width=True,
        disabled=(wk_idx == len(all_weeks) - 1),
        on_click=shift_week,
        args=(all_weeks[min(len(all_weeks) - 1, wk_idx + 1)],),
    )

# Main Navigation Bar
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
                <span style="color:#CBD5E1; font-size:0.79rem;">Model Hit Chance: <b>{slip_prob*100:.1f}%</b> • Fair Odds: <b>{format_odds(slip_fair)}</b></span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sc2:
        st.button("Open Slip →", type="primary", use_container_width=True, on_click=set_nav, args=("🎫 Bet Slip",))

# =========================================================
# VIEW 1: GAMES (WITH TEAM LOGOS)
# =========================================================
if active_view == "🏈 Games":
    with st.expander("ℹ️ How to Read This (Plain English)", expanded=False):
        st.markdown(
            """
            - **Green Bar (Model %):** How often the `nflfastR` EPA model expects the favorite to win.
            - **Blue Bar (Vegas %):** What sportsbooks expect based on their current line.
            - **Tap Any Odds Tile:** Lights up neon green and adds to your **Bet Slip**. Tapping the opposite side automatically swaps it.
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
                        Model Score: <b style="color:#F8FAFC;">{g['away']} {g['away_pts']:.1f} – {g['home']} {g['home_pts']:.1f}</b>
                        &nbsp;•&nbsp; Total: <b>{g['proj_total']:.1f}</b>
                    </div>
                    <div class="prob-wrap">
                        <div class="prob-labels">
                            <span>🟢 Model Win Chance ({fav_name})</span>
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
# VIEW 2: PROPS (14 CATEGORIES + HEADSHOTS/JERSEYS + HIDE)
# =========================================================
elif active_view == "🎯 Props":
    if not games_list:
        st.info("No games available for this week.")
    else:
        render_hidden_players_bar("props")

        matchup_names = [g["matchup"] for g in games_list]
        if "prop_game" not in st.session_state or st.session_state.prop_game not in matchup_names:
            st.session_state.prop_game = matchup_names[0]

        top_r1, top_r2 = st.columns([2.2, 1.4])
        with top_r1:
            st.markdown("**1. Tap a Game**")
        with top_r2:
            st.segmented_control(
                "Avatar",
                options=["📸 Photos", "👕 Jerseys"],
                key="avatar_style",
                selection_mode="single",
                label_visibility="collapsed",
            )
        avatar_style = st.session_state.avatar_style or "📸 Photos"

        sel_game = st.pills("Game", options=matchup_names, default=st.session_state.prop_game, selection_mode="single", label_visibility="collapsed")
        if sel_game is not None:
            st.session_state.prop_game = sel_game

        if "prop_cat" not in st.session_state or st.session_state.prop_cat not in ALL_PROP_CATEGORIES:
            st.session_state.prop_cat = ALL_PROP_CATEGORIES[0]

        st.markdown("**2. Tap a Prop Category**")
        sel_cat = st.pills("Category", options=ALL_PROP_CATEGORIES, default=st.session_state.prop_cat, selection_mode="single", label_visibility="collapsed")
        if sel_cat is not None:
            st.session_state.prop_cat = sel_cat

        cur_game = st.session_state.prop_game
        cur_cat = st.session_state.prop_cat

        # --- SPECIAL VIEW A: ANYTIME TD & 2+ TDs ---
        if cur_cat == "🔥 Anytime TD":
            td_rows = [t for t in td_scorers_by_game.get(cur_game, []) if t["player_id"] not in hidden_ids]
            if not td_rows:
                st.info("No active TD scorers found for this game.")
            else:
                st.caption("Poisson TD model adjusted for opponent defense. Tap **Anytime TD** or **2+ TDs** to add to your Bet Slip, or **✕ Hide** to exclude an inactive player.")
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
                                        <div style="font-weight:800; color:#F8FAFC; font-size:0.96rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
                                            {html.escape(tc['player'])}
                                        </div>
                                        <span style="color:{adj_c}; font-weight:700; font-size:0.75rem; white-space:nowrap;">Matchup {tc['mult_pct']:+.1f}%</span>
                                    </div>
                                    <div style="font-size:0.78rem; color:#94A3B8; margin-top:1px;">
                                        {tlogo} {tc['team']} {tc['role_tag']} vs {tc['opp']} • {tc['total_tds']} TDs in {tc['games_played']} gms
                                    </div>
                                    <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">
                                        Expected TDs: <b style="color:#00E676;">{tc['lam']:.2f}</b> • Fair Anytime: <b>{format_odds(prob_to_american(tc['p_atd']))}</b>
                                    </div>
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

        # --- SPECIAL VIEW B: COMBINED PLAYER TDs ---
        elif cur_cat == "🤝 TD Combos":
            combos = [
                c for c in td_combos_by_game.get(cur_game, [])
                if c["p1"]["player_id"] not in hidden_ids and c["p2"]["player_id"] not in hidden_ids
            ]
            if not combos:
                st.info("Not enough active TD scorers to form player combos for this game.")
            else:
                st.caption("Combined Player Touchdowns: pick **Combined 2+ TDs** (either player can score both!) or **Both Score 1+ TD**.")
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
                                <div style="display:flex; align-items:center; gap:8px;">
                                    {v1}
                                    <span style="color:#00E676; font-weight:900; font-size:1.1rem;">+</span>
                                    {v2}
                                </div>
                                <span class="edge-badge-mild">{html.escape(cc['tag'])}</span>
                            </div>
                            <div style="font-weight:800; color:#F8FAFC; font-size:0.95rem; margin-top:7px;">
                                {l1} {html.escape(p1['player'])} + {l2} {html.escape(p2['player'])}
                            </div>
                            <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">
                                Combined Expected TDs: <b style="color:#00E676;">{cc['lam_sum']:.2f}</b>
                                &nbsp;•&nbsp; 2+ Combined Fair: <b>{format_odds(prob_to_american(cc['p_comb_2']))}</b>
                            </div>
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

        # --- SPECIAL VIEW C: 1ST DRIVE PROPS ---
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
                            &nbsp;•&nbsp; Model Score: <b style="color:#00E676;">{tc['p_score']*100:.0f}%</b> • TD: <b style="color:#38BDF8;">{tc['p_td']*100:.0f}%</b>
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
                                    <div style="font-size:0.80rem; color:#CBD5E1; margin-top:2px;">
                                        1st Drive Proj: <b style="color:#00E676;">{qc['proj_fd_y']:.1f} yds</b> • 2026 Avg: <b>{qc['avg_fd_y']:.1f}</b>
                                    </div>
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
                                    <div style="font-size:0.80rem; color:#CBD5E1; margin-top:2px;">
                                        2026 1st-Drive Catch: <b>{rc['fd_hits']}/{rc['n_g']} gms</b> • Model: <b style="color:#00E676;">{rc['p_yes']*100:.0f}%</b>
                                    </div>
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
            prop_rows = [
                p for p in props_by_game.get(cur_game, {}).get(cur_cat, [])
                if p["player_id"] not in hidden_ids
            ]
            if not prop_rows:
                st.info("No active qualifying starters found for this category.")
            else:
                st.caption("Tap **Over** or **Under** to light up your pick (auto-swaps opposite side). Tap **✕ Hide** to exclude any player across the whole app.")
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
                                        <div style="font-weight:800; color:#F8FAFC; font-size:0.96rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">
                                            {html.escape(pr['player'])}
                                        </div>
                                        <span style="color:{adj_c}; font-weight:700; font-size:0.75rem; white-space:nowrap;">Matchup {pr['mult_pct']:+.1f}%</span>
                                    </div>
                                    <div style="font-size:0.78rem; color:#94A3B8; margin-top:1px;">
                                        {tlogo} {pr['team']} {pr['role_tag']} vs {pr['opp']}
                                    </div>
                                    <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">
                                        Model Proj: <b style="color:#00E676;">{pr['proj']:.1f}</b>
                                        &nbsp;•&nbsp; L4 Avg: <b>{pr['last4_avg']:.1f}</b>
                                        &nbsp;•&nbsp; Est: <b>{pr['est_line']}</b>
                                    </div>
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

                # Custom FanDuel/DraftKings Line Checker
                st.divider()
                st.markdown("#### 🔍 Check a Specific FanDuel / DraftKings Prop Line")
                p_names = [p["player"] for p in prop_rows[:8]]
                if "chk_player" not in st.session_state or st.session_state.chk_player not in p_names:
                    st.session_state.chk_player = p_names[0]
                picked_p = st.pills("Pick Player", options=p_names, default=st.session_state.chk_player, selection_mode="single", label_visibility="collapsed")
                if picked_p is not None:
                    st.session_state.chk_player = picked_p

                pr_sel = next(p for p in prop_rows if p["player"] == st.session_state.chk_player)
                custom_line = st.number_input(
                    f"Enter FanDuel/DraftKings line for {pr_sel['player']} ({cur_cat})",
                    min_value=0.5,
                    value=float(pr_sel["est_line"]),
                    step=0.5,
                )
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
                cc1.metric("Model Projection", f"{pr_sel['proj']:.1f}")
                cc2.metric("Best Lean", f"{best_side} ({best_prob*100:.0f}%)")
                cc3.metric("2026 Over Rate", f"{hit_cnt}/{tot_g}", f"{(hit_cnt/tot_g)*100:.0f}%")

                custom_leg = {
                    "id": f"custom_prop_{pr_sel['player_id']}_{cur_cat}_{custom_line}_{best_side}",
                    "conflict_key": pr_sel["conflict_key"],
                    "game": cur_game,
                    "team": pr_sel["team"],
                    "player_ids": [pr_sel["player_id"]],
                    "type_group": "prop",
                    "market": cur_cat,
                    "label": f"{pr_sel['player']} {best_side.title()} {custom_line} {cur_cat}",
                    "model_prob": best_prob,
                    "book_odds": -115,
                    "detail": f"Model projects {pr_sel['proj']:.1f} ({best_prob*100:.0f}%)",
                }
                st.button(
                    f"➕ Add {custom_leg['label']} to Bet Slip",
                    type="primary",
                    use_container_width=True,
                    on_click=add_leg_replace_conflict,
                    args=(custom_leg,),
                )

# =========================================================
# VIEW 3: 3 AUTO-GENERATED PARLAYS (LIVE-FILTERED)
# =========================================================
elif active_view == "⚡ Parlays":
    st.markdown("### ⚡ Auto-Generated Week Parlays")
    st.caption("Automatically blends Games, Player Props, Anytime TDs, TD Combos & 1st Drive edges — excluding any players you hide.")

    render_hidden_players_bar("parlays")

    st.markdown("**Market Mix**")
    sel_mix = st.pills(
        "Parlay Mix",
        options=["All Markets", "Props, TDs & 1st Drive", "Games Only"],
        default=st.session_state.parlay_mix,
        selection_mode="single",
        label_visibility="collapsed",
    )
    if sel_mix is not None:
        st.session_state.parlay_mix = sel_mix

    # Filter candidate legs dynamically (<1ms) to respect Hidden Players & Market Mix
    filtered_pool = [
        l for l in bundle["candidate_legs"]
        if not any(pid in hidden_ids for pid in l.get("player_ids", []))
    ]
    if st.session_state.parlay_mix == "Games Only":
        filtered_pool = [l for l in filtered_pool if l["type_group"] == "game"]
    elif st.session_state.parlay_mix == "Props, TDs & 1st Drive":
        filtered_pool = [l for l in filtered_pool if l["type_group"] != "game"]

    juiced_map = {"6 Legs": 6, "8 Legs": 8, "10 Legs": 10, "MAX SLATE": 16}
    p_cons = build_parlay(filtered_pool, 2.00, 4.00, "conservative")
    p_mid = build_parlay(filtered_pool, 4.01, 11.00, "balanced")
    p_juice = build_parlay(filtered_pool, 11.01, 99999.0, "juiced", target_legs=juiced_map[st.session_state.juiced_size])

    def render_parlay_card(title: str, subtitle: str, accent: str, legs: list[dict], btn_key: str):
        if not legs:
            st.warning(f"Not enough qualifying legs to build {title} with the current filter.")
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
                        <div style="font-size:1.06rem; font-weight:800; color:#FFFFFF;">{title}</div>
                        <div style="font-size:0.77rem; color:#94A3B8;">{subtitle} • {len(legs)} Legs</div>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:1.25rem; font-weight:900; color:{accent};">{format_odds(est_book_odds)}</div>
                        <div style="font-size:0.74rem; color:#CBD5E1;">$10 wins <b>${payout_10:,.2f}</b></div>
                    </div>
                </div>
                <div style="display:flex; gap:12px; margin:10px 0 8px 0; background:#0F1722; padding:8px 10px; border-radius:10px; font-size:0.79rem; flex-wrap:wrap;">
                    <div>Model Fair Odds: <b style="color:#00E676;">{format_odds(model_fair_odds)}</b></div>
                    <div>Model Hit %: <b style="color:#00E676;">{comb_prob*100:.1f}%</b></div>
                    <div>Book Implied: <b style="color:#38BDF8;">{book_imp_prob:.1f}%</b></div>
                </div>
                {leg_html}
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.button(
            f"🎫 Load {title} into Bet Slip & Compare to FD/DK",
            key=btn_key,
            type="primary",
            use_container_width=True,
            on_click=load_parlay_to_slip,
            args=(legs,),
        )
        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

    render_parlay_card("🛡️ Conservative Parlay", "Target: +100 to +300 • Safest high-probability legs", "#00E676", p_cons, "load_cons")
    render_parlay_card("⚖️ Middle Ground Parlay", "Target: +301 to +1,000 • Balanced value & upside", "#38BDF8", p_mid, "load_mid")

    st.markdown("**🚀 Juiced Longshot Size**")
    sel_js = st.pills("Juiced Legs", options=["6 Legs", "8 Legs", "10 Legs", "MAX SLATE"], default=st.session_state.juiced_size, selection_mode="single", label_visibility="collapsed")
    if sel_js is not None:
        st.session_state.juiced_size = sel_js

    render_parlay_card("🚀 Juiced Longshot Parlay", "Target: +1,000+ • Max-upside positive-edge lotto", "#F59E0B", p_juice, "load_juice")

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
                    Tap any Spread, Moneyline, Total, Player Prop, TD, or 1st Drive pick—or load one of the 3 Auto-Parlays—to compare against FanDuel and DraftKings.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        b1, b2 = st.columns(2)
        with b1:
            st.button("🏈 Browse Games", type="primary", use_container_width=True, on_click=set_nav, args=("🏈 Games",))
        with b2:
            st.button("⚡ View 3 Auto-Parlays", type="secondary", use_container_width=True, on_click=set_nav, args=("⚡ Parlays",))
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
                            <div style="font-size:0.76rem; color:#94A3B8;">{html.escape(leg['game'])} • {html.escape(leg['detail'])} • Model: <b style="color:#00E676;">{leg['model_prob']*100:.0f}%</b></div>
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
        st.markdown("#### 📊 Model Fair Price")
        m1, m2, m3 = st.columns(3)
        m1.metric("Legs", f"{len(slip_legs)}")
        m2.metric("Model Hit %", f"{comb_prob*100:.1f}%")
        m3.metric("Model Fair Odds", format_odds(model_fair_odds))
        st.caption(
            f"Plain English: Based on `nflfastR` EPA & Poisson math, this parlay should hit about **{comb_prob*100:.1f}%** of the time. "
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
                headline = f"✅ {book_name} BEATS THE MODEL (+{ev_pct:.1f}% Edge)"
                plain = f"{book_name} is paying MORE than our model's fair odds ({format_odds(model_fair_odds)}). Good value bet!"
            elif ev_pct >= -3.0:
                cls = "verdict-mid"
                headline = f"⚖️ {book_name} IS FAIR ({ev_pct:+.1f}% Edge)"
                plain = f"Right around the model's true price ({format_odds(model_fair_odds)}). Solid if you like the matchups."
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
                        <span>Model % vs Book %: <b>{comb_prob*100:.1f}%</b> vs <b>{imp_p:.1f}%</b></span>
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
                st.success(f"🏆 **Best Book:** Place this on **FanDuel ({format_odds(int(fd_odds))})** — it beats DraftKings by **{fd_ev - dk_ev:.1f}%** in value.")
            elif dk_ev > fd_ev:
                st.success(f"🏆 **Best Book:** Place this on **DraftKings ({format_odds(int(dk_odds))})** — it beats FanDuel by **{dk_ev - fd_ev:.1f}%** in value.")
            else:
                st.info("🤝 **Tie:** Both FanDuel and DraftKings are offering identical value on this parlay.")
