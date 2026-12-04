import math
import streamlit as st
import nflreadpy as nfl
import pandas as pd
import numpy as np

# ---------------------------------------------------------
# 1. PAGE CONFIG & FULL-BLEED SPORTSBOOK STYLING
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
    padding-top: 0.75rem !important;
    padding-bottom: 3.5rem !important;
    padding-left: 0.85rem !important;
    padding-right: 0.85rem !important;
    max-width: 900px !important;
    margin: 0 auto !important;
}
.hero-banner {
    background: linear-gradient(135deg, #0D2818 0%, #10253A 55%, #0F172A 100%);
    border: 1px solid #1E3A2F;
    border-top: 3px solid #00E676;
    border-radius: 16px;
    padding: 14px 16px;
    margin-bottom: 12px;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.45);
}
.hero-title {
    font-size: 1.35rem;
    font-weight: 800;
    letter-spacing: 0.4px;
    color: #FFFFFF;
    margin: 0;
}
.hero-sub {
    font-size: 0.80rem;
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
.sb-matchup {
    font-size: 1.05rem;
    font-weight: 800;
    color: #F8FAFC;
}
.sb-score {
    font-size: 0.85rem;
    color: #94A3B8;
    margin-top: 2px;
}
.edge-badge-strong {
    display: inline-block;
    background: rgba(0, 230, 118, 0.16);
    color: #00E676;
    border: 1px solid #00E676;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.72rem;
    font-weight: 800;
}
.edge-badge-mild {
    display: inline-block;
    background: rgba(56, 189, 248, 0.15);
    color: #38BDF8;
    border: 1px solid #38BDF8;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.72rem;
    font-weight: 800;
}
.edge-badge-even {
    display: inline-block;
    background: rgba(148, 163, 184, 0.14);
    color: #CBD5E1;
    border: 1px solid #475569;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.72rem;
    font-weight: 700;
}
.prob-wrap { margin: 8px 0 6px 0; }
.prob-labels {
    display: flex;
    justify-content: space-between;
    font-size: 0.78rem;
    color: #CBD5E1;
    margin-bottom: 4px;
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
div.stButton > button {
    border-radius: 11px !important;
    font-weight: 700 !important;
    font-size: 0.86rem !important;
    padding: 0.55rem 0.65rem !important;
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
    padding: 10px 14px;
    margin-bottom: 10px;
    display: flex;
    justify-content: space-between;
    align-items: center;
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
# 2. MATH & ODDS HELPERS
# ---------------------------------------------------------
def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def prob_to_american(p: float) -> int:
    p = min(max(p, 0.001), 0.995)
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

def vigged_ml_from_prob(p: float, vig: float = 0.045) -> int:
    adj_p = min(max(p + (vig / 2.0), 0.03), 0.96)
    return prob_to_american(adj_p)

def pick_col(df: pd.DataFrame, candidates: list[str]):
    return next((c for c in candidates if c in df.columns), None)

PROP_SPECS = {
    "Pass Yds": ("QB", "passing_yards", "pass", 110.0),
    "Pass TDs": ("QB", "passing_tds", "pass", 0.5),
    "Rush Yds": ("RB", "rushing_yards", "rush", 30.0),
    "Rec Yds": ("WR/TE", "receiving_yards", "pass", 28.0),
    "Receptions": ("WR/TE", "receptions", "pass", 2.4),
}

# ---------------------------------------------------------
# 3. CACHED DATA LOADERS (RAW + PRECOMPUTED PER-WEEK BUNDLE)
# ---------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def load_raw_nfl_data(season: int):
    pbp = nfl.load_pbp(season).to_pandas()
    sched = nfl.load_schedules(season).to_pandas()
    players = nfl.load_player_stats(season).to_pandas()

    # Optional active-roster, depth-chart & injury feeds (fail-safe)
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

    return pbp, sched, players, rosters, depth, injuries

@st.cache_data(ttl=3600, show_spinner=False)
def get_season_weeks(season: int):
    _, sched, _, _, _, _ = load_raw_nfl_data(season)
    if "season" in sched.columns:
        sched = sched[sched["season"] == season]
    reg = sched[sched["game_type"] == "REG"]
    upcoming = reg[reg["home_score"].isna()]
    all_weeks = sorted(reg["week"].dropna().astype(int).unique().tolist())
    default_week = int(upcoming["week"].min()) if not upcoming.empty else int(reg["week"].max())
    return all_weeks, default_week

def build_active_player_filters(rosters: pd.DataFrame, depth: pd.DataFrame, injuries: pd.DataFrame, players: pd.DataFrame):
    """
    Returns:
      active_team_map: dict[gsis_id -> current_team] for ACT players only
      ruled_out_ids: set[gsis_id] for Out/Doubtful/IR players
      qb1_by_team: dict[team -> gsis_id] for confirmed starting QB1s
      depth_rank_map: dict[(team, gsis_id) -> int best offensive depth rank]
      filter_status: list[str] labels of active filters
    """
    active_team_map: dict[str, str] = {}
    ruled_out_ids: set[str] = set()
    qb1_by_team: dict[str, str] = {}
    depth_rank_map: dict[tuple[str, str], int] = {}
    filter_status: list[str] = []

    # 1. Weekly Roster Active Check (filters out waived/cut/IR/PUP/PS players)
    if not rosters.empty:
        id_c = pick_col(rosters, ["gsis_id", "player_id"])
        tm_c = pick_col(rosters, ["team", "club_code"])
        st_c = pick_col(rosters, ["status"])
        wk_c = pick_col(rosters, ["week"])
        if id_c and tm_c:
            r_df = rosters.copy()
            if wk_c and r_df[wk_c].notna().any():
                max_r_wk = r_df[wk_c].max()
                r_df = r_df[r_df[wk_c] == max_r_wk]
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

    # 2. Injury Report Check (filters out Out / Doubtful / IR)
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

    # 3. Depth Chart Check (handles 2025/2026 ESPN dt/pos_rank AND legacy week/depth_team)
    if not depth.empty:
        id_c = pick_col(depth, ["gsis_id", "player_id"])
        tm_c = pick_col(depth, ["team", "club_code"])
        pos_c = pick_col(depth, ["pos_abb", "position", "pos_name"])
        rank_c = pick_col(depth, ["pos_rank", "depth_team"])
        dt_c = pick_col(depth, ["dt", "week"])
        if id_c and tm_c and pos_c and rank_c:
            dc = depth.copy()
            if dt_c and dc[dt_c].notna().any():
                # Take the latest snapshot per team
                latest_per_team = dc.groupby(tm_c)[dt_c].transform("max")
                dc = dc[dc[dt_c] == latest_per_team]

            dc["_pos"] = dc[pos_c].astype(str).str.upper().str.strip()
            dc["_rank"] = pd.to_numeric(dc[rank_c], errors="coerce")
            # Restrict to offensive skill positions so KR/PR rank #1 doesn't spoof WR1
            dc = dc[dc["_pos"].isin(["QB", "RB", "FB", "WR", "TE"]) & dc["_rank"].notna()]

            for _, row in dc[[tm_c, id_c, "_pos", "_rank"]].dropna().iterrows():
                tm = str(row[tm_c])
                pid = str(row[id_c])
                pos = str(row["_pos"])
                rk = int(row["_rank"])

                # Skip players explicitly waived/inactive or ruled out
                if pid in ruled_out_ids:
                    continue
                if active_team_map and active_team_map.get(pid) != tm:
                    continue

                prev_rk = depth_rank_map.get((tm, pid), 99)
                if rk < prev_rk:
                    depth_rank_map[(tm, pid)] = rk

                # Track lowest-ranked active QB per team as QB1
                if pos == "QB":
                    if tm not in qb1_by_team or rk < depth_rank_map.get((tm, qb1_by_team[tm]), 99):
                        qb1_by_team[tm] = pid

            if depth_rank_map:
                filter_status.append("Depth Charts")

    # 4. Fallback QB1 detection from most recent completed game for any team missing from depth charts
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

    return active_team_map, ruled_out_ids, qb1_by_team, depth_rank_map, filter_status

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

def build_parlay(legs_pool: list[dict], min_dec: float, max_dec: float, mode: str, target_legs: int = 8) -> list[dict]:
    selected = []
    used_games = set()
    used_slots = set()
    used_conflicts = set()
    cur_dec = 1.0

    if mode == "conservative":
        ranked = sorted(
            [l for l in legs_pool if l["model_prob"] >= 0.55 and l["book_odds"] <= 140],
            key=lambda x: (x["model_prob"] * 0.7 + max(x["ev"], -0.05) * 0.3),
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
            [l for l in legs_pool if l["model_prob"] >= 0.51 and -240 <= l["book_odds"] <= 170],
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

    ranked = sorted(
        [l for l in legs_pool if l["model_prob"] >= 0.46 and l["book_odds"] >= -180],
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
    """Precomputes EVERYTHING for the selected week once per hour so every tap is instant."""
    pbp, sched, players, rosters, depth, injuries = load_raw_nfl_data(season)
    if "season" in sched.columns:
        sched = sched[sched["season"] == season]
    reg_sched = sched[sched["game_type"] == "REG"].copy()
    completed = reg_sched.dropna(subset=["home_score", "away_score"])
    lg_ppg = float((completed["home_score"].mean() + completed["away_score"].mean()) / 2) if not completed.empty else 22.5

    team_epa, lg_epa, lg_pass, lg_rush = build_team_epa(pbp)
    active_team_map, ruled_out_ids, qb1_by_team, depth_rank_map, filter_status = build_active_player_filters(
        rosters, depth, injuries, players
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
            home_ml = vigged_ml_from_prob(vegas_home_win_p)
            away_ml = vigged_ml_from_prob(1.0 - vegas_home_win_p)
        else:
            vegas_home_win_p = model_home_win_p
            home_ml = vigged_ml_from_prob(model_home_win_p)
            away_ml = vigged_ml_from_prob(model_away_win_p)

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

        # Build the 6 tap-ready legs with conflict_keys so opposing sides auto-swap
        away_sp_leg = {
            "id": f"sp_{away}_{home}",
            "conflict_key": f"game_spread_{away}_{home}",
            "game": matchup_key,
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

    # Precompute Active-Only Player Props for every game in the week
    team_col = pick_col(players, ["team", "recent_team"])
    name_col = pick_col(players, ["player_display_name", "player_name"])
    att_col = pick_col(players, ["attempts", "passing_attempts"])
    p_reg = players[players["season_type"] == "REG"].copy() if not players.empty else pd.DataFrame()

    # Latest completed week per team (for recency checks)
    team_last_wk = p_reg.groupby(team_col)["week"].max().to_dict() if not p_reg.empty and team_col else {}

    def get_opp_mult(opp_team: str, play_kind: str) -> float:
        if opp_team not in team_epa.index:
            return 1.0
        diff = (
            team_epa.loc[opp_team, "def_pass_blend"] - lg_pass
            if play_kind == "pass"
            else team_epa.loc[opp_team, "def_rush_blend"] - lg_rush
        )
        return float(np.clip(1.0 + diff * 0.75, 0.85, 1.15))

    props_by_game: dict[str, dict[str, list[dict]]] = {}
    for g in games_list:
        away, home = g["away"], g["home"]
        m_key = g["matchup"]
        props_by_game[m_key] = {}

        if p_reg.empty or not team_col or not name_col:
            for plabel in PROP_SPECS:
                props_by_game[m_key][plabel] = []
            continue

        # Match players whose CURRENT active team (or latest team if rosters empty) is home/away
        g_players = p_reg[p_reg[team_col].isin([away, home])].copy()
        if active_team_map:
            # Also pull stats from earlier teams if a player was traded onto home/away
            active_ids_in_game = {pid for pid, tm in active_team_map.items() if tm in (away, home)}
            g_players = p_reg[p_reg["player_id"].astype(str).isin(active_ids_in_game)].copy()
            g_players["_cur_team"] = g_players["player_id"].astype(str).map(active_team_map)
        else:
            g_players["_cur_team"] = g_players[team_col]

        for plabel, (pos_group, stat_col, kind, min_avg) in PROP_SPECS.items():
            if stat_col not in g_players.columns:
                props_by_game[m_key][plabel] = []
                continue

            if pos_group == "WR/TE":
                sub = g_players[g_players["position"].isin(["WR", "TE", "RB"])]
            else:
                sub = g_players[g_players["position"] == pos_group]

            rows = []
            for (pid_raw, pteam), grp in sub.groupby(["player_id", "_cur_team"]):
                pid = str(pid_raw)
                # Strict active & injury filter
                if pid in ruled_out_ids:
                    continue
                if active_team_map and active_team_map.get(pid) != pteam:
                    continue

                grp = grp.sort_values("week")
                pname = str(grp[name_col].dropna().iloc[-1]) if grp[name_col].notna().any() else pid
                ppos = str(grp["position"].dropna().iloc[-1]) if grp["position"].notna().any() else pos_group

                # STRICT QB1 CHECK: blocks backups like Tanner McKee & waived QBs
                if pos_group == "QB":
                    expected_qb1 = qb1_by_team.get(pteam)
                    if expected_qb1 is not None and pid != expected_qb1:
                        continue
                    # Ignore mop-up/kneel-down appearances (<10 attempts) when calculating starter averages
                    if att_col and att_col in grp.columns:
                        real_starts = grp[grp[att_col].fillna(0) >= 10]
                        if not real_starts.empty:
                            grp = real_starts
                    vals = grp[stat_col].fillna(0).astype(float)
                    if len(vals) < 1:
                        continue
                    # Stabilize small-sample new starters (e.g. 1-2 starts) lightly toward league avg
                    raw_season = float(vals.mean())
                    raw_last4 = float(vals.tail(4).mean())
                    if len(vals) < 3:
                        prior = 210.0 if stat_col == "passing_yards" else 1.25
                        weight = len(vals) / 3.0
                        season_avg = weight * raw_season + (1.0 - weight) * prior
                        last4_avg = season_avg
                    else:
                        season_avg = raw_season
                        last4_avg = raw_last4
                    if season_avg < min_avg:
                        continue
                    role_tag = "QB1"
                else:
                    # Skill players: keep active rotation (top depth chart OR played in last 2 team games)
                    rk = depth_rank_map.get((pteam, pid), 99)
                    last_played = int(grp["week"].max())
                    tm_latest = int(team_last_wk.get(pteam, last_played))
                    played_recently = (tm_latest - last_played) <= 2

                    max_allowed_rk = 2 if ppos in ("RB", "TE") else 3
                    if not played_recently and rk > max_allowed_rk:
                        continue

                    vals = grp[stat_col].fillna(0).astype(float)
                    if len(vals) < 2 or vals.mean() < min_avg:
                        continue
                    season_avg = float(vals.mean())
                    last4_avg = float(vals.tail(4).mean())
                    role_tag = f"{ppos}{rk}" if rk <= 3 else ppos

                std_val = max(float(vals.std(ddof=0)), season_avg * 0.22, 0.75)
                opp = away if pteam == home else home
                mult = get_opp_mult(opp, kind)
                proj = (0.60 * season_avg + 0.40 * last4_avg) * mult

                est_line = math.floor(season_avg) + 0.5
                z = (proj - est_line) / std_val
                p_over = float(np.clip(norm_cdf(z), 0.15, 0.85))
                p_under = 1.0 - p_over
                conflict_key = f"prop_{pid}_{plabel}"

                over_leg = {
                    "id": f"prop_{pid}_{plabel}_Over",
                    "conflict_key": conflict_key,
                    "game": m_key,
                    "type_group": "prop",
                    "market": plabel,
                    "label": f"{pname} Over {est_line} {plabel}",
                    "model_prob": p_over,
                    "book_odds": -115,
                    "detail": f"Model projects {proj:.1f} ({p_over*100:.0f}% Over)",
                }
                under_leg = {
                    "id": f"prop_{pid}_{plabel}_Under",
                    "conflict_key": conflict_key,
                    "game": m_key,
                    "type_group": "prop",
                    "market": plabel,
                    "label": f"{pname} Under {est_line} {plabel}",
                    "model_prob": p_under,
                    "book_odds": -115,
                    "detail": f"Model projects {proj:.1f} ({p_under*100:.0f}% Under)",
                }

                rows.append({
                    "player_id": pid,
                    "player": pname,
                    "team": pteam,
                    "opp": opp,
                    "pos": ppos,
                    "role_tag": role_tag,
                    "prop_label": plabel,
                    "conflict_key": conflict_key,
                    "proj": proj,
                    "est_line": est_line,
                    "season_avg": season_avg,
                    "last4_avg": last4_avg,
                    "std": std_val,
                    "mult_pct": (mult - 1.0) * 100.0,
                    "p_over": p_over,
                    "p_under": p_under,
                    "history": vals.tolist(),
                    "over_leg": over_leg,
                    "under_leg": under_leg,
                })

            rows.sort(key=lambda x: x["proj"], reverse=True)
            props_by_game[m_key][plabel] = rows

            # Feed only verified active starters into Auto-Parlays
            if plabel in ("Pass Yds", "Rush Yds", "Rec Yds"):
                for pr in rows[:2]:
                    best_leg = pr["over_leg"] if pr["p_over"] >= pr["p_under"] else pr["under_leg"]
                    if best_leg["model_prob"] >= 0.54:
                        cand = dict(best_leg)
                        cand["ev"] = cand["model_prob"] * american_to_decimal(cand["book_odds"]) - 1.0
                        candidate_legs.append(cand)

    # Pre-build all Auto-Parlay tiers once per week
    parlays = {
        "conservative": build_parlay(candidate_legs, 2.00, 4.00, "conservative"),
        "balanced": build_parlay(candidate_legs, 4.01, 11.00, "balanced"),
        "juiced": {
            "6 Legs": build_parlay(candidate_legs, 11.01, 99999.0, "juiced", target_legs=6),
            "8 Legs": build_parlay(candidate_legs, 11.01, 99999.0, "juiced", target_legs=8),
            "10 Legs": build_parlay(candidate_legs, 11.01, 99999.0, "juiced", target_legs=10),
            "MAX SLATE": build_parlay(candidate_legs, 11.01, 99999.0, "juiced", target_legs=16),
        },
    }

    return {
        "games_list": games_list,
        "props_by_game": props_by_game,
        "parlays": parlays,
        "filter_note": " + ".join(filter_status) if filter_status else "Recent Box-Score Active Filter",
    }

# ---------------------------------------------------------
# 4. INSTANT CALLBACKS (NO DOUBLE RERUNS + CONFLICT LOCK)
# ---------------------------------------------------------
if "slip" not in st.session_state:
    st.session_state.slip = {}
if "active_nav" not in st.session_state:
    st.session_state.active_nav = "🏈 Games"
if "juiced_size" not in st.session_state:
    st.session_state.juiced_size = "8 Legs"

def toggle_leg(leg: dict):
    """Adds/removes a leg and automatically swaps out any conflicting leg (e.g., Over vs Under)."""
    lid = leg["id"]
    if lid in st.session_state.slip:
        del st.session_state.slip[lid]
        return
    ckey = leg.get("conflict_key")
    if ckey:
        to_remove = [k for k, v in st.session_state.slip.items() if v.get("conflict_key") == ckey]
        for k in to_remove:
            del st.session_state.slip[k]
    st.session_state.slip[lid] = leg

def add_leg_replace_conflict(leg: dict):
    ckey = leg.get("conflict_key")
    if ckey:
        to_remove = [k for k, v in st.session_state.slip.items() if v.get("conflict_key") == ckey]
        for k in to_remove:
            del st.session_state.slip[k]
    st.session_state.slip[leg["id"]] = leg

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

# ---------------------------------------------------------
# 5. LOAD CACHED WEEK BUNDLE & HEADER UI
# ---------------------------------------------------------
with st.spinner("Loading 2026 nflverse data & active rosters..."):
    all_weeks, default_week = get_season_weeks(SEASON)
    if "selected_week" not in st.session_state or st.session_state.selected_week not in all_weeks:
        st.session_state.selected_week = default_week
    bundle = compute_week_bundle(SEASON, st.session_state.selected_week)

games_list = bundle["games_list"]
props_by_game = bundle["props_by_game"]
parlays = bundle["parlays"]

st.markdown(
    f"""
<div class="hero-banner">
    <div class="hero-title">🏈 GRIDIRON EDGE <span style="color:#00E676; font-size:0.85rem;">• WEEK {st.session_state.selected_week}</span></div>
    <div class="hero-sub">nflfastR EPA Model vs. Vegas • Verified via {bundle['filter_note']}</div>
</div>
""",
    unsafe_allow_html=True,
)

# Week Selector (Instant on_click callbacks)
wk_idx = all_weeks.index(st.session_state.selected_week)
wc1, wc2, wc3 = st.columns([1, 2, 1])
with wc1:
    st.button(
        "◀ Prev",
        use_container_width=True,
        disabled=(wk_idx == 0),
        on_click=shift_week,
        args=(all_weeks[max(0, wk_idx - 1)],),
    )
with wc2:
    st.markdown(
        f"<div style='text-align:center; padding-top:8px; font-weight:800; color:#E2E8F0;'>2026 Week {st.session_state.selected_week}</div>",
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

# Navigation Bar (Synced directly to session_state via key)
nav_options = ["🏈 Games", "🎯 Props", "⚡ Parlays", "🎫 Bet Slip"]
st.segmented_control(
    "Navigate",
    options=nav_options,
    key="active_nav",
    selection_mode="single",
    label_visibility="collapsed",
)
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
                <div>
                    <span style="color:#00E676; font-weight:800;">🎫 {slip_count}-Leg Parlay Active</span><br/>
                    <span style="color:#CBD5E1; font-size:0.80rem;">Model Hit Chance: <b>{slip_prob*100:.1f}%</b> • Fair Odds: <b>{format_odds(slip_fair)}</b></span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sc2:
        st.button("Open Slip →", type="primary", use_container_width=True, on_click=set_nav, args=("🎫 Bet Slip",))

# =========================================================
# VIEW 1: GAMES (SPREADS, TOTALS, MONEYLINES)
# =========================================================
if active_view == "🏈 Games":
    with st.expander("ℹ️ How to Read This (Plain English)", expanded=False):
        st.markdown(
            """
            - **Green Bar (Model %):** How often the `nflfastR` EPA model expects the favorite to win.
            - **Blue Bar (Vegas %):** What sportsbooks expect based on their current line.
            - **Tap Any Odds Tile:** Tapping a pick lights it up green and adds it to your **Bet Slip**. Tapping the opposite side automatically swaps it so you can never bet against yourself.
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

            st.markdown(
                f"""
                <div class="sb-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                        <div class="sb-matchup">{g['away']} @ {g['home']}</div>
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
                    <div style="font-size:0.79rem; color:#94A3B8; margin-top:6px;">💡 {g['reason']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            legs = g["legs"]
            r1c1, r1c2, r1c3 = st.columns(3)
            with r1c1:
                leg = legs["away_sp"]
                sel = leg["id"] in st.session_state.slip
                st.button(
                    f"{'✓ ' if sel else ''}{g['away_sp_label']}\n({g['away_cover_p']*100:.0f}%)",
                    key=f"btn_{leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                    on_click=toggle_leg,
                    args=(leg,),
                )
            with r1c2:
                leg = legs["away_ml"]
                sel = leg["id"] in st.session_state.slip
                st.button(
                    f"{'✓ ' if sel else ''}{g['away']} ML {format_odds(g['away_ml'])}\n({g['model_away_win_p']*100:.0f}%)",
                    key=f"btn_{leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                    on_click=toggle_leg,
                    args=(leg,),
                )
            with r1c3:
                leg = legs["over"]
                sel = leg["id"] in st.session_state.slip
                st.button(
                    f"{'✓ ' if sel else ''}Over {g['vegas_total']:.1f}\n({g['over_p']*100:.0f}%)",
                    key=f"btn_{leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                    on_click=toggle_leg,
                    args=(leg,),
                )

            r2c1, r2c2, r2c3 = st.columns(3)
            with r2c1:
                leg = legs["home_sp"]
                sel = leg["id"] in st.session_state.slip
                st.button(
                    f"{'✓ ' if sel else ''}{g['home_sp_label']}\n({g['home_cover_p']*100:.0f}%)",
                    key=f"btn_{leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                    on_click=toggle_leg,
                    args=(leg,),
                )
            with r2c2:
                leg = legs["home_ml"]
                sel = leg["id"] in st.session_state.slip
                st.button(
                    f"{'✓ ' if sel else ''}{g['home']} ML {format_odds(g['home_ml'])}\n({g['model_home_win_p']*100:.0f}%)",
                    key=f"btn_{leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                    on_click=toggle_leg,
                    args=(leg,),
                )
            with r2c3:
                leg = legs["under"]
                sel = leg["id"] in st.session_state.slip
                st.button(
                    f"{'✓ ' if sel else ''}Under {g['vegas_total']:.1f}\n({g['under_p']*100:.0f}%)",
                    key=f"btn_{leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                    on_click=toggle_leg,
                    args=(leg,),
                )

            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

# =========================================================
# VIEW 2: PLAYER PROPS (ACTIVE STARTERS ONLY + INSTANT TAPS)
# =========================================================
elif active_view == "🎯 Props":
    if not games_list:
        st.info("No games available for this week.")
    else:
        matchup_names = [g["matchup"] for g in games_list]
        if "prop_game" not in st.session_state or st.session_state.prop_game not in matchup_names:
            st.session_state.prop_game = matchup_names[0]

        st.markdown("**1. Tap a Game**")
        sel_game = st.pills(
            "Game",
            options=matchup_names,
            default=st.session_state.prop_game,
            selection_mode="single",
            label_visibility="collapsed",
        )
        if sel_game is not None:
            st.session_state.prop_game = sel_game

        prop_cats = list(PROP_SPECS.keys())
        if "prop_cat" not in st.session_state:
            st.session_state.prop_cat = prop_cats[0]

        st.markdown("**2. Tap a Stat Category**")
        sel_cat = st.pills(
            "Category",
            options=prop_cats,
            default=st.session_state.prop_cat,
            selection_mode="single",
            label_visibility="collapsed",
        )
        if sel_cat is not None:
            st.session_state.prop_cat = sel_cat

        prop_rows = props_by_game.get(st.session_state.prop_game, {}).get(st.session_state.prop_cat, [])

        if not prop_rows:
            st.info("No active qualifying starters found for this category yet.")
        else:
            st.caption("Only active players & starting QB1s shown. Tapping Over/Under on the same player automatically swaps sides.")
            for pr in prop_rows[:10]:
                adj_color = "#00E676" if pr["mult_pct"] >= 0 else "#F87171"
                st.markdown(
                    f"""
                    <div class="sb-card" style="padding:10px 12px;">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <div>
                                <span style="font-weight:800; color:#F8FAFC; font-size:0.98rem;">{pr['player']}</span>
                                <span style="color:#94A3B8; font-size:0.80rem;"> ({pr['team']} {pr['role_tag']} vs {pr['opp']})</span>
                            </div>
                            <span style="color:{adj_color}; font-weight:700; font-size:0.78rem;">Matchup {pr['mult_pct']:+.1f}%</span>
                        </div>
                        <div style="font-size:0.82rem; color:#CBD5E1; margin-top:4px;">
                            Model Projection: <b style="color:#00E676;">{pr['proj']:.1f}</b>
                            &nbsp;•&nbsp; Last 4 Avg: <b>{pr['last4_avg']:.1f}</b>
                            &nbsp;•&nbsp; Est. Line: <b>{pr['est_line']}</b>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                pc1, pc2 = st.columns(2)
                with pc1:
                    leg = pr["over_leg"]
                    sel = leg["id"] in st.session_state.slip
                    st.button(
                        f"{'✓ ' if sel else ''}Over {pr['est_line']} ({pr['p_over']*100:.0f}%)",
                        key=f"btn_{leg['id']}",
                        type="primary" if sel else "secondary",
                        use_container_width=True,
                        on_click=toggle_leg,
                        args=(leg,),
                    )
                with pc2:
                    leg = pr["under_leg"]
                    sel = leg["id"] in st.session_state.slip
                    st.button(
                        f"{'✓ ' if sel else ''}Under {pr['est_line']} ({pr['p_under']*100:.0f}%)",
                        key=f"btn_{leg['id']}",
                        type="primary" if sel else "secondary",
                        use_container_width=True,
                        on_click=toggle_leg,
                        args=(leg,),
                    )

            st.divider()
            st.markdown("#### 🔍 Check a Specific FanDuel / DraftKings Prop Line")
            p_names = [p["player"] for p in prop_rows[:8]]
            if "chk_player" not in st.session_state or st.session_state.chk_player not in p_names:
                st.session_state.chk_player = p_names[0]
            picked_p = st.pills(
                "Pick Player",
                options=p_names,
                default=st.session_state.chk_player,
                selection_mode="single",
                label_visibility="collapsed",
            )
            if picked_p is not None:
                st.session_state.chk_player = picked_p

            pr_sel = next(p for p in prop_rows if p["player"] == st.session_state.chk_player)
            custom_line = st.number_input(
                f"Enter FanDuel/DraftKings line for {pr_sel['player']} ({st.session_state.prop_cat})",
                min_value=0.5,
                value=float(pr_sel["est_line"]),
                step=0.5,
            )
            z_c = (pr_sel["proj"] - custom_line) / pr_sel["std"]
            p_over_c = float(np.clip(norm_cdf(z_c), 0.08, 0.92))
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
                "id": f"custom_prop_{pr_sel['player_id']}_{st.session_state.prop_cat}_{custom_line}_{best_side}",
                "conflict_key": pr_sel["conflict_key"],
                "game": st.session_state.prop_game,
                "type_group": "prop",
                "market": st.session_state.prop_cat,
                "label": f"{pr_sel['player']} {best_side.title()} {custom_line} {st.session_state.prop_cat}",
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
# VIEW 3: 3 AUTO-GENERATED PARLAYS (ACTIVE PLAYERS ONLY)
# =========================================================
elif active_view == "⚡ Parlays":
    st.markdown("### ⚡ Auto-Generated Week Parlays")
    st.caption(f"Built exclusively from active rosters & verified starters ({bundle['filter_note']}). Tap any card to load it into your Bet Slip.")

    def render_parlay_card(title: str, subtitle: str, accent: str, legs: list[dict], btn_key: str):
        if not legs:
            st.warning(f"Not enough qualifying active legs to build {title} this week.")
            return
        comb_prob = float(np.prod([l["model_prob"] for l in legs]))
        comb_dec = float(np.prod([american_to_decimal(l["book_odds"]) for l in legs]))
        est_book_odds = decimal_to_american(comb_dec)
        model_fair_odds = prob_to_american(comb_prob)
        book_imp_prob = (1.0 / comb_dec) * 100
        payout_10 = 10.0 * comb_dec

        leg_html = ""
        for l in legs:
            leg_html += (
                f"<div style='padding:6px 0; border-bottom:1px solid #1E293B; display:flex; justify-content:space-between; gap:8px;'>"
                f"<div><b style='color:#F8FAFC;'>{l['label']}</b><br/><span style='font-size:0.76rem; color:#94A3B8;'>{l['game']} • {l['detail']}</span></div>"
                f"<div style='text-align:right; white-space:nowrap;'><span style='color:{accent}; font-weight:800;'>{format_odds(l['book_odds'])}</span><br/>"
                f"<span style='font-size:0.74rem; color:#CBD5E1;'>{l['model_prob']*100:.0f}%</span></div></div>"
            )

        st.markdown(
            f"""
            <div class="sb-card" style="border-left: 5px solid {accent};">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                    <div>
                        <div style="font-size:1.08rem; font-weight:800; color:#FFFFFF;">{title}</div>
                        <div style="font-size:0.78rem; color:#94A3B8;">{subtitle} • {len(legs)} Legs</div>
                    </div>
                    <div style="text-align:right;">
                        <div style="font-size:1.25rem; font-weight:900; color:{accent};">{format_odds(est_book_odds)}</div>
                        <div style="font-size:0.74rem; color:#CBD5E1;">$10 wins <b>${payout_10:,.2f}</b></div>
                    </div>
                </div>
                <div style="display:flex; gap:12px; margin:10px 0 8px 0; background:#0F1722; padding:8px 10px; border-radius:10px; font-size:0.80rem;">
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

    render_parlay_card(
        "🛡️ Conservative Parlay",
        "Target: +100 to +300 • Safest high-probability legs",
        "#00E676",
        parlays["conservative"],
        "load_cons",
    )
    render_parlay_card(
        "⚖️ Middle Ground Parlay",
        "Target: +301 to +1,000 • Balanced value & upside",
        "#38BDF8",
        parlays["balanced"],
        "load_mid",
    )

    st.markdown("**🚀 Juiced Longshot Size**")
    sel_js = st.pills(
        "Juiced Legs",
        options=["6 Legs", "8 Legs", "10 Legs", "MAX SLATE"],
        default=st.session_state.juiced_size,
        selection_mode="single",
        label_visibility="collapsed",
    )
    if sel_js is not None:
        st.session_state.juiced_size = sel_js

    render_parlay_card(
        "🚀 Juiced Longshot Parlay",
        "Target: +1,000+ • Max-upside positive-edge lotto",
        "#F59E0B",
        parlays["juiced"][st.session_state.juiced_size],
        "load_juice",
    )

# =========================================================
# VIEW 4: BET SLIP & FANDUEL / DRAFTKINGS ODDS COMPARATOR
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
                    Tap any Spread, Moneyline, Total, or Player Prop—or load one of the 3 Auto-Parlays—to compare against FanDuel and DraftKings.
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
            lc1, lc2 = st.columns([4.5, 1])
            with lc1:
                st.markdown(
                    f"""
                    <div class="sb-card" style="padding:9px 12px; margin-bottom:4px;">
                        <div style="font-weight:800; color:#F8FAFC;">{leg['label']}</div>
                        <div style="font-size:0.78rem; color:#94A3B8;">{leg['game']} • {leg['detail']} • Model: <b style="color:#00E676;">{leg['model_prob']*100:.0f}%</b></div>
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
            f"Plain English: Based on `nflfastR` EPA, this parlay should hit about **{comb_prob*100:.1f}%** of the time. "
            f"Any sportsbook offering **better than {format_odds(model_fair_odds)}** is giving you a positive mathematical edge (+EV)."
        )

        st.divider()
        st.markdown("#### 🆚 Compare Against FanDuel & DraftKings")
        stake_choice = st.pills(
            "Bet Amount",
            options=["$5", "$10", "$25", "$50", "$100"],
            default="$10",
            selection_mode="single",
        )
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
