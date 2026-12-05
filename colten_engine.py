import json
import math
import urllib.request
from datetime import datetime, timedelta
import streamlit as st
import nflreadpy as nfl
import pandas as pd
import numpy as np

# =========================================================
# 1. CANONICAL COLTEN MODEL CONSTANTS & DEFAULT WEIGHTS
# =========================================================
SEASON = 2026
SPREAD_SD = 13.45
TOTAL_SD = 13.50

# Frozen canonical baseline — Reset button always restores this exact dict
DEFAULT_WEIGHTS = {
    "recent_form": 0.40,      # Blend weight on last 4 weeks (vs full season)
    "epa_vs_success": 0.65,   # 65% Opponent-Adjusted EPA / 35% Success Rate
    "weather_scale": 1.00,    # Outdoor rain/snow/wind/cold impact multiplier
    "turnover_reg": 1.00,     # Turnover luck regression multiplier
    "rest_factor": 1.00,      # Rest / bye / short-week fatigue multiplier
    "redzone_factor": 1.00,   # Red-zone TD efficiency multiplier
    "trench_factor": 1.00,    # OL pass-pro vs DL pressure rate multiplier
    "special_teams": 1.00,    # Special teams & field position EPA multiplier
    "ref_factor": 1.00,       # Officiating crew scoring & DPI lean multiplier
    "ngs_opp_props": 1.00,    # Next Gen Stats + Expected Yds + Snap trend multiplier
    "game_script": 1.00,      # Implied spread pass/run game-script prop shift
}

WEIGHT_KEYS = tuple(DEFAULT_WEIGHTS.keys())

def weights_to_tuple(weights: dict) -> tuple:
    return tuple(round(float(weights.get(k, DEFAULT_WEIGHTS[k])), 3) for k in WEIGHT_KEYS)

def tuple_to_weights(w_tuple: tuple) -> dict:
    return {k: float(v) for k, v in zip(WEIGHT_KEYS, w_tuple)}

# (lat, lon, is_enclosed_dome, is_grass_surface)
STADIUMS_2026 = {
    "ARI": (33.5276, -112.2626, True,  True),
    "ATL": (33.7554, -84.4010,  True,  False),
    "BAL": (39.2780, -76.6227,  False, True),
    "BUF": (42.7738, -78.7870,  False, True),   # New Highmark Stadium (2026, open-air grass)
    "CAR": (35.2258, -80.8528,  False, False),
    "CHI": (41.8623, -87.6167,  False, True),
    "CIN": (39.0954, -84.5161,  False, False),
    "CLE": (41.5061, -81.6995,  False, True),
    "DAL": (32.7473, -97.0945,  True,  False),
    "DEN": (39.7439, -105.0201, False, True),
    "DET": (42.3400, -83.0456,  True,  False),
    "GB":  (44.5013, -88.0622,  False, True),
    "HOU": (29.6847, -95.4107,  True,  False),
    "IND": (39.7601, -86.1639,  True,  False),
    "JAX": (30.3239, -81.6373,  False, True),
    "JAC": (30.3239, -81.6373,  False, True),
    "KC":  (39.0489, -94.4839,  False, True),
    "LA":  (33.9535, -118.3392, True,  False),
    "LAR": (33.9535, -118.3392, True,  False),
    "LAC": (33.9535, -118.3392, True,  False),
    "LV":  (36.0909, -115.1833, True,  True),
    "MIA": (25.9580, -80.2389,  False, True),
    "MIN": (44.9736, -93.2575,  True,  False),
    "NE":  (42.0909, -71.2643,  False, False),
    "NO":  (29.9511, -90.0812,  True,  False),
    "NYG": (40.8135, -74.0745,  False, False),
    "NYJ": (40.8135, -74.0745,  False, False),
    "PHI": (39.9008, -75.1675,  False, True),
    "PIT": (40.4468, -80.0158,  False, True),
    "SEA": (47.5952, -122.3316, False, False),
    "SF":  (37.4030, -121.9700, False, True),
    "TB":  (27.9759, -82.5033,  False, True),
    "TEN": (36.1665, -86.7713,  False, False),
    "WAS": (38.9076, -76.8645,  False, True),
    "WSH": (38.9076, -76.8645,  False, True),
}

STANDARD_PROP_SPECS = {
    "Pass Yds":    ("QB",       "passing_yards",         "pass", 110.0, "norm"),
    "Pass TDs":    ("QB",       "passing_tds",           "pass", 0.50,  "poisson_15"),
    "Pass + Rush": ("QB",       "pass_rush_yards",       "pass", 125.0, "norm"),
    "Completions": ("QB",       "completions",           "pass", 11.0,  "norm"),
    "Pass Att":    ("QB",       "attempts",              "pass", 17.0,  "norm"),
    "INTs":        ("QB",       "passing_interceptions", "pass", 0.25,  "poisson_05"),
    "Rush Yds":    ("RB/QB",    "rushing_yards",         "rush", 24.0,  "norm"),
    "Carries":     ("RB",       "carries",               "rush", 6.5,   "norm"),
    "Rec Yds":     ("WR/TE/RB", "receiving_yards",       "pass", 24.0,  "norm"),
    "Receptions":  ("WR/TE/RB", "receptions",            "pass", 2.2,   "norm"),
    "Rush + Rec":  ("RB/WR/TE", "rush_rec_yards",        "all",  38.0,  "norm"),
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

# =========================================================
# 2. MATH & ODDS HELPERS
# =========================================================
def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def poisson_ge_1(lam: float) -> float:
    return 1.0 - math.exp(-max(lam, 0.0))

def poisson_ge_2(lam: float) -> float:
    lam = max(lam, 0.0)
    return 1.0 - (1.0 + lam) * math.exp(-lam)

def poisson_ge_k(lam: float, k: int) -> float:
    if k <= 0:
        return 1.0
    lam = max(float(lam), 0.0)
    cdf = sum((math.exp(-lam) * (lam ** i)) / math.factorial(i) for i in range(k))
    return float(np.clip(1.0 - cdf, 0.02, 0.96))

def prop_slider_bounds(meta: dict, cur_line: float) -> tuple[float, float, float]:
    dist = meta.get("dist_type", "norm")
    base = float(meta.get("est_line", cur_line))
    plabel = meta.get("prop_label", "")
    if dist == "poisson_05":
        lo, hi = 0.5, 3.5
    elif dist == "poisson_15":
        lo, hi = 0.5, 4.5
    elif plabel == "Receptions":
        lo, hi = 0.5, max(12.5, math.ceil(base * 2.0) + 0.5)
    elif plabel in ("Carries", "Completions", "Pass Att"):
        span = max(8.0, round(base * 0.50))
        lo = max(0.5, math.floor(base - span) + 0.5)
        hi = math.ceil(base + span) + 0.5
    else:
        span = max(25.0, round(base * 0.55))
        lo = max(0.5, math.floor(base - span) + 0.5)
        hi = math.ceil(base + span) + 0.5
    lo = min(lo, float(cur_line))
    hi = max(hi, float(cur_line))
    if hi <= lo:
        hi = lo + 5.0
    return float(lo), float(hi), 0.5

def reprice_prop_pair(meta: dict, line: float) -> tuple[float, float, int, int]:
    """Recalculates (p_over, p_under, over_odds, under_odds) for any DK/FD line."""
    line = float(line)
    proj = float(meta["proj"])
    season_avg = float(meta["season_avg"])
    std_val = max(float(meta["std"]), 0.75)
    dist = meta.get("dist_type", "norm")
    est_line = float(meta.get("est_line", line))

    if dist in ("poisson_15", "poisson_05"):
        k = int(math.floor(line)) + 1
        p_over = float(np.clip(poisson_ge_k(proj, k), 0.04, 0.95))
        p_under = 1.0 - p_over
        mkt_over = float(np.clip(poisson_ge_k(season_avg, k), 0.05, 0.94))
        over_odds = vigged_odds_from_prob(mkt_over, vig=0.06)
        under_odds = vigged_odds_from_prob(1.0 - mkt_over, vig=0.06)
    else:
        p_over = float(np.clip(norm_cdf((proj - line) / std_val), 0.05, 0.95))
        p_under = 1.0 - p_over
        # Treat lines near the player's normal range as standard -115 main lines; price far alt lines dynamically
        if abs(line - est_line) <= max(std_val * 0.45, 2.0):
            over_odds, under_odds = -115, -115
        else:
            mkt_over = float(np.clip(norm_cdf((season_avg - line) / std_val), 0.07, 0.93))
            over_odds = vigged_odds_from_prob(mkt_over, vig=0.06)
            under_odds = vigged_odds_from_prob(1.0 - mkt_over, vig=0.06)
    return p_over, p_under, int(over_odds), int(under_odds)

def reprice_prop_leg(leg: dict, new_line: float) -> dict:
    """Returns an updated copy of a prop leg repriced to an exact DK/FD line."""
    meta = leg.get("prop_meta")
    if not meta:
        return leg
    line = float(new_line)
    p_over, p_under, over_odds, under_odds = reprice_prop_pair(meta, line)
    is_over = (leg.get("side", "over") == "over")
    prob = p_over if is_over else p_under
    odds = over_odds if is_over else under_odds
    side_word = "Over" if is_over else "Under"
    prefix = "1st Drive " if meta.get("is_1st_drive") else ""
    plabel = meta["prop_label"]

    out = dict(leg)
    out["line"] = line
    out["model_prob"] = prob
    out["book_odds"] = odds
    out["ev"] = prob * american_to_decimal(odds) - 1.0
    out["label"] = f"{meta['player']} {prefix}{side_word} {line} {plabel}"
    out["detail"] = f"Colten proj {meta['proj']:.1f} ({prob*100:.0f}% {side_word})"
    return out

_ESPN_ODDS_CACHE: dict[int, tuple[float, dict]] = {}
_ESPN_TO_NFL = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX"}

def fetch_espn_live_game_odds(week: int) -> dict:
    """Free live DraftKings/ESPN spread, total & moneyline overlay from ESPN public scoreboard JSON."""
    now_ts = time.time()
    cached = _ESPN_ODDS_CACHE.get(int(week))
    if cached and (now_ts - cached[0]) < 900 and cached[1]:
        return cached[1]

    url = f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=2&week={int(week)}"
    data, _ = _http_get_json(url, timeout=6.5)
    if not isinstance(data, dict):
        return {}

    out: dict[str, dict] = {}
    for ev in data.get("events", []):
        comps = ev.get("competitions") or []
        if not comps:
            continue
        comp = comps[0]
        home = away = ""
        for c in comp.get("competitors", []):
            ab = str((c.get("team") or {}).get("abbreviation", "")).upper()
            ab = _ESPN_TO_NFL.get(ab, ab)
            if c.get("homeAway") == "home":
                home = ab
            elif c.get("homeAway") == "away":
                away = ab
        if not (home and away):
            continue

        odds_list = comp.get("odds") or []
        if not odds_list:
            continue
        o = odds_list[0]
        rec: dict = {"provider": str((o.get("provider") or {}).get("name", "Sportsbook"))}
        if o.get("overUnder") is not None:
            try:
                rec["total_line"] = float(o["overUnder"])
            except Exception:
                pass
        if o.get("spread") is not None:
            try:
                sp_mag = abs(float(o["spread"]))
                h_fav = (o.get("homeTeamOdds") or {}).get("favorite")
                a_fav = (o.get("awayTeamOdds") or {}).get("favorite")
                if h_fav is True:
                    rec["spread_line"] = sp_mag
                elif a_fav is True:
                    rec["spread_line"] = -sp_mag
                else:
                    # ESPN default: negative spread means home favored -> flip sign to nflreadpy convention
                    rec["spread_line"] = -float(o["spread"])
            except Exception:
                pass
        h_ml = (o.get("homeTeamOdds") or {}).get("moneyLine")
        a_ml = (o.get("awayTeamOdds") or {}).get("moneyLine")
        if h_ml is not None and a_ml is not None:
            try:
                rec["home_moneyline"] = int(h_ml)
                rec["away_moneyline"] = int(a_ml)
            except Exception:
                pass
        if len(rec) > 1:
            out[f"{away} @ {home}"] = rec

    if out:
        _ESPN_ODDS_CACHE[int(week)] = (now_ts, out)
    return out
    
_ESPN_INJ_CACHE: tuple[float, dict] = (0.0, {})

_ESPN_TEAM_NAME_TO_ABBR = {
    "arizona cardinals": "ARI", "atlanta falcons": "ATL", "baltimore ravens": "BAL",
    "buffalo bills": "BUF", "carolina panthers": "CAR", "chicago bears": "CHI",
    "cincinnati bengals": "CIN", "cleveland browns": "CLE", "dallas cowboys": "DAL",
    "denver broncos": "DEN", "detroit lions": "DET", "green bay packers": "GB",
    "houston texans": "HOU", "indianapolis colts": "IND", "jacksonville jaguars": "JAX",
    "kansas city chiefs": "KC", "las vegas raiders": "LV", "los angeles chargers": "LAC",
    "los angeles rams": "LA", "miami dolphins": "MIA", "minnesota vikings": "MIN",
    "new england patriots": "NE", "new orleans saints": "NO", "new york giants": "NYG",
    "new york jets": "NYJ", "philadelphia eagles": "PHI", "pittsburgh steelers": "PIT",
    "san francisco 49ers": "SF", "seattle seahawks": "SEA", "tampa bay buccaneers": "TB",
    "tennessee titans": "TEN", "washington commanders": "WAS",
}

_FALLBACK_STARTER_STATS = {
    "QB": {"passing_yards": 212.0, "passing_tds": 1.25, "completions": 19.5, "attempts": 31.5, "rushing_yards": 18.0, "carries": 3.5, "rushing_tds": 0.15},
    "RB": {"rushing_yards": 58.0, "carries": 14.0, "rushing_tds": 0.45, "receptions": 2.4, "receiving_yards": 18.0, "targets": 3.2, "receiving_tds": 0.08},
    "WR": {"receptions": 4.2, "receiving_yards": 54.0, "targets": 6.6, "receiving_tds": 0.32, "rushing_yards": 2.0, "carries": 0.2},
    "TE": {"receptions": 3.5, "receiving_yards": 38.0, "targets": 5.0, "receiving_tds": 0.28},
}


def _norm_player_name(name: str) -> str:
    s = re.sub(r"[^a-z0-9\s]", "", str(name or "").lower())
    parts = [p for p in s.split() if p not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(parts)


def fetch_espn_live_injuries() -> dict:
    """Free live NFL Out/IR/Doubtful injury feed from ESPN public Site API (no key required)."""
    global _ESPN_INJ_CACHE
    now_ts = time.time()
    if _ESPN_INJ_CACHE[1] and (now_ts - _ESPN_INJ_CACHE[0]) < 900:
        return _ESPN_INJ_CACHE[1]

    url = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries"
    data, _ = _http_get_json(url, timeout=7.5)
    if not isinstance(data, dict):
        return {}

    out_statuses = ("out", "injured reserve", "doubtful", "suspended", "pup", "nfi", "inactive")
    by_team: dict[str, dict[str, str]] = {}

    for grp in data.get("injuries", []):
        tm_obj = grp.get("team") or {}
        ab = str(tm_obj.get("abbreviation", "")).upper()
        if not ab:
            disp = str(grp.get("displayName") or tm_obj.get("displayName") or "").strip().lower()
            ab = _ESPN_TEAM_NAME_TO_ABBR.get(disp, "")
        ab = _ESPN_TO_NFL.get(ab, ab)
        if not ab:
            continue

        for inj in grp.get("injuries", []):
            status = str(inj.get("status", "")).strip()
            st_low = status.lower()
            if not any(tag in st_low for tag in out_statuses):
                continue
            ath = inj.get("athlete") or {}
            pname = str(ath.get("displayName") or ath.get("fullName") or "").strip()
            norm = _norm_player_name(pname)
            if norm:
                by_team.setdefault(ab, {})[norm] = status

    if by_team:
        _ESPN_INJ_CACHE = (now_ts, by_team)
    return by_team


def build_team_rosters_lookup(rosters_df: pd.DataFrame, players_df: pd.DataFrame) -> dict:
    """Builds {team: [ {pid, player, pos, jersey, headshot}, ... ]} for QB/RB/WR/TE swap pickers."""
    out: dict[str, dict[str, dict]] = {}
    valid_pos = {"QB", "RB", "WR", "TE"}

    if rosters_df is not None and not rosters_df.empty:
        pid_c = pick_col(rosters_df, ["gsis_id", "player_id"])
        nm_c = pick_col(rosters_df, ["full_name", "player_name", "football_name"])
        tm_c = pick_col(rosters_df, ["team", "recent_team"])
        pos_c = pick_col(rosters_df, ["position", "depth_chart_position"])
        j_c = pick_col(rosters_df, ["jersey_number"])
        hs_c = pick_col(rosters_df, ["headshot_url"])
        if pid_c and nm_c and tm_c and pos_c:
            for _, r in rosters_df.iterrows():
                pos = str(r.get(pos_c, "")).upper().strip()
                if pos not in valid_pos:
                    continue
                pid = str(r.get(pid_c, "")).strip()
                tm = _ESPN_TO_NFL.get(str(r.get(tm_c, "")).upper().strip(), str(r.get(tm_c, "")).upper().strip())
                nm = str(r.get(nm_c, "")).strip()
                if not (pid and tm and nm and pid != "nan"):
                    continue
                out.setdefault(tm, {})[pid] = {
                    "pid": pid,
                    "player": nm,
                    "pos": pos,
                    "jersey": str(r.get(j_c, "")).split(".")[0] if j_c and pd.notna(r.get(j_c)) else "",
                    "headshot": str(r.get(hs_c, "")) if hs_c and pd.notna(r.get(hs_c)) else "",
                }

    # Ensure anyone with 2026 game stats is also present
    if players_df is not None and not players_df.empty:
        pid_c = pick_col(players_df, ["player_id", "gsis_id"])
        nm_c = pick_col(players_df, ["player_display_name", "player_name"])
        tm_c = pick_col(players_df, ["recent_team", "team"])
        pos_c = pick_col(players_df, ["position"])
        if pid_c and nm_c and tm_c and pos_c:
            for _, r in players_df.drop_duplicates(subset=[pid_c], keep="last").iterrows():
                pos = str(r.get(pos_c, "")).upper().strip()
                if pos not in valid_pos:
                    continue
                pid = str(r.get(pid_c, "")).strip()
                tm = _ESPN_TO_NFL.get(str(r.get(tm_c, "")).upper().strip(), str(r.get(tm_c, "")).upper().strip())
                nm = str(r.get(nm_c, "")).strip()
                if pid and tm and nm and pid not in out.get(tm, {}):
                    out.setdefault(tm, {})[pid] = {
                        "pid": pid, "player": nm, "pos": pos, "jersey": "", "headshot": "",
                    }

    pos_ord = {"QB": 0, "RB": 1, "WR": 2, "TE": 3}
    return {
        tm: sorted(pmap.values(), key=lambda x: (pos_ord.get(x["pos"], 9), x["player"]))
        for tm, pmap in out.items()
    }


def apply_live_injuries_and_swaps(
    players_df: pd.DataFrame,
    rosters_df: pd.DataFrame,
    depth_df: pd.DataFrame,
    ruled_out_ids: set,
    qb1_by_team: dict,
    active_team_map: dict,
    swaps_tuple: tuple,
    selected_week: int,
) -> tuple[pd.DataFrame, dict, set, list[dict], dict, dict]:
    """
    1. Applies free live ESPN Out/IR/Doubtful injuries.
    2. Auto-promotes healthy QB2 if a team's QB1 is ruled out.
    3. Applies manual user swaps (QB/RB/WR/TE) and synthesizes starter-scaled baseline rows
       for backups with < 2 games played in 2026 (e.g., Spencer Rattler).
    """
    ruled_out = set(ruled_out_ids or set())
    qb1_map = dict(qb1_by_team or {})
    team_rosters = build_team_rosters_lookup(rosters_df, players_df)
    espn_inj = fetch_espn_live_injuries()
    swap_notes: list[dict] = []

    # Fast lookup: (team, pid) -> info AND (team, norm_name) -> pid
    by_tm_pid: dict[tuple[str, str], dict] = {}
    by_tm_name: dict[tuple[str, str], str] = {}
    for tm, plist in team_rosters.items():
        for p in plist:
            by_tm_pid[(tm, p["pid"])] = p
            by_tm_name[(tm, _norm_player_name(p["player"]))] = p["pid"]

    # 1. Mark ESPN Out/Doubtful/IR players as ruled out
    for tm, name_map in espn_inj.items():
        for norm_nm in name_map:
            pid = by_tm_name.get((tm, norm_nm))
            if pid:
                ruled_out.add(pid)

    # 2. Collect all swaps (manual first so they always take precedence)
    applied_pairs: list[tuple[str, str, str, float, str]] = []
    manual_teams_qb = set()
    for item in (swaps_tuple or ()):
        if len(item) >= 4:
            tm, out_pid, in_pid, scale = str(item[0]), str(item[1]), str(item[2]), float(item[3])
            applied_pairs.append((tm, out_pid, in_pid, scale, "Manual Swap"))
            in_meta = by_tm_pid.get((tm, in_pid), {})
            if in_meta.get("pos") == "QB" or qb1_map.get(tm) == out_pid:
                manual_teams_qb.add(tm)

    # 3. Auto-promote healthy QB2 when QB1 is ruled out (e.g., Tyler Shough -> Spencer Rattler)
    for tm, cur_qb1 in list(qb1_map.items()):
        if tm in manual_teams_qb or cur_qb1 not in ruled_out:
            continue
        # Look for next healthy QB on depth chart, then active roster
        cand_qb2 = None
        if depth_df is not None and not depth_df.empty:
            tm_c = pick_col(depth_df, ["club_code", "team"])
            pos_c = pick_col(depth_df, ["depth_position", "position"])
            pid_c = pick_col(depth_df, ["gsis_id", "player_id"])
            rk_c = pick_col(depth_df, ["depth_team", "pos_rank"])
            if tm_c and pos_c and pid_c:
                sub = depth_df[
                    (depth_df[tm_c].astype(str).str.upper() == tm)
                    & (depth_df[pos_c].astype(str).str.upper() == "QB")
                ].copy()
                if rk_c and not sub.empty:
                    sub["_rk"] = pd.to_numeric(sub[rk_c], errors="coerce").fillna(99)
                    sub = sub.sort_values("_rk")
                for pid_val in sub[pid_c].dropna().astype(str):
                    if pid_val != cur_qb1 and pid_val not in ruled_out:
                        cand_qb2 = pid_val
                        break
        if not cand_qb2:
            for p in team_rosters.get(tm, []):
                if p["pos"] == "QB" and p["pid"] != cur_qb1 and p["pid"] not in ruled_out:
                    cand_qb2 = p["pid"]
                    break
        if cand_qb2:
            applied_pairs.append((tm, cur_qb1, cand_qb2, 0.88, "Auto ESPN Injury"))

    # 4. Execute swaps & synthesize starter-scaled rows for low-sample backups
    p_df = players_df.copy() if players_df is not None and not players_df.empty else pd.DataFrame()
    pid_col = pick_col(p_df, ["player_id", "gsis_id"]) if not p_df.empty else None
    nm_col = pick_col(p_df, ["player_display_name", "player_name"]) if not p_df.empty else None
    tm_col = pick_col(p_df, ["recent_team", "team"]) if not p_df.empty else None
    pos_col = pick_col(p_df, ["position"]) if not p_df.empty else None
    wk_col = pick_col(p_df, ["week"]) if not p_df.empty else None

    synth_frames: list[pd.DataFrame] = []
    skip_scale = {"season", "week", "jersey_number"}

    for tm, out_pid, in_pid, scale, source in applied_pairs:
        if out_pid:
            ruled_out.add(out_pid)
        ruled_out.discard(in_pid)
        active_team_map[in_pid] = tm

        in_info = by_tm_pid.get((tm, in_pid), {"pid": in_pid, "player": in_pid, "pos": "QB"})
        out_info = by_tm_pid.get((tm, out_pid), {"pid": out_pid, "player": out_pid or "Starter", "pos": in_info["pos"]})
        if in_info["pos"] == "QB" or qb1_map.get(tm) == out_pid:
            qb1_map[tm] = in_pid

        used_synth = False
        if not p_df.empty and pid_col:
            prior_mask = (p_df[pid_col].astype(str) == in_pid)
            if wk_col:
                prior_mask = prior_mask & (pd.to_numeric(p_df[wk_col], errors="coerce") < selected_week)
            n_games = int(prior_mask.sum())

            if n_games < 2:
                used_synth = True
                # Prefer cloning the replaced starter's recent rows scaled by role_scale
                template = pd.DataFrame()
                if out_pid:
                    out_mask = (p_df[pid_col].astype(str) == out_pid)
                    if wk_col:
                        out_mask = out_mask & (pd.to_numeric(p_df[wk_col], errors="coerce") < selected_week)
                    template = p_df[out_mask].tail(4).copy()

                if not template.empty:
                    num_cols = [c for c in template.select_dtypes(include=["number"]).columns if c not in skip_scale]
                    for c in num_cols:
                        template[c] = (pd.to_numeric(template[c], errors="coerce").fillna(0.0) * scale).astype("float32")
                    template[pid_col] = in_pid
                    if nm_col:
                        template[nm_col] = in_info["player"]
                    if "player_name" in template.columns:
                        template["player_name"] = in_info["player"]
                    if tm_col:
                        template[tm_col] = tm
                    if pos_col:
                        template[pos_col] = in_info["pos"]
                    synth_frames.append(template)
                else:
                    # Fallback league starter baseline if replaced player also had 0 rows
                    base_stats = _FALLBACK_STARTER_STATS.get(in_info["pos"], _FALLBACK_STARTER_STATS["WR"])
                    w1 = max(1, selected_week - 2)
                    w2 = max(1, selected_week - 1)
                    rows = []
                    for wk_v in (w1, w2):
                        row = {c: np.nan for c in p_df.columns}
                        row[pid_col] = in_pid
                        if nm_col:
                            row[nm_col] = in_info["player"]
                        if "player_name" in p_df.columns:
                            row["player_name"] = in_info["player"]
                        if tm_col:
                            row[tm_col] = tm
                        if pos_col:
                            row[pos_col] = in_info["pos"]
                        if wk_col:
                            row[wk_col] = wk_v
                        if "season_type" in p_df.columns:
                            row["season_type"] = "REG"
                        for k_stat, v_stat in base_stats.items():
                            if k_stat in p_df.columns:
                                row[k_stat] = float(v_stat * scale)
                        rows.append(row)
                    synth_frames.append(pd.DataFrame(rows))

        swap_notes.append({
            "team": tm,
            "pos": in_info["pos"],
            "out_pid": out_pid,
            "out_name": out_info["player"],
            "in_pid": in_pid,
            "in_name": in_info["player"],
            "scale": scale,
            "source": source,
            "synthesized": used_synth,
        })

    if synth_frames and not p_df.empty:
        p_df = pd.concat([p_df] + synth_frames, ignore_index=True)

    return p_df, qb1_map, ruled_out, swap_notes, team_rosters, espn_inj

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

def norm_name(s: str) -> str:
    return "".join(ch for ch in str(s).lower() if ch.isalnum())

def _disable_nflreadpy_mem_cache():
    try:
        from nflreadpy.config import update_config
        update_config(cache_mode="off", verbose=False)
    except Exception:
        pass
    try:
        nfl.clear_cache()
    except Exception:
        pass

def load_pbp_low_ram(season: int, keep_cols: list[str]) -> pd.DataFrame:
    """Downloads PBP parquet to disk and reads ONLY the needed columns via PyArrow."""
    import gc
    import os
    import pyarrow.parquet as pq

    _disable_nflreadpy_mem_cache()
    tmp_path = f"/tmp/pbp_{season}.parquet"
    url = f"https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ColtenNFLModel/2.0"})
        with urllib.request.urlopen(req, timeout=25) as resp, open(tmp_path, "wb") as f:
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
        schema_cols = set(pq.read_schema(tmp_path).names)
        valid_cols = [c for c in keep_cols if c in schema_cols]
        table = pq.read_table(tmp_path, columns=valid_cols)
        df = table.to_pandas()
        del table
        if "season_type" in df.columns:
            df = df[df["season_type"] == "REG"].copy()
        f64 = df.select_dtypes(include=["float64"]).columns
        if len(f64) > 0:
            df[f64] = df[f64].astype("float32")
        return df
    except Exception:
        return safe_load_df(nfl.load_pbp, season, keep_cols=keep_cols, reg_only=True)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except Exception:
                pass
        gc.collect()
        
_FEED_ERRORS: dict[str, str] = {}
_FN_TO_FEED_KEY = {
    ("load_pbp", ""): "pbp",
    ("load_schedules", ""): "sched",
    ("load_player_stats", ""): "players",
    ("load_teams", ""): "teams",
    ("load_rosters_weekly", ""): "rosters",
    ("load_rosters", ""): "rosters",
    ("load_depth_charts", ""): "depth",
    ("load_injuries", ""): "injuries",
    ("load_snap_counts", ""): "snaps",
    ("load_nextgen_stats", "passing"): "ngs_pass",
    ("load_nextgen_stats", "receiving"): "ngs_rec",
    ("load_nextgen_stats", "rushing"): "ngs_rush",
    ("load_pfr_advstats", "pass"): "pfr_pass",
    ("load_pfr_advstats", "def"): "pfr_def",
    ("load_officials", ""): "officials",
    ("load_ff_opportunity", ""): "ff_opp",
}
def safe_load_df(
    fn,
    *args,
    keep_cols: list[str] | None = None,
    reg_only: bool = False,
    latest_col: list[str] | None = None,
    latest_group_col: list[str] | None = None,
    **kwargs,
) -> pd.DataFrame:
    import gc
    _disable_nflreadpy_mem_cache()
    try:
        res = fn(*args, **kwargs)
        is_polars = hasattr(res, "select") and hasattr(res, "to_pandas")
        if is_polars:
            if keep_cols:
                present = [c for c in keep_cols if c in res.columns]
                if present:
                    res = res.select(present)
            try:
                import polars as pl
                if reg_only and "season_type" in res.columns:
                    res = res.filter(pl.col("season_type") == "REG")
                if latest_col:
                    lc = next((c for c in latest_col if c in res.columns), None)
                    if lc and res[lc].null_count() < res.height:
                        gc_col = next((c for c in (latest_group_col or []) if c in res.columns), None)
                        if gc_col:
                            res = res.filter(pl.col(lc) == pl.col(lc).max().over(gc_col))
                        else:
                            res = res.filter(pl.col(lc) == pl.col(lc).max())
            except Exception:
                pass
            df = res.to_pandas()
            del res
        else:
            df = pd.DataFrame(res)
            if keep_cols:
                present = [c for c in keep_cols if c in df.columns]
                if present:
                    df = df[present].copy()

        f64_cols = df.select_dtypes(include=["float64"]).columns
        if len(f64_cols) > 0:
            df[f64_cols] = df[f64_cols].astype("float32")
        try:
            nfl.clear_cache()
        except Exception:
            pass
        gc.collect()
        return df
    except Exception as e:
        fk = _FN_TO_FEED_KEY.get((getattr(fn, "__name__", ""), str(kwargs.get("stat_type", ""))))
        if fk:
            _FEED_ERRORS[fk] = str(e)[:90]
        try:
            nfl.clear_cache()
        except Exception:
            pass
        gc.collect()
        return pd.DataFrame()

# =========================================================
# 3. LIVE WEATHER ENGINE (OPEN-METEO FREE FORECAST)
# =========================================================
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timezone

_NWS_POINTS_CACHE: dict[tuple[float, float], str] = {}
_WX_TTL_CACHE: dict[tuple, tuple[float, dict]] = {}
_LAST_WX_NOTE: str = ""

def interpret_weather_impact(
    is_enclosed: bool,
    temp_f,
    wind_mph,
    precip_prob: float,
    precip_mm: float,
    snow_cm: float,
    wcode: int,
    source: str,
    weather_scale: float = 1.0,
) -> dict:
    if is_enclosed:
        return {
            "is_enclosed": True, "is_bad": False, "icon": "🏟️",
            "label": "Dome / Closed Roof (Controlled)",
            "temp": 70.0, "wind": 0.0, "precip_prob": 0.0,
            "total_adj": 0.0, "pass_mult": 1.0, "rush_mult": 1.0,
            "run_spread_weight": 0.0, "source": "Dome",
        }

    missing_both = (temp_f is None or pd.isna(temp_f)) and (wind_mph is None or pd.isna(wind_mph))
    if missing_both:
        return {
            "is_enclosed": False, "is_bad": False, "icon": "⏳",
            "label": "Outdoor • Forecast Pending (Tap 🔄)",
            "temp": 58.0, "wind": 6.0, "precip_prob": 0.0,
            "total_adj": 0.0, "pass_mult": 1.0, "rush_mult": 1.0,
            "run_spread_weight": 0.0, "source": "Pending",
        }

    t = float(temp_f) if temp_f is not None and not pd.isna(temp_f) else 55.0
    w = float(wind_mph) if wind_mph is not None and not pd.isna(wind_mph) else 6.0
    pp = float(precip_prob or 0.0)
    pm = float(precip_mm or 0.0)
    sc = float(snow_cm or 0.0)

    is_snow = (sc > 0.05) or (wcode in (71, 73, 75, 77, 85, 86)) or (t <= 33.0 and (pp >= 40 or pm > 0.1))
    is_storm = wcode in (95, 96, 99)
    is_rain = (not is_snow) and (pm >= 0.15 or pp >= 40.0 or wcode in (51, 53, 55, 61, 63, 65, 80, 81, 82))

    raw_tot = 0.0
    raw_pass_drop = 0.0
    raw_rush_boost = 0.0

    # Wind impact (starts at 10 mph)
    if w > 10.0:
        excess = w - 10.0
        raw_tot -= min(5.8, 0.22 * excess)
        raw_pass_drop += min(0.18, 0.012 * excess)
        raw_rush_boost += min(0.08, 0.005 * excess)

    # Precipitation impact (Storm / Snow / Rain)
    if is_storm:
        raw_tot -= 3.8
        raw_pass_drop += 0.11
        raw_rush_boost += 0.06
    elif is_snow:
        sev = 1.0 if (sc >= 0.5 or pp >= 60) else 0.7
        raw_tot -= 3.6 * sev
        raw_pass_drop += 0.12 * sev
        raw_rush_boost += 0.07 * sev
    elif is_rain:
        sev = 1.0 if (pm >= 1.5 or pp >= 65) else 0.65
        raw_tot -= 2.6 * sev
        raw_pass_drop += 0.09 * sev
        raw_rush_boost += 0.05 * sev

    # Cold-air impact (below 42F, steeper below freezing)
    if t < 42.0:
        cold_gap = 42.0 - t
        raw_tot -= min(3.0, 0.06 * cold_gap + (0.04 * max(0.0, 32.0 - t)))
        raw_pass_drop += min(0.06, 0.0018 * cold_gap)

    total_adj = max(raw_tot * weather_scale, -9.5)
    pass_mult = float(np.clip(1.0 - raw_pass_drop * weather_scale, 0.74, 1.0))
    rush_mult = float(np.clip(1.0 + raw_rush_boost * weather_scale, 1.0, 1.14))
    run_spread_weight = min(1.8, abs(total_adj) * 0.28) if total_adj <= -0.8 else 0.0

    if is_storm:
        icon, cond = "⛈️", f"Storm ({pp:.0f}%)"
    elif is_snow:
        icon, cond = "❄️", f"Snow ({pp:.0f}%)"
    elif is_rain:
        icon, cond = "🌧️", f"Rain ({pp:.0f}%)"
    elif w >= 14:
        icon, cond = "💨", "Windy"
    elif t <= 36:
        icon, cond = "🥶", "Cold"
    elif wcode in (2, 3):
        icon, cond = "⛅", "Cloudy"
    else:
        icon, cond = "☀️", "Clear"

    is_bad = total_adj <= -0.8
    impact_str = f" • Colten Wx: {total_adj:+.1f} pts" if is_bad else ""
    label = f"{cond} • {t:.0f}°F • {w:.0f} mph{impact_str}"

    return {
        "is_enclosed": False, "is_bad": is_bad, "icon": icon, "label": label,
        "temp": t, "wind": w, "precip_prob": pp,
        "total_adj": total_adj, "pass_mult": pass_mult, "rush_mult": rush_mult,
        "run_spread_weight": run_spread_weight, "source": source,
    }


def _http_get_json(url: str, headers: dict | None = None, timeout: float = 8.0) -> tuple[dict | list | None, str]:
    hdrs = headers or {"User-Agent": "ColtenNFLModel/2.2"}
    try:
        import requests
        r = requests.get(url, headers=hdrs, timeout=timeout)
        if r.status_code == 200:
            return r.json(), ""
        return None, f"HTTP {r.status_code}"
    except Exception as e1:
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8")), ""
        except Exception as e2:
            return None, str(e2)[:55] or str(e1)[:55]


def _kickoff_utc(gday: str, gtime: str) -> datetime:
    try:
        parts = str(gtime or "13:00").split(":")
        hr = int(parts[0])
        mn = int(parts[1]) if len(parts) > 1 else 0
    except Exception:
        hr, mn = 13, 0
    naive = datetime.strptime(f"{gday[:10]} {hr:02d}:{mn:02d}", "%Y-%m-%d %H:%M")
    try:
        from zoneinfo import ZoneInfo
        return naive.replace(tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)
    except Exception:
        return naive.replace(tzinfo=timezone(timedelta(hours=-5))).astimezone(timezone.utc)


def _fetch_open_meteo_one(q: tuple) -> tuple[str, dict | None, str]:
    """Per-stadium Open-Meteo call using GMT + past_days=2 so one game can never break the slate."""
    m_key, lat, lon, gday, gtime = q
    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={float(lat):.4f}&longitude={float(lon):.4f}"
        f"&hourly=temperature_2m,precipitation_probability,precipitation,snowfall,wind_speed_10m,weather_code"
        f"&temperature_unit=fahrenheit&wind_speed_unit=mph"
        f"&timezone=GMT&past_days=2&forecast_days=16"
    )
    data, err = _http_get_json(url, timeout=8.0)
    if not isinstance(data, dict):
        return m_key, None, f"OM:{err or 'bad_json'}"

    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    if not times:
        return m_key, None, "OM:no_times"

    ko_utc = _kickoff_utc(gday, gtime)
    target_str = ko_utc.strftime("%Y-%m-%dT%H:00")
    if target_str in times:
        i0 = times.index(target_str)
    else:
        day_prefix = ko_utc.strftime("%Y-%m-%d")
        matches = [i for i, ts in enumerate(times) if ts.startswith(day_prefix)]
        if not matches:
            return m_key, None, f"OM:date_miss({day_prefix})"
        i0 = matches[min(ko_utc.hour, len(matches) - 1)]

    sl = slice(i0, min(i0 + 3, len(times)))
    temps = [v for v in hourly.get("temperature_2m", [])[sl] if v is not None]
    winds = [v for v in hourly.get("wind_speed_10m", [])[sl] if v is not None]
    pprobs = [v for v in hourly.get("precipitation_probability", [])[sl] if v is not None]
    precips = [v for v in hourly.get("precipitation", [])[sl] if v is not None]
    snows = [v for v in hourly.get("snowfall", [])[sl] if v is not None]
    wcodes = [v for v in hourly.get("weather_code", [])[sl] if v is not None]

    return m_key, {
        "temp": float(np.mean(temps)) if temps else 55.0,
        "wind": float(np.max(winds)) if winds else 6.0,
        "precip_prob": float(np.max(pprobs)) if pprobs else 0.0,
        "precip_mm": float(np.sum(precips)) if precips else 0.0,
        "snow_cm": float(np.sum(snows)) if snows else 0.0,
        "wcode": int(max(wcodes)) if wcodes else 0,
    }, ""


def _fetch_nws_one(q: tuple) -> tuple[str, dict | None, str]:
    """Backup NOAA/NWS hourly forecast for U.S. stadiums."""
    m_key, lat, lon, gday, gtime = q
    headers = {
        "User-Agent": "(TheColtenModelNFL, coltenmodel@local.app)",
        "Accept": "application/geo+json",
    }
    pt_key = (round(float(lat), 4), round(float(lon), 4))
    hourly_url = _NWS_POINTS_CACHE.get(pt_key)
    if not hourly_url:
        pt_data, err = _http_get_json(f"https://api.weather.gov/points/{pt_key[0]},{pt_key[1]}", headers=headers, timeout=6.0)
        if not isinstance(pt_data, dict):
            return m_key, None, f"NWS:{err}"
        hourly_url = pt_data.get("properties", {}).get("forecastHourly", "")
        if not hourly_url:
            return m_key, None, "NWS:no_url"
        _NWS_POINTS_CACHE[pt_key] = hourly_url

    fc_data, err2 = _http_get_json(hourly_url, headers=headers, timeout=7.0)
    if not isinstance(fc_data, dict):
        return m_key, None, f"NWS:{err2}"
    periods = fc_data.get("properties", {}).get("periods", [])
    if not periods:
        return m_key, None, "NWS:no_periods"

    ko_utc = _kickoff_utc(gday, gtime)
    ko_end = ko_utc + timedelta(hours=3)
    matched = []
    for p in periods:
        st_s = p.get("startTime", "")
        if not st_s:
            continue
        p_dt = datetime.fromisoformat(st_s.replace("Z", "+00:00")).astimezone(timezone.utc)
        if (ko_utc - timedelta(minutes=45)) <= p_dt <= ko_end:
            matched.append(p)
    if not matched:
        return m_key, None, "NWS:window_miss"

    temps, winds, pprobs, texts = [], [], [], []
    for p in matched[:3]:
        if p.get("temperature") is not None:
            temps.append(float(p["temperature"]))
        nums = [float(n) for n in re.findall(r"\d+", str(p.get("windSpeed", "")))]
        if nums:
            winds.append(max(nums))
        pop_val = (p.get("probabilityOfPrecipitation") or {}).get("value")
        pprobs.append(float(pop_val) if pop_val is not None else 0.0)
        texts.append(str(p.get("shortForecast", "")).lower())

    joined = " ".join(texts)
    max_pp = max(pprobs) if pprobs else 0.0
    precip_mm, snow_cm, wcode = 0.0, 0.0, 0
    if "thunder" in joined or "storm" in joined:
        wcode, precip_mm = 95, (2.0 if max_pp >= 40 else 0.5)
    elif "snow" in joined or "sleet" in joined or "blizzard" in joined or "flurr" in joined:
        wcode, snow_cm = 73, (1.0 if max_pp >= 40 else 0.2)
    elif "rain" in joined or "shower" in joined or "drizzle" in joined:
        wcode, precip_mm = 61, (1.8 if max_pp >= 50 else 0.4)
    elif "cloud" in joined or "overcast" in joined:
        wcode = 3

    return m_key, {
        "temp": float(np.mean(temps)) if temps else 55.0,
        "wind": float(max(winds)) if winds else 6.0,
        "precip_prob": max_pp,
        "precip_mm": precip_mm,
        "snow_cm": snow_cm,
        "wcode": wcode,
    }, ""


def fetch_week_weather_raw(outdoor_queries: tuple) -> dict:
    """Primary: per-stadium Open-Meteo (GMT). Backup: NOAA/NWS. Never caches failures."""
    global _LAST_WX_NOTE
    if not outdoor_queries:
        _LAST_WX_NOTE = "0 upcoming outdoor games in this week's 16-day forecast window"
        return {}

    now_ts = time.time()
    cached = _WX_TTL_CACHE.get(outdoor_queries)
    if cached and (now_ts - cached[0]) < 1800 and cached[1]:
        _LAST_WX_NOTE = f"Live Weather ({len(cached[1])}/{len(outdoor_queries)} outdoor)"
        return cached[1]

    out: dict = {}
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=4) as ex:
        for m_key, res, err in ex.map(_fetch_open_meteo_one, outdoor_queries):
            if res is not None:
                out[m_key] = res
            elif err:
                errors.append(err)

    missing = [q for q in outdoor_queries if q[0] not in out]
    if missing:
        with ThreadPoolExecutor(max_workers=3) as ex:
            for m_key, res, err in ex.map(_fetch_nws_one, missing):
                if res is not None:
                    out[m_key] = res
                elif err:
                    errors.append(err)

    if out:
        _WX_TTL_CACHE[outdoor_queries] = (now_ts, out)
        _LAST_WX_NOTE = f"Live Weather ({len(out)}/{len(outdoor_queries)} outdoor)"
    else:
        _LAST_WX_NOTE = f"Weather fetch empty ({errors[0] if errors else 'no response'})"
    return out

# =========================================================
# 4. CACHED NFLVERSE DATA LOADERS (ALL FREE FEEDS)
# =========================================================
@st.cache_resource(ttl=3600, show_spinner=False)
def load_raw_nfl_data(season: int) -> dict:
    _disable_nflreadpy_mem_cache()
    pbp = load_pbp_low_ram(
        season,
        keep_cols=[
            "season_type", "week", "game_id", "posteam", "defteam", "play_type",
            "epa", "success", "qb_kneel", "qb_spike", "qtr", "wp",
            "score_differential", "sack", "qb_hit", "interception", "fumble_lost",
            "yardline_100", "fixed_drive", "fixed_drive_result", "touchdown",
            "penalty", "penalty_type", "complete_pass", "receiver_player_id",
            "passer_player_id", "passing_yards",
        ],
    )
    sched = safe_load_df(
        nfl.load_schedules,
        season,
        keep_cols=[
            "season", "game_type", "week", "game_id", "old_game_id", "referee",
            "home_team", "away_team", "home_score", "away_score", "location",
            "roof", "gameday", "gametime", "temp", "wind", "home_rest",
            "away_rest", "div_game", "spread_line", "total_line",
            "home_moneyline", "away_moneyline",
        ],
    )
    players = safe_load_df(
        nfl.load_player_stats,
        season,
        keep_cols=[
            "season_type", "week", "player_id", "player_display_name", "player_name",
            "team", "recent_team", "position", "headshot_url", "opponent_team",
            "opponent", "passing_yards", "rushing_yards", "receiving_yards",
            "rushing_tds", "receiving_tds", "passing_tds", "completions",
            "attempts", "passing_attempts", "carries", "receptions",
            "passing_interceptions", "interceptions",
        ],
        reg_only=True,
    )
    teams = safe_load_df(
        nfl.load_teams,
        keep_cols=[
            "team_abbr", "team_logo_espn", "team_logo_wikipedia",
            "team_color", "team_color2", "team_nick", "team_name",
        ],
    )

    roster_cols = ["gsis_id", "player_id", "team", "club_code", "status", "week", "jersey_number", "headshot_url"]
    rosters = safe_load_df(nfl.load_rosters_weekly, season, keep_cols=roster_cols, latest_col=["week"])
    if rosters.empty:
        rosters = safe_load_df(nfl.load_rosters, season, keep_cols=roster_cols)

    depth = safe_load_df(
        nfl.load_depth_charts,
        season,
        keep_cols=["gsis_id", "player_id", "team", "club_code", "pos_abb", "position", "pos_name", "pos_rank", "depth_team", "dt", "week"],
        latest_col=["dt", "week"],
        latest_group_col=["team", "club_code"],
    )
    injuries = safe_load_df(
        nfl.load_injuries,
        season,
        keep_cols=["gsis_id", "player_id", "report_status", "game_status", "week"],
        latest_col=["week"],
    )
    snaps = safe_load_df(
        nfl.load_snap_counts,
        season,
        keep_cols=["player", "team", "offense_pct", "week"],
    )
    ngs_pass = safe_load_df(
        nfl.load_nextgen_stats,
        season,
        stat_type="passing",
        keep_cols=["player_gsis_id", "gsis_id", "player_id", "week", "completion_percentage_above_expectation"],
    )
    ngs_rec = safe_load_df(
        nfl.load_nextgen_stats,
        season,
        stat_type="receiving",
        keep_cols=["player_gsis_id", "gsis_id", "player_id", "week", "avg_separation", "avg_yac_above_expectation"],
    )
    ngs_rush = safe_load_df(
        nfl.load_nextgen_stats,
        season,
        stat_type="rushing",
        keep_cols=["player_gsis_id", "gsis_id", "player_id", "week", "rush_yards_over_expected_per_att", "efficiency"],
    )
    pfr_pass = safe_load_df(
        nfl.load_pfr_advstats,
        season,
        stat_type="pass",
        keep_cols=["team", "times_pressured_pct", "pressure_pct"],
    )
    pfr_def = safe_load_df(
        nfl.load_pfr_advstats,
        season,
        stat_type="def",
        keep_cols=["team", "times_pressured_pct", "pressure_pct"],
    )
    officials = safe_load_df(
        nfl.load_officials,
        season,
        keep_cols=["game_id", "off_pos", "position", "name", "official_name"],
    )
    ff_opp = safe_load_df(
        nfl.load_ff_opportunity,
        season,
        keep_cols=[
            "player_id", "gsis_id", "rec_yards_gained_diff", "rush_yards_gained_diff",
            "total_touchdown_exp", "rec_touchdown_exp", "total_touchdown", "rec_touchdown",
        ],
    )

    return {
        "pbp": pbp, "sched": sched, "players": players, "teams": teams,
        "rosters": rosters, "depth": depth, "injuries": injuries,
        "snaps": snaps, "ngs_pass": ngs_pass, "ngs_rec": ngs_rec, "ngs_rush": ngs_rush,
        "pfr_pass": pfr_pass, "pfr_def": pfr_def, "officials": officials, "ff_opp": ff_opp,
    }

@st.cache_data(ttl=3600, show_spinner=False)
def get_season_weeks(season: int):
    raw = load_raw_nfl_data(season)
    sched = raw["sched"]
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

# =========================================================
# 5. CORE COLTEN MODEL TEAM ENGINE (SOS + GARBAGE FILTER +
#    TRENCHES + SPECIAL TEAMS + PACE/PROE + REFS)
# =========================================================
def build_colten_team_metrics(pbp: pd.DataFrame, pfr_pass: pd.DataFrame, pfr_def: pd.DataFrame, weights: dict):
    if pbp.empty:
        return pd.DataFrame(), 0.0, 0.0, 0.0, 0.56, 62.0

    reg_all = pbp[
        (pbp["season_type"] == "REG")
        & (pbp["posteam"].notna())
        & (pbp["defteam"].notna())
        & (pbp["posteam"] != "")
        & (pbp["defteam"] != "")
    ].copy()

    # 1. Special Teams & Field Position EPA (before filtering to pass/run)
    st_plays = reg_all[reg_all["play_type"].isin(["kickoff", "punt", "field_goal", "extra_point"])].dropna(subset=["epa"])
    if not st_plays.empty:
        st_off = st_plays.groupby("posteam")["epa"].sum() / st_plays.groupby("posteam")["game_id"].nunique()
        st_def = st_plays.groupby("defteam")["epa"].sum() / st_plays.groupby("defteam")["game_id"].nunique()
        st_net_pg = (st_off.subtract(st_def, fill_value=0.0)).clip(-1.8, 1.8).rename("st_epa_pg")
    else:
        st_net_pg = pd.Series(dtype=float, name="st_epa_pg")

    # 2. Scrimmage Plays with GARBAGE-TIME FILTER (drops 4Q WP <5% or >95%, kneels, spikes)
    df = reg_all[reg_all["play_type"].isin(["pass", "run"])].dropna(subset=["epa"]).copy()
    if "qb_kneel" in df.columns:
        df = df[df["qb_kneel"].fillna(0) == 0]
    if "qb_spike" in df.columns:
        df = df[df["qb_spike"].fillna(0) == 0]
    if "qtr" in df.columns and "wp" in df.columns:
        is_garbage = (df["qtr"] == 4) & ((df["wp"] < 0.05) | (df["wp"] > 0.95))
        df = df[~is_garbage.fillna(False)]

    if df.empty:
        return pd.DataFrame(), 0.0, 0.0, 0.0, 0.56, 62.0

    df["success"] = df["success"].fillna(0.0).astype(float) if "success" in df.columns else (df["epa"] > 0).astype(float)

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

    # 3. Opponent-Adjusted EPA (4-Iteration Strength-of-Schedule Adjustment)
    lg_epa = float(df["epa"].mean())
    lg_suc = float(df["success"].mean())
    lg_pass = float(df[df["play_type"] == "pass"]["epa"].mean())
    lg_rush = float(df[df["play_type"] == "run"]["epa"].mean())

    game_epa = df.groupby(["game_id", "posteam", "defteam"], as_index=False).agg(
        epa_mean=("epa", "mean"), n_plays=("epa", "size")
    )
    adj_off = off_all["off_epa"].copy()
    adj_def = def_all["def_epa"].copy()
    for _ in range(4):
        gm = game_epa.copy()
        gm["opp_def"] = gm["defteam"].map(adj_def).fillna(lg_epa)
        gm["opp_off"] = gm["posteam"].map(adj_off).fillna(lg_epa)
        gm["w_off_adj"] = (gm["epa_mean"] - (gm["opp_def"] - lg_epa)) * gm["n_plays"]
        gm["w_def_adj"] = (gm["epa_mean"] - (gm["opp_off"] - lg_epa)) * gm["n_plays"]
        new_off = gm.groupby("posteam")["w_off_adj"].sum() / gm.groupby("posteam")["n_plays"].sum()
        new_def = gm.groupby("defteam")["w_def_adj"].sum() / gm.groupby("defteam")["n_plays"].sum()
        adj_off = 0.5 * adj_off + 0.5 * new_off.reindex(adj_off.index).fillna(adj_off)
        adj_def = 0.5 * adj_def + 0.5 * new_def.reindex(adj_def.index).fillna(adj_def)

    # 4. Pace & Pass Rate Over Expected (PROE) on Neutral Script
    plays_pg = reg_all[reg_all["play_type"].isin(["pass", "run"])].groupby(["posteam", "game_id"]).size().groupby("posteam").mean().rename("plays_pg")
    lg_plays = float(plays_pg.mean()) if not plays_pg.empty else 62.0

    if "score_differential" in df.columns and "qtr" in df.columns:
        neutral = df[(df["qtr"] <= 3) & (df["score_differential"].abs() <= 7)]
    else:
        neutral = df
    if neutral.empty:
        neutral = df
    lg_neutral_pass = float((neutral["play_type"] == "pass").mean())
    team_proe = ((neutral.groupby("posteam")["play_type"].apply(lambda s: (s == "pass").mean())) - lg_neutral_pass).rename("proe")

        # 5. Trench Matchups: OL Pass Protection vs DL Pressure Rate (PBP + PFR Advstats)
    pass_plays = df[df["play_type"] == "pass"].copy()
    sacks = pass_plays["sack"].fillna(0.0) if "sack" in pass_plays.columns else 0.0
    hits = pass_plays["qb_hit"].fillna(0.0) if "qb_hit" in pass_plays.columns else 0.0
    pass_plays["_press"] = ((sacks > 0) | (hits > 0)).astype(float)
    ol_press_allowed = pass_plays.groupby("posteam")["_press"].mean().rename("ol_press_allowed")
    dl_press_gen = pass_plays.groupby("defteam")["_press"].mean().rename("dl_press_gen")

    # Enhance with PFR pressure % if loaded (keep explicit Series names!)
    if not pfr_pass.empty:
        tm_c = pick_col(pfr_pass, ["team"])
        pr_c = pick_col(pfr_pass, ["times_pressured_pct", "pressure_pct"])
        if tm_c and pr_c:
            pfr_ol = pd.to_numeric(pfr_pass[pr_c], errors="coerce")
            if pfr_ol.notna().any():
                if pfr_ol.mean() > 1.0:
                    pfr_ol = pfr_ol / 100.0
                pfr_ol_s = pfr_pass.assign(_p=pfr_ol).groupby(tm_c)["_p"].mean()
                ol_press_allowed = (
                    0.55 * ol_press_allowed
                    + 0.45 * pfr_ol_s.reindex(ol_press_allowed.index).fillna(ol_press_allowed)
                ).rename("ol_press_allowed")
    if not pfr_def.empty:
        tm_c = pick_col(pfr_def, ["team"])
        pr_c = pick_col(pfr_def, ["times_pressured_pct", "pressure_pct"])
        if tm_c and pr_c:
            pfr_dl = pd.to_numeric(pfr_def[pr_c], errors="coerce")
            if pfr_dl.notna().any():
                if pfr_dl.mean() > 1.0:
                    pfr_dl = pfr_dl / 100.0
                pfr_dl_s = pfr_def.assign(_p=pfr_dl).groupby(tm_c)["_p"].mean()
                dl_press_gen = (
                    0.55 * dl_press_gen
                    + 0.45 * pfr_dl_s.reindex(dl_press_gen.index).fillna(dl_press_gen)
                ).rename("dl_press_gen")

    # 6. Turnover Luck Regression
    inter = df["interception"].fillna(0.0) if "interception" in df.columns else 0.0
    fumb = df["fumble_lost"].fillna(0.0) if "fumble_lost" in df.columns else 0.0
    df["_to"] = inter + fumb
    games_cnt = df.groupby("posteam")["game_id"].nunique()
    giveaways_pg = (df.groupby("posteam")["_to"].sum() / games_cnt).rename("giveaways_pg")
    takeaways_pg = (df.groupby("defteam")["_to"].sum() / df.groupby("defteam")["game_id"].nunique()).rename("takeaways_pg")

    # 7. Red-Zone TD Rate
    rz_off_rate = pd.Series(dtype=float, name="rz_off_td")
    rz_def_rate = pd.Series(dtype=float, name="rz_def_td")
    if "yardline_100" in df.columns and "fixed_drive" in df.columns:
        rz_plays = df[df["yardline_100"] <= 20].copy()
        if not rz_plays.empty:
            rz_plays["_rz_td"] = rz_plays["touchdown"].fillna(0.0) if "touchdown" in rz_plays.columns else 0.0
            rz_drv = rz_plays.groupby(["game_id", "posteam", "defteam", "fixed_drive"])["_rz_td"].max().reset_index()
            rz_off_rate = rz_drv.groupby("posteam")["_rz_td"].mean().rename("rz_off_td")
            rz_def_rate = rz_drv.groupby("defteam")["_rz_td"].mean().rename("rz_def_td")

    stats = pd.concat(
        [off_all, off_rec, def_all, def_rec, plays_pg, team_proe, ol_press_allowed, dl_press_gen, st_net_pg, giveaways_pg, takeaways_pg, rz_off_rate, rz_def_rate],
        axis=1,
    )
    stats["adj_off_epa"] = adj_off.reindex(stats.index).fillna(stats["off_epa"])
    stats["adj_def_epa"] = adj_def.reindex(stats.index).fillna(stats["def_epa"])
    stats["plays_pg"] = stats["plays_pg"].fillna(lg_plays)
    stats["proe"] = stats["proe"].fillna(0.0)
    lg_press = float(stats["ol_press_allowed"].mean()) if stats["ol_press_allowed"].notna().any() else 0.16
    stats["ol_press_allowed"] = stats["ol_press_allowed"].fillna(lg_press)
    stats["dl_press_gen"] = stats["dl_press_gen"].fillna(lg_press)
    stats["st_epa_pg"] = stats["st_epa_pg"].fillna(0.0)
    stats["giveaways_pg"] = stats["giveaways_pg"].fillna(1.2)
    stats["takeaways_pg"] = stats["takeaways_pg"].fillna(1.2)
    stats["to_margin_pg"] = stats["takeaways_pg"] - stats["giveaways_pg"]
    stats["to_reg_pts"] = (-0.85 * stats["to_margin_pg"]).clip(-1.6, 1.6)

    lg_rz = float(stats["rz_off_td"].mean()) if stats["rz_off_td"].notna().any() else 0.56
    stats["rz_off_td"] = stats["rz_off_td"].fillna(lg_rz)
    stats["rz_def_td"] = stats["rz_def_td"].fillna(lg_rz)

    rec_w = float(weights.get("recent_form", DEFAULT_WEIGHTS["recent_form"]))
    epa_w = float(weights.get("epa_vs_success", DEFAULT_WEIGHTS["epa_vs_success"]))

    for side in ["off", "def"]:
        # Opponent-adjusted full season blended with recent 4-week form
        base_epa = stats[f"adj_{side}_epa"].fillna(0.0)
        rec_epa = stats[f"{side}_rec_epa"].fillna(base_epa)
        stats[f"{side}_epa_blend"] = (1.0 - rec_w) * base_epa + rec_w * rec_epa

        for m in ["suc", "pass", "rush"]:
            base_c = stats[f"{side}_{m}"].fillna(lg_suc if m == "suc" else 0.0)
            rec_c = stats[f"{side}_rec_{m}"].fillna(base_c)
            stats[f"{side}_{m}_blend"] = (1.0 - rec_w) * base_c + rec_w * rec_c

        stats[f"{side}_colten"] = (
            epa_w * stats[f"{side}_epa_blend"]
            + (1.0 - epa_w) * ((stats[f"{side}_suc_blend"] - lg_suc) * 1.45 + lg_epa)
        )

    stats["off_rank"] = stats["off_colten"].rank(ascending=False).fillna(16).astype(int)
    stats["def_rank"] = stats["def_colten"].rank(ascending=True).fillna(16).astype(int)
    stats["off_pass_rank"] = stats["off_pass_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_pass_rank"] = stats["def_pass_blend"].rank(ascending=True).fillna(16).astype(int)
    stats["off_rush_rank"] = stats["off_rush_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_rush_rank"] = stats["def_rush_blend"].rank(ascending=True).fillna(16).astype(int)
    stats["lg_press"] = lg_press

    return stats, lg_epa, lg_pass, lg_rush, lg_rz, lg_plays

_REF_TTL_CACHE: dict[tuple[int, int], tuple[float, tuple[dict, dict, str]]] = {}
_LAST_REF_NOTE: str = ""

_KNOWN_2026_REFS = [
    "Carl Cheffers", "Bill Vinovich", "Alex Kemp", "Alex Moore",
    "Craig Wrolstad", "Land Clark", "Clay Martin", "Shawn Hochuli",
    "John Hussey", "Shawn Smith", "Ron Torbert", "Alan Eck",
    "Scott Novak", "Brad Rogers", "Brad Allen", "Clete Blakeman",
    "Adrian Hill", "Tra Blake",
]

_TEAM_NICKS_FALLBACK = {
    "ARI": "Cardinals", "ATL": "Falcons", "BAL": "Ravens", "BUF": "Bills",
    "CAR": "Panthers", "CHI": "Bears", "CIN": "Bengals", "CLE": "Browns",
    "DAL": "Cowboys", "DEN": "Broncos", "DET": "Lions", "GB": "Packers",
    "HOU": "Texans", "IND": "Colts", "JAX": "Jaguars", "JAC": "Jaguars",
    "KC": "Chiefs", "LA": "Rams", "LAR": "Rams", "LAC": "Chargers",
    "LV": "Raiders", "MIA": "Dolphins", "MIN": "Vikings", "NE": "Patriots",
    "NO": "Saints", "NYG": "Giants", "NYJ": "Jets", "PHI": "Eagles",
    "PIT": "Steelers", "SEA": "Seahawks", "SF": "49ers", "TB": "Buccaneers",
    "TEN": "Titans", "WAS": "Commanders", "WSH": "Commanders",
}

_TEAM_ALIASES = {
    "LA": ["LA", "LAR"], "LAR": ["LAR", "LA"],
    "WAS": ["WAS", "WSH"], "WSH": ["WSH", "WAS"],
    "JAX": ["JAX", "JAC"], "JAC": ["JAC", "JAX"],
}


def lookup_ref_stats(ref_name: str, ref_stats: dict) -> dict | None:
    """Matches referee stats by exact name, case-insensitive name, or unique last name."""
    if not ref_name or not ref_stats:
        return None
    if ref_name in ref_stats:
        return ref_stats[ref_name]
    low = ref_name.strip().lower()
    for k, v in ref_stats.items():
        if k.strip().lower() == low:
            return v
    last = low.split()[-1] if low else ""
    if last:
        matches = [v for k, v in ref_stats.items() if k.strip().lower().split()[-1] == last]
        if len(matches) == 1:
            return matches[0]
    return None


def build_referee_tendencies(
    officials: pd.DataFrame,
    pbp: pd.DataFrame,
    sched: pd.DataFrame | None = None,
) -> tuple[dict, dict]:
    """Maps game_id -> head referee using schedules + officials (bridging old_game_id)."""
    if pbp.empty:
        return {}, {}

    game_to_ref: dict[str, str] = {}
    old_to_new: dict[str, str] = {}

    if sched is not None and not sched.empty:
        if "game_id" in sched.columns and "old_game_id" in sched.columns:
            for gid, ogid in zip(sched["game_id"], sched["old_game_id"]):
                if pd.notna(gid) and pd.notna(ogid):
                    old_to_new[str(ogid).split(".")[0]] = str(gid)
        if "game_id" in sched.columns and "referee" in sched.columns:
            for gid, rname in zip(sched["game_id"], sched["referee"]):
                if pd.notna(gid) and pd.notna(rname):
                    rn = str(rname).strip()
                    if rn and rn.lower() != "nan":
                        game_to_ref[str(gid)] = rn

    if officials is not None and not officials.empty:
        pos_c = pick_col(officials, ["off_pos", "position"])
        name_c = pick_col(officials, ["official_name", "name"])
        gid_c = pick_col(officials, ["game_id"])
        if pos_c and name_c and gid_c:
            refs = officials[
                officials[pos_c].astype(str).str.upper().str.strip().isin(["REFEREE", "R"])
            ]
            for _, row in refs[[gid_c, name_c]].dropna().iterrows():
                raw_id = str(row[gid_c]).split(".")[0]
                mapped_id = old_to_new.get(raw_id, raw_id)
                rn = str(row[name_c]).strip()
                if rn and mapped_id not in game_to_ref:
                    game_to_ref[mapped_id] = rn

    if not game_to_ref or "penalty" not in pbp.columns:
        return game_to_ref, {}

    p_df = pbp[pbp["season_type"] == "REG"].copy()
    p_df["_pen"] = p_df["penalty"].fillna(0.0)
    if "penalty_type" in p_df.columns:
        p_df["_dpi"] = (
            p_df["penalty_type"]
            .fillna("")
            .astype(str)
            .str.contains("Defensive Pass Interference", case=False)
            .astype(float)
        )
    else:
        p_df["_dpi"] = 0.0

    gm_pen = p_df.groupby("game_id", as_index=False).agg(pens=("_pen", "sum"), dpis=("_dpi", "sum"))
    gm_pen["ref"] = gm_pen["game_id"].astype(str).map(game_to_ref)
    gm_pen = gm_pen.dropna(subset=["ref"])
    if gm_pen.empty:
        return game_to_ref, {}

    lg_pens = float(gm_pen["pens"].mean())
    lg_dpis = float(gm_pen["dpis"].mean())

    ref_stats: dict[str, dict] = {}
    for ref_name, grp in gm_pen.groupby("ref"):
        if len(grp) < 2:
            continue
        pens_pg = float(grp["pens"].mean())
        dpis_pg = float(grp["dpis"].mean())
        tot_adj = float(np.clip((pens_pg - lg_pens) * 0.22 + (dpis_pg - lg_dpis) * 0.65, -1.3, 1.3))
        pass_mult = float(np.clip(1.0 + (dpis_pg - lg_dpis) * 0.025, 0.97, 1.04))
        ref_stats[str(ref_name)] = {
            "pen_pg": pens_pg, "dpi_pg": dpis_pg, "total_adj": tot_adj, "pass_mult": pass_mult,
        }
    return game_to_ref, ref_stats


def _http_get_text(url: str, timeout: float = 8.0) -> tuple[str, str]:
    hdrs = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        import requests
        r = requests.get(url, headers=hdrs, timeout=timeout)
        if r.status_code == 200 and r.text:
            return r.text, ""
        return "", f"HTTP {r.status_code}"
    except Exception as e1:
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="ignore"), ""
        except Exception as e2:
            return "", (str(e2)[:45] or str(e1)[:45])


def fetch_pregame_refs(
    season: int,
    week: int,
    week_games: pd.DataFrame,
    team_meta: dict,
    ref_stats: dict,
    existing_map: dict,
) -> tuple[dict, dict]:
    """
    Returns (game_id -> ref_name, extra_ref_stats) using NFL Observatory (+ live 2026 flags/g),
    Football Zebras, Hizzle, and Sharp Football Analysis.
    """
    global _LAST_REF_NOTE
    import html as _html

    if week_games.empty:
        _LAST_REF_NOTE = "No games in week"
        return {}, {}

    missing_rows = [
        g for _, g in week_games.iterrows()
        if str(g.get("game_id", "")) not in existing_map
    ]
    if not missing_rows:
        _LAST_REF_NOTE = f"All {len(week_games)} games assigned via nflverse"
        return {}, {}

    cache_key = (int(season), int(week))
    now_ts = time.time()
    cached = _REF_TTL_CACHE.get(cache_key)
    if cached and (now_ts - cached[0]) < 3600 and cached[1][0]:
        _LAST_REF_NOTE = cached[1][2]
        return cached[1][0], cached[1][1]

    known_refs = sorted(set(list(ref_stats.keys()) + _KNOWN_2026_REFS), key=len, reverse=True)
    ref_canon = {r.lower(): r for r in known_refs}
    extra_stats: dict[str, dict] = {}
    obs_rates: dict[str, float] = {}
    errs: list[str] = []
    sources_used: list[str] = []

    def match_from_text(plain: str, mode: str, grab_rate: bool = False) -> dict[str, str]:
        hits: dict[str, str] = {}
        for g in missing_rows:
            gid = str(g.get("game_id", ""))
            away, home = str(g["away_team"]), str(g["home_team"])
            if mode == "abbr":
                a_opts = "|".join(_TEAM_ALIASES.get(away, [away]))
                h_opts = "|".join(_TEAM_ALIASES.get(home, [home]))
                pat = rf"\b(?:{a_opts})\s*(?:@|at|vs\.?)\s*(?:{h_opts})\b"
            else:
                a_nick = team_meta.get(away, {}).get("nick") or _TEAM_NICKS_FALLBACK.get(away, away)
                h_nick = team_meta.get(home, {}).get("nick") or _TEAM_NICKS_FALLBACK.get(home, home)
                pat = rf"{re.escape(a_nick)}\s+(?:at|@|vs\.?)\s+{re.escape(h_nick)}"

            # Scan all occurrences (prefer table row with flag rate over TL;DR)
            best_ref = ""
            best_rate = None
            for m in re.finditer(pat, plain, flags=re.IGNORECASE):
                window = plain[m.end() : m.end() + 200]
                w_low = window.lower()
                for r_low, r_proper in ref_canon.items():
                    idx = w_low.find(r_low)
                    if idx != -1:
                        if not best_ref:
                            best_ref = r_proper
                        if grab_rate:
                            after = window[idx + len(r_low) : idx + len(r_low) + 28]
                            m_num = re.search(r"(\d{1,2}\.\d)", after)
                            if m_num:
                                val = float(m_num.group(1))
                                if 8.0 <= val <= 23.0:
                                    best_ref = r_proper
                                    best_rate = val
                                    break
                if best_rate is not None:
                    break

            if best_ref:
                hits[gid] = best_ref
                if best_rate is not None:
                    obs_rates[best_ref] = best_rate
        return hits

    found: dict[str, str] = {}

    # 1. Primary: NFL Observatory (clean HTML table with live 2026 flags/game)
    obs_html, e1 = _http_get_text("https://nflobservatory.com/assignments/", timeout=7.5)
    if obs_html:
        plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _html.unescape(obs_html)))
        if f"week {week}" in plain.lower():
            h1 = match_from_text(plain, "abbr", grab_rate=True)
            if h1:
                found.update(h1)
                sources_used.append("NFL Observatory")
            else:
                errs.append("Obs:0-match")
        else:
            errs.append(f"Obs:not-W{week}")
    elif e1:
        errs.append(f"Obs:{e1}")

    # 2. Backup 1: Football Zebras direct URL + RSS feed
    if len(found) < len(missing_rows):
        months = set()
        for g in missing_rows:
            gd = str(g.get("gameday", "") or "")
            if len(gd) >= 7 and gd[4] == "-":
                yr, mo = int(gd[:4]), int(gd[5:7])
                months.add((yr, mo))
                months.add((yr, mo - 1) if mo > 1 else (yr - 1, 12))
        for yr, mo in sorted(months, reverse=True):
            fz_url = f"https://www.footballzebras.com/{yr}/{mo:02d}/week-{week}-referee-assignments-{season}/"
            fz_html, e2 = _http_get_text(fz_url, timeout=7.5)
            if fz_html:
                plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _html.unescape(fz_html)))
                h2 = match_from_text(plain, "nick", grab_rate=False)
                if h2:
                    for k, v in h2.items():
                        found.setdefault(k, v)
                    if "Football Zebras" not in sources_used:
                        sources_used.append("Football Zebras")
                    if len(found) >= len(missing_rows):
                        break
            elif e2:
                errs.append(f"FZ:{e2}")

    # 3. Backup 2: Hizzle Referee Assignments table
    if len(found) < len(missing_rows):
        hz_html, e3 = _http_get_text("https://hizzle.com/football/referees", timeout=7.5)
        if hz_html:
            plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _html.unescape(hz_html)))
            if f"week {week}" in plain.lower():
                h3 = match_from_text(plain, "nick", grab_rate=True)
                if h3:
                    for k, v in h3.items():
                        found.setdefault(k, v)
                    sources_used.append("Hizzle")
        elif e3:
            errs.append(f"Hizzle:{e3}")

    # 4. Backup 3: Sharp Football Analysis
    if len(found) < len(missing_rows):
        sfa_html, e4 = _http_get_text(
            "https://www.sharpfootballanalysis.com/betting/nfl-referee-assignments-penalty-trends-betting-impact/",
            timeout=7.5,
        )
        if sfa_html:
            plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _html.unescape(sfa_html)))
            if f"week {week}" in plain.lower():
                h4 = match_from_text(plain, "nick", grab_rate=False)
                if h4:
                    for k, v in h4.items():
                        found.setdefault(k, v)
                    sources_used.append("SharpFootball")
        elif e4:
            errs.append(f"SFA:{e4}")

    # Convert live 2026 flags/game from Observatory/Hizzle into ref_stats for any crew missing from PBP
    if obs_rates:
        lg_obs = float(np.mean(list(obs_rates.values()))) if len(obs_rates) >= 5 else 14.1
        for rname, rate in obs_rates.items():
            tot_adj = float(np.clip((rate - lg_obs) * 0.28, -1.3, 1.3))
            pass_mult = float(np.clip(1.0 + (rate - lg_obs) * 0.008, 0.97, 1.04))
            extra_stats[rname] = {
                "pen_pg": rate, "dpi_pg": 1.1, "total_adj": tot_adj, "pass_mult": pass_mult,
            }

    if found:
        note = f"{len(found)}/{len(missing_rows)} pre-game refs via {', '.join(sources_used)}"
        _LAST_REF_NOTE = note
        _REF_TTL_CACHE[cache_key] = (now_ts, (found, extra_stats, note))
    else:
        _LAST_REF_NOTE = f"0/{len(missing_rows)} matched ({'; '.join(errs[:3]) or 'no matches'})"

    return found, extra_stats

def build_first_drive_metrics(pbp: pd.DataFrame):
    if pbp.empty or "fixed_drive" not in pbp.columns or "fixed_drive_result" not in pbp.columns:
        return pd.DataFrame(), {}, {}
    reg = pbp[
        (pbp["season_type"] == "REG") & (pbp["posteam"].notna()) & (pbp["defteam"].notna())
        & (pbp["fixed_drive"].notna()) & (pbp["posteam"] != "")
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
        rec_fd_games = {str(k): int(v) for k, v in recs.groupby("receiver_player_id")["game_id"].nunique().to_dict().items()}

    qb_fd_yds: dict[str, list[float]] = {}
    if "passer_player_id" in fd.columns and "passing_yards" in fd.columns:
        p_plays = fd[fd["passer_player_id"].notna()].copy()
        p_plays["passing_yards"] = p_plays["passing_yards"].fillna(0.0)
        qb_g = p_plays.groupby(["passer_player_id", "game_id"])["passing_yards"].sum().reset_index()
        for pid, grp in qb_g.groupby("passer_player_id"):
            qb_fd_yds[str(pid)] = grp["passing_yards"].tolist()

    return team_fd, rec_fd_games, qb_fd_yds

# =========================================================
# 6. ACTIVE ROSTERS + SNAP TRENDS + NEXT GEN STATS + FF OPP
# =========================================================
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
            bad = {"OUT", "DOUBTFUL", "INJURED RESERVE", "IR", "PUP", "SUSPENDED", "NFI"}
            for pid in inj[inj[st_c].astype(str).str.upper().str.strip().isin(bad)][id_c].dropna().astype(str):
                ruled_out_ids.add(pid)
            filter_status.append("Injuries")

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
            for _, row in t_grp[t_grp["week"] >= max(1, max_tm_wk - 1)].sort_values(["week", att_c], ascending=[False, False]).iterrows():
                pid = str(row["player_id"])
                if pid in ruled_out_ids:
                    continue
                if active_team_map and active_team_map.get(pid) != tm:
                    continue
                qb1_by_team[tm] = pid
                break

    return active_team_map, ruled_out_ids, qb1_by_team, depth_rank_map, jersey_map, headshot_map, filter_status

def build_player_advanced_signals(raw: dict) -> tuple[dict, dict, dict, list[str]]:
    """
    Returns:
      snap_signals: (norm_name, team) -> {last2, season, delta, mult}
      ngs_signals:  gsis_id -> {pass_mult, rec_mult, rush_mult, tag}
      opp_signals:  gsis_id -> {rec_buy_low, rush_buy_low, td_buy_low, tag}
      loaded_tags:  list[str]
    """
    snap_signals: dict[tuple[str, str], dict] = {}
    ngs_signals: dict[str, dict] = {}
    opp_signals: dict[str, dict] = {}
    loaded_tags: list[str] = []

    # 1. Snap Count Trends (Last 2 weeks vs Season Avg)
    snaps = raw.get("snaps", pd.DataFrame())
    if not snaps.empty:
        p_c = pick_col(snaps, ["player"])
        t_c = pick_col(snaps, ["team"])
        pct_c = pick_col(snaps, ["offense_pct"])
        wk_c = pick_col(snaps, ["week"])
        if p_c and t_c and pct_c and wk_c:
            sn = snaps.copy()
            sn["_pct"] = pd.to_numeric(sn[pct_c], errors="coerce").fillna(0.0)
            if sn["_pct"].max() > 1.5:
                sn["_pct"] = sn["_pct"] / 100.0
            sn = sn[sn["_pct"] > 0.05].sort_values(wk_c)
            for (pname, tm), grp in sn.groupby([p_c, t_c]):
                if len(grp) < 2:
                    continue
                s_avg = float(grp["_pct"].mean())
                l2_avg = float(grp["_pct"].tail(2).mean())
                delta = l2_avg - s_avg
                mult = float(np.clip(1.0 + delta * 0.45, 0.90, 1.12))
                snap_signals[(norm_name(pname), str(tm))] = {
                    "last2": l2_avg, "season": s_avg, "delta": delta, "mult": mult,
                }
            if snap_signals:
                loaded_tags.append("Snap Trends")

    # 2. Next Gen Stats (CPOE, Separation, YAC+, RYOE)
    ngs_p = raw.get("ngs_pass", pd.DataFrame())
    if not ngs_p.empty:
        id_c = pick_col(ngs_p, ["player_gsis_id", "gsis_id", "player_id"])
        cpoe_c = pick_col(ngs_p, ["completion_percentage_above_expectation"])
        if id_c and cpoe_c:
            np_df = ngs_p[ngs_p["week"] > 0] if "week" in ngs_p.columns else ngs_p
            for pid, grp in np_df.groupby(id_c):
                cpoe = float(pd.to_numeric(grp[cpoe_c], errors="coerce").dropna().mean() or 0.0)
                mult = float(np.clip(1.0 + (cpoe / 100.0) * 0.65, 0.94, 1.07))
                ngs_signals.setdefault(str(pid), {})
                ngs_signals[str(pid)]["pass_mult"] = mult
                ngs_signals[str(pid)]["pass_tag"] = f"CPOE {cpoe:+.1f}%"

    ngs_r = raw.get("ngs_rec", pd.DataFrame())
    if not ngs_r.empty:
        id_c = pick_col(ngs_r, ["player_gsis_id", "gsis_id", "player_id"])
        sep_c = pick_col(ngs_r, ["avg_separation"])
        yac_c = pick_col(ngs_r, ["avg_yac_above_expectation"])
        if id_c and sep_c:
            nr_df = ngs_r[ngs_r["week"] > 0] if "week" in ngs_r.columns else ngs_r
            for pid, grp in nr_df.groupby(id_c):
                sep = float(pd.to_numeric(grp[sep_c], errors="coerce").dropna().mean() or 2.9)
                yac = float(pd.to_numeric(grp[yac_c], errors="coerce").dropna().mean() or 0.0) if yac_c else 0.0
                mult = float(np.clip(1.0 + (sep - 2.95) * 0.045 + yac * 0.015, 0.94, 1.08))
                ngs_signals.setdefault(str(pid), {})
                ngs_signals[str(pid)]["rec_mult"] = mult
                ngs_signals[str(pid)]["rec_tag"] = f"Sep {sep:.1f}yd"

    ngs_ru = raw.get("ngs_rush", pd.DataFrame())
    if not ngs_ru.empty:
        id_c = pick_col(ngs_ru, ["player_gsis_id", "gsis_id", "player_id"])
        ryoe_c = pick_col(ngs_ru, ["rush_yards_over_expected_per_att", "efficiency"])
        if id_c and ryoe_c:
            nru_df = ngs_ru[ngs_ru["week"] > 0] if "week" in ngs_ru.columns else ngs_ru
            for pid, grp in nru_df.groupby(id_c):
                ryoe = float(pd.to_numeric(grp[ryoe_c], errors="coerce").dropna().mean() or 0.0)
                if ryoe_c == "rush_yards_over_expected_per_att":
                    mult = float(np.clip(1.0 + ryoe * 0.04, 0.94, 1.08))
                    tag = f"RYOE {ryoe:+.1f}"
                else:
                    mult, tag = 1.0, ""
                ngs_signals.setdefault(str(pid), {})
                ngs_signals[str(pid)]["rush_mult"] = mult
                ngs_signals[str(pid)]["rush_tag"] = tag

    if ngs_signals:
        loaded_tags.append("Next Gen Stats")

    # 3. Expected Yards & Expected TDs (ff_opportunity Buy-Low Regression)
    ff = raw.get("ff_opp", pd.DataFrame())
    if not ff.empty:
        id_c = pick_col(ff, ["player_id", "gsis_id"])
        if id_c:
            rec_diff_c = pick_col(ff, ["rec_yards_gained_diff"])
            rush_diff_c = pick_col(ff, ["rush_yards_gained_diff"])
            td_exp_c = pick_col(ff, ["total_touchdown_exp", "rec_touchdown_exp"])
            td_act_c = pick_col(ff, ["total_touchdown", "rec_touchdown"])
            for pid, grp in ff.groupby(id_c):
                if len(grp) < 2:
                    continue
                rec_d = float(pd.to_numeric(grp[rec_diff_c], errors="coerce").mean() or 0.0) if rec_diff_c else 0.0
                rush_d = float(pd.to_numeric(grp[rush_diff_c], errors="coerce").mean() or 0.0) if rush_diff_c else 0.0
                # Negative diff (actual < expected) = Buy-Low positive regression!
                rec_mult = float(np.clip(1.0 + (-rec_d / 120.0), 0.94, 1.08))
                rush_mult = float(np.clip(1.0 + (-rush_d / 120.0), 0.94, 1.08))
                td_mult = 1.0
                if td_exp_c and td_act_c:
                    td_gap = float(
                        pd.to_numeric(grp[td_exp_c], errors="coerce").mean()
                        - pd.to_numeric(grp[td_act_c], errors="coerce").mean()
                    )
                    if not math.isnan(td_gap):
                        td_mult = float(np.clip(1.0 + td_gap * 0.25, 0.90, 1.14))
                tag = "Buy-Low xYds" if (rec_d <= -10 or rush_d <= -10) else ("Sell-High xYds" if (rec_d >= 14 or rush_d >= 14) else "")
                opp_signals[str(pid)] = {
                    "rec_mult": rec_mult, "rush_mult": rush_mult, "td_mult": td_mult, "tag": tag,
                }
            if opp_signals:
                loaded_tags.append("Expected Yds/TDs")

    return snap_signals, ngs_signals, opp_signals, loaded_tags

# =========================================================
# 7. MAIN WEEKLY BUNDLE BUILDER (CACHED BY SEASON, WEEK, WEIGHTS)
# =========================================================
def score_single_game(
    g: pd.Series,
    team_epa: pd.DataFrame,
    lg_epa: float,
    lg_rz: float,
    lg_ppg: float,
    lg_plays: float,
    wx: dict,
    ref_info: dict | None,
    weights: dict,
) -> dict:
    """Pure Colten Model scoring formula — shared by Live Week View AND Walk-Forward Backtester."""
    home, away = str(g["home_team"]), str(g["away_team"])
    h = team_epa.loc[home]
    a = team_epa.loc[away]

    # 1. Home Field + Altitude
    if str(g.get("location", "")) == "Neutral":
        hfa = 0.0
    else:
        hfa = 1.6 + (0.5 if home == "DEN" else 0.0)

    # 2. Rest & Short-Week Fatigue
    h_rest = float(g["home_rest"]) if pd.notna(g.get("home_rest")) else 7.0
    a_rest = float(g["away_rest"]) if pd.notna(g.get("away_rest")) else 7.0
    h_rest_adj = 1.1 if h_rest >= 13 else (0.5 if h_rest >= 10 else (-0.4 if h_rest <= 4 else 0.0))
    a_rest_adj = 1.1 if a_rest >= 13 else (0.5 if a_rest >= 10 else (-0.8 if a_rest <= 4 else 0.0))
    rest_diff = (h_rest_adj - a_rest_adj) * weights["rest_factor"]

    # 3. Turnover Luck Regression
    to_diff = float(h["to_reg_pts"] - a["to_reg_pts"]) * weights["turnover_reg"]

    # 4. Red-Zone Efficiency
    h_rz_pts = ((float(h["rz_off_td"]) + float(a["rz_def_td"])) / 2.0 - lg_rz) * 4.5 * weights["redzone_factor"]
    a_rz_pts = ((float(a["rz_off_td"]) + float(h["rz_def_td"])) / 2.0 - lg_rz) * 4.5 * weights["redzone_factor"]

    # 5. Trench Matchup Edge (OL Pressure Allowed vs Opp DL Pressure Generated)
    lg_pr = float(h["lg_press"]) if "lg_press" in h else 0.16
    h_trench = ((lg_pr - float(h["ol_press_allowed"])) + (float(h["dl_press_gen"]) - lg_pr))
    a_trench = ((lg_pr - float(a["ol_press_allowed"])) + (float(a["dl_press_gen"]) - lg_pr))
    trench_diff = float(np.clip((h_trench - a_trench) * 14.0, -2.0, 2.0)) * weights["trench_factor"]

    # 6. Special Teams & Field Position EPA
    st_diff = float(np.clip(float(h["st_epa_pg"]) - float(a["st_epa_pg"]), -2.0, 2.0)) * 0.65 * weights["special_teams"]

    # 7. Indoor-to-Outdoor Cold / Grass Travel Split
    away_is_dome = STADIUMS_2026.get(away, (0, 0, False, True))[2]
    home_is_grass = STADIUMS_2026.get(home, (0, 0, False, True))[3]
    dome_split_pts = 0.0
    if away_is_dome and (not wx["is_enclosed"]):
        if wx["temp"] <= 42.0 or wx["is_bad"]:
            dome_split_pts = (0.95 if home_is_grass else 0.65) * weights["weather_scale"]

    # 8. Weather Run-Game Spread Edge & Total Scoring Shift
    run_edge_home = (float(h["off_rush_blend"]) - float(a["def_rush_blend"])) - (float(a["off_rush_blend"]) - float(h["def_rush_blend"]))
    wx_spread_adj = float(np.clip(run_edge_home * 4.0, -1.0, 1.0)) * wx["run_spread_weight"]

    # 9. Pace & Referee Crew Total Adjustments
    avg_plays = float((h["plays_pg"] + a["plays_pg"]) / 2.0)
    pace_pts = float(np.clip((avg_plays - lg_plays) * 0.25, -2.2, 2.2))
    ref_tot_adj = (ref_info["total_adj"] * weights["ref_factor"]) if ref_info else 0.0

    # Combine Efficiency + All Colten Adjustments
    h_match_eff = 0.5 * (float(h["off_colten"]) + float(a["def_colten"]))
    a_match_eff = 0.5 * (float(a["off_colten"]) + float(h["def_colten"]))

    net_spread_extras = hfa + rest_diff + to_diff + trench_diff + st_diff + dome_split_pts + wx_spread_adj
    net_total_extras = wx["total_adj"] + pace_pts + ref_tot_adj

    home_pts = lg_ppg + (h_match_eff - lg_epa) * avg_plays + h_rz_pts + (net_spread_extras / 2.0) + (net_total_extras / 2.0)
    away_pts = lg_ppg + (a_match_eff - lg_epa) * avg_plays + a_rz_pts - (net_spread_extras / 2.0) + (net_total_extras / 2.0)

    is_div = bool(g.get("div_game") == 1)
    proj_total = max(24.0, home_pts + away_pts)
    raw_margin = home_pts - away_pts
    proj_margin = raw_margin * 0.90 if is_div else raw_margin
    home_pts = (proj_total + proj_margin) / 2.0
    away_pts = (proj_total - proj_margin) / 2.0

    return {
        "home_pts": home_pts, "away_pts": away_pts, "proj_margin": proj_margin, "proj_total": proj_total,
        "hfa": hfa, "rest_diff": rest_diff, "to_diff": to_diff, "trench_diff": trench_diff,
        "st_diff": st_diff, "dome_split_pts": dome_split_pts, "pace_pts": pace_pts,
        "ref_tot_adj": ref_tot_adj, "is_div": is_div, "avg_plays": avg_plays,
    }

@st.cache_data(ttl=3600, max_entries=2, show_spinner=False)
def compute_week_bundle(season: int, selected_week: int, weights_tuple: tuple, swaps_tuple: tuple = ()) -> dict:
    weights = tuple_to_weights(weights_tuple)
    raw = load_raw_nfl_data(season)
    pbp, sched, players = raw["pbp"], raw["sched"], raw["players"]
    if "season" in sched.columns:
        sched = sched[sched["season"] == season]
    reg_sched = sched[sched["game_type"] == "REG"].copy()
    completed = reg_sched.dropna(subset=["home_score", "away_score"])
    lg_ppg = float((completed["home_score"].mean() + completed["away_score"].mean()) / 2) if not completed.empty else 22.5

    team_meta = build_team_meta(raw["teams"])
    team_epa, lg_epa, lg_pass, lg_rush, lg_rz, lg_plays = build_colten_team_metrics(
        pbp, raw["pfr_pass"], raw["pfr_def"], weights
    )
    game_to_ref, ref_stats = build_referee_tendencies(raw["officials"], pbp, reg_sched)
    team_fd, rec_fd_games, qb_fd_yds = build_first_drive_metrics(pbp)
    active_team_map, ruled_out_ids, qb1_by_team, depth_rank_map, jersey_map, headshot_map, filter_status = (
        build_active_player_filters(raw["rosters"], raw["depth"], raw["injuries"], players)
    )
    players, qb1_by_team, ruled_out_ids, swap_notes, team_rosters, espn_inj_map = apply_live_injuries_and_swaps(
        players,
        raw.get("rosters", pd.DataFrame()),
        raw.get("depth", pd.DataFrame()),
        ruled_out_ids,
        qb1_by_team,
        active_team_map,
        swaps_tuple,
        selected_week,
    )
    snap_signals, ngs_signals, opp_signals, adv_tags = build_player_advanced_signals(raw)

    week_games = reg_sched[reg_sched["week"] == selected_week].copy()
    pregame_refs, extra_ref_stats = fetch_pregame_refs(season, selected_week, week_games, team_meta, ref_stats, game_to_ref)
    game_to_ref.update(pregame_refs)
    for rk, rv in extra_ref_stats.items():
        if not lookup_ref_stats(rk, ref_stats):
            ref_stats[rk] = rv
    espn_odds_map = fetch_espn_live_game_odds(selected_week)
    
    # Batched live weather fetch for outdoor games
    today_dt = datetime.now().date()
    outdoor_queries = []
    for _, g in week_games.iterrows():
        home, away = str(g["home_team"]), str(g["away_team"])
        roof_val = str(g.get("roof", "") or "").lower().strip()
        loc_val = str(g.get("location", "") or "").strip()
        is_completed = pd.notna(g.get("home_score"))
        st_info = STADIUMS_2026.get(home, (39.5, -98.35, False, True))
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

    live_wx_raw = fetch_week_weather_raw(tuple(outdoor_queries))
    games_list = []
    candidate_legs = []
    legs_by_game: dict[str, list[dict]] = {}
    player_legs_by_team: dict[str, list[dict]] = {}

    for _, g in week_games.iterrows():
        home, away = str(g["home_team"]), str(g["away_team"])
        if home not in team_epa.index or away not in team_epa.index:
            continue

        m_key = f"{away} @ {home}"
        gid = str(g.get("game_id", ""))
        legs_by_game[m_key] = []
        player_legs_by_team.setdefault(home, [])
        player_legs_by_team.setdefault(away, [])

        roof_val = str(g.get("roof", "") or "").lower().strip()
        st_info = STADIUMS_2026.get(home, (39.5, -98.35, False, True))
        is_enclosed = (roof_val in ("dome", "closed")) or (roof_val == "" and st_info[2])

        if is_enclosed:
            wx = interpret_weather_impact(True, None, None, 0, 0, 0, 0, "Dome", weights["weather_scale"])
        elif m_key in live_wx_raw:
            lw = live_wx_raw[m_key]
            wx = interpret_weather_impact(
                False, lw["temp"], lw["wind"], lw["precip_prob"], lw["precip_mm"],
                lw["snow_cm"], lw["wcode"], "Live Open-Meteo", weights["weather_scale"]
            )
        else:
            wx = interpret_weather_impact(
                False, g.get("temp", np.nan), g.get("wind", np.nan), 0, 0, 0, 0, "Schedule/Fallback", weights["weather_scale"]
            )

        ref_name = game_to_ref.get(gid, "")
        ref_info = lookup_ref_stats(ref_name, ref_stats) if ref_name else None

        sc = score_single_game(g, team_epa, lg_epa, lg_rz, lg_ppg, lg_plays, wx, ref_info, weights)
        home_pts, away_pts, proj_margin, proj_total = sc["home_pts"], sc["away_pts"], sc["proj_margin"], sc["proj_total"]
        h, a = team_epa.loc[home], team_epa.loc[away]

        # Build concise Factor Badges
        factors = []
        if wx["is_bad"]:
            factors.append(f"{wx['icon']} Wx {wx['total_adj']:+.1f} tot")
        if abs(sc["trench_diff"]) >= 0.45:
            tm = home if sc["trench_diff"] > 0 else away
            factors.append(f"🛡️ Trenches: {tm} +{abs(sc['trench_diff']):.1f}")
        if abs(sc["rest_diff"]) >= 0.4:
            tm = home if sc["rest_diff"] > 0 else away
            factors.append(f"🔋 Rest: {tm} +{abs(sc['rest_diff']):.1f}")
        if abs(sc["to_diff"]) >= 0.45:
            tm = home if sc["to_diff"] > 0 else away
            factors.append(f"🎲 TO Reg: {tm} +{abs(sc['to_diff']):.1f}")
        if abs(sc["st_diff"]) >= 0.45:
            tm = home if sc["st_diff"] > 0 else away
            factors.append(f"🦶 ST: {tm} +{abs(sc['st_diff']):.1f}")
        if sc["dome_split_pts"] >= 0.4:
            factors.append(f"🥶 Dome→Cold: {home} +{sc['dome_split_pts']:.1f}")
        if abs(sc["pace_pts"]) >= 0.65:
            factors.append(f"⏱️ Pace {sc['pace_pts']:+.1f} tot")
        if ref_info and abs(sc["ref_tot_adj"]) >= 0.35:
            factors.append(f"🦓 {ref_name.split()[-1]} {sc['ref_tot_adj']:+.1f}")
        if sc["is_div"]:
            factors.append("⚔️ Divisional")
        if not factors:
            factors.append("📊 SOS-Adj EPA + Success Rate")

        live_o = espn_odds_map.get(m_key, {}) if pd.isna(g.get("home_score")) else {}
        vegas_spread = live_o.get("spread_line", g.get("spread_line", np.nan))
        vegas_total = live_o.get("total_line", g.get("total_line", np.nan))
        home_ml_raw = live_o.get("home_moneyline", g.get("home_moneyline", np.nan))
        away_ml_raw = live_o.get("away_moneyline", g.get("away_moneyline", np.nan))

        model_home_win_p = norm_cdf(proj_margin / SPREAD_SD)
        model_away_win_p = 1.0 - model_home_win_p

        if pd.notna(home_ml_raw) and pd.notna(away_ml_raw):
            h_imp = american_to_implied_prob(int(home_ml_raw))
            a_imp = american_to_implied_prob(int(away_ml_raw))
            vegas_home_win_p = h_imp / (h_imp + a_imp)
            home_ml, away_ml = int(home_ml_raw), int(away_ml_raw)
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
            home_cover_p = away_cover_p = 0.50
            home_sp_label = f"{home} {-proj_margin:+.1f}"
            away_sp_label = f"{away} {proj_margin:+.1f}"

        if pd.notna(vegas_total):
            v_tot = float(vegas_total)
            over_p = norm_cdf((proj_total - v_tot) / TOTAL_SD)
            under_p = 1.0 - over_p
        else:
            v_tot = round(proj_total * 2) / 2
            over_p = under_p = 0.50

        fav_team = home if proj_margin >= 0 else away
        fav_row = h if proj_margin >= 0 else a
        dog_team = away if proj_margin >= 0 else home
        dog_row = a if proj_margin >= 0 else h

        if wx["is_bad"]:
            reason = f"Outdoor weather ({wx['label'].split('•')[0].strip()}) cuts scoring by {abs(wx['total_adj']):.1f} pts and favors the stronger ground attack."
        elif fav_row["off_pass_rank"] <= 10 and dog_row["def_pass_rank"] >= 20:
            reason = f"{fav_team}'s #{fav_row['off_pass_rank']} pass attack exploits {dog_team}'s #{dog_row['def_pass_rank']} pass defense."
        elif fav_row["off_rush_rank"] <= 10 and dog_row["def_rush_rank"] >= 20:
            reason = f"{fav_team}'s #{fav_row['off_rush_rank']} run game controls tempo against {dog_team}'s #{dog_row['def_rush_rank']} run defense."
        else:
            reason = f"{fav_team} (#{fav_row['off_rank']} Off / #{fav_row['def_rank']} Def) edges {dog_team} (#{dog_row['off_rank']} Off / #{dog_row['def_rank']} Def) in SOS-adjusted Colten efficiency."

        away_sp_leg = {
            "id": f"sp_{away}_{home}", "conflict_key": f"game_spread_{away}_{home}", "game": m_key, "team": away,
            "player_ids": [], "type_group": "game", "market": "Spread", "label": away_sp_label, "side": "away",
            "model_prob": away_cover_p, "book_odds": -110, "detail": f"Colten cover: {away_cover_p*100:.0f}%",
        }
        home_sp_leg = {
            "id": f"sp_{home}_{away}", "conflict_key": f"game_spread_{away}_{home}", "game": m_key, "team": home,
            "player_ids": [], "type_group": "game", "market": "Spread", "label": home_sp_label, "side": "home",
            "model_prob": home_cover_p, "book_odds": -110, "detail": f"Colten cover: {home_cover_p*100:.0f}%",
        }
        away_ml_leg = {
            "id": f"ml_{away}_{home}", "conflict_key": f"game_ml_{away}_{home}", "game": m_key, "team": away,
            "player_ids": [], "type_group": "game", "market": "Moneyline", "label": f"{away} ML", "side": "away",
            "model_prob": model_away_win_p, "book_odds": away_ml, "detail": f"Colten {model_away_win_p*100:.0f}% vs Vegas {vegas_away_win_p*100:.0f}%",
        }
        home_ml_leg = {
            "id": f"ml_{home}_{away}", "conflict_key": f"game_ml_{away}_{home}", "game": m_key, "team": home,
            "player_ids": [], "type_group": "game", "market": "Moneyline", "label": f"{home} ML", "side": "home",
            "model_prob": model_home_win_p, "book_odds": home_ml, "detail": f"Colten {model_home_win_p*100:.0f}% vs Vegas {vegas_home_win_p*100:.0f}%",
        }
        over_leg = {
            "id": f"tot_over_{away}_{home}", "conflict_key": f"game_total_{away}_{home}", "game": m_key, "team": home,
            "player_ids": [], "type_group": "game", "market": "Total", "label": f"{away}/{home} Over {v_tot:.1f}", "side": "over",
            "model_prob": over_p, "book_odds": -110, "detail": f"Colten projects {proj_total:.1f} pts ({over_p*100:.0f}% Over)",
        }
        under_leg = {
            "id": f"tot_under_{away}_{home}", "conflict_key": f"game_total_{away}_{home}", "game": m_key, "team": away,
            "player_ids": [], "type_group": "game", "market": "Total", "label": f"{away}/{home} Under {v_tot:.1f}", "side": "under",
            "model_prob": under_p, "book_odds": -110, "detail": f"Colten projects {proj_total:.1f} pts ({under_p*100:.0f}% Under)",
        }

        # Deep-dive breakdown payload for Game Center popup
        deep_dive = {
            "away_off_rk": int(a["off_rank"]), "away_def_rk": int(a["def_rank"]),
            "home_off_rk": int(h["off_rank"]), "home_def_rk": int(h["def_rank"]),
            "away_epa": float(a["off_epa_blend"]), "home_epa": float(h["off_epa_blend"]),
            "away_def_epa": float(a["def_epa_blend"]), "home_def_epa": float(h["def_epa_blend"]),
            "away_proe": float(a["proe"]) * 100, "home_proe": float(h["proe"]) * 100,
            "away_press_alw": float(a["ol_press_allowed"]) * 100, "home_press_alw": float(h["ol_press_allowed"]) * 100,
            "away_dl_press": float(a["dl_press_gen"]) * 100, "home_dl_press": float(h["dl_press_gen"]) * 100,
            "away_rz": float(a["rz_off_td"]) * 100, "home_rz": float(h["rz_off_td"]) * 100,
            "away_st": float(a["st_epa_pg"]), "home_st": float(h["st_epa_pg"]),
            "away_rest": int(g["away_rest"]) if pd.notna(g.get("away_rest")) else 7,
            "home_rest": int(g["home_rest"]) if pd.notna(g.get("home_rest")) else 7,
            "ref_name": ref_name or "TBD",
            "ref_info": ref_info,
            "breakdown": sc,
        }

        games_list.append({
            "matchup": m_key, "away": away, "home": home, "away_pts": away_pts, "home_pts": home_pts,
            "proj_margin": proj_margin, "proj_total": proj_total, "vegas_total": v_tot,
            "model_home_win_p": model_home_win_p, "model_away_win_p": model_away_win_p,
            "vegas_home_win_p": vegas_home_win_p, "vegas_away_win_p": vegas_away_win_p,
            "home_ml": home_ml, "away_ml": away_ml, "home_sp_label": home_sp_label, "away_sp_label": away_sp_label,
            "home_cover_p": home_cover_p, "away_cover_p": away_cover_p, "abs_spread_edge": abs(spread_edge),
            "over_p": over_p, "under_p": under_p, "reason": reason, "wx": wx, "factors": factors,
            "ref_info": ref_info, "deep_dive": deep_dive,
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

    # Prepare derived stat columns on player_stats
    team_col = pick_col(players, ["team", "recent_team"])
    name_col = pick_col(players, ["player_display_name", "player_name"])
    att_col = pick_col(players, ["attempts", "passing_attempts"])
    int_col = pick_col(players, ["passing_interceptions", "interceptions"])
    opp_col = pick_col(players, ["opponent_team", "opponent"])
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

    def get_prop_mult(
        pteam: str,
        opp_team: str,
        play_kind: str,
        wx: dict,
        team_margin: float,
        pace_ratio: float,
        ref_info: dict | None,
    ) -> float:
        base = 1.0
        if opp_team in team_epa.index:
            if play_kind == "pass":
                diff = team_epa.loc[opp_team, "def_pass_blend"] - lg_pass
            elif play_kind == "rush":
                diff = team_epa.loc[opp_team, "def_rush_blend"] - lg_rush
            else:
                diff = team_epa.loc[opp_team, "def_colten"] - lg_epa
            base = float(np.clip(1.0 + diff * 0.75, 0.85, 1.15))

        # Weather + Pace + Ref DPI + Implied Game-Script Shift
        if play_kind == "pass":
            base *= wx["pass_mult"]
            if ref_info:
                base *= (1.0 + (ref_info["pass_mult"] - 1.0) * weights["ref_factor"])
            # Trailing teams pass more; big favorites pass slightly less
            script = float(np.clip(-team_margin * 0.006, -0.055, 0.065)) * weights["game_script"]
            base *= (1.0 + script)
            # Trench pressure penalty for passing against elite pass rush
            if opp_team in team_epa.index and pteam in team_epa.index:
                pr_delta = float(team_epa.loc[opp_team, "dl_press_gen"] - team_epa.loc[pteam, "lg_press"])
                base *= float(np.clip(1.0 - pr_delta * 0.45 * weights["trench_factor"], 0.94, 1.05))
        elif play_kind == "rush":
            base *= wx["rush_mult"]
            script = float(np.clip(team_margin * 0.006, -0.06, 0.065)) * weights["game_script"]
            base *= (1.0 + script)
        else:
            base *= (0.5 * wx["pass_mult"] + 0.5 * wx["rush_mult"])

        # Pace factor (faster game = slightly more volume)
        base *= float(np.clip(0.5 + 0.5 * pace_ratio, 0.95, 1.06))
        return float(np.clip(base, 0.72, 1.24))

    props_by_game: dict[str, dict[str, list[dict]]] = {}
    td_scorers_by_game: dict[str, list[dict]] = {}
    td_combos_by_game: dict[str, list[dict]] = {}
    first_drive_by_game: dict[str, dict] = {}

    for g in games_list:
        away, home, m_key, wx = g["away"], g["home"], g["matchup"], g["wx"]
        ref_info = g["ref_info"]
        pace_ratio = g["deep_dive"]["breakdown"]["avg_plays"] / max(lg_plays, 55.0)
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
                "market": "1st Drive Score", "side": "over", "label": f"{off_tm} 1st Drive Score (Yes)",
                "model_prob": p_score, "book_odds": vigged_odds_from_prob(mkt_sc, vig=0.06),
                "detail": f"Off {off_sc*100:.0f}% vs {def_tm} Def {def_sc*100:.0f}% ({p_score*100:.0f}%)",
            }
            score_no = {
                "id": f"fd_score_{off_tm}_{def_tm}_no", "conflict_key": f"fd_score_{off_tm}_{def_tm}",
                "game": m_key, "team": off_tm, "player_ids": [], "type_group": "first_drive",
                "market": "1st Drive Score", "side": "under", "label": f"{off_tm} 1st Drive Score (No)",
                "model_prob": 1.0 - p_score, "book_odds": vigged_odds_from_prob(1.0 - mkt_sc, vig=0.06),
                "detail": f"Model Punt/Stop chance: {(1.0-p_score)*100:.0f}%",
            }
            td_yes = {
                "id": f"fd_td_{off_tm}_{def_tm}_yes", "conflict_key": f"fd_td_{off_tm}_{def_tm}",
                "game": m_key, "team": off_tm, "player_ids": [], "type_group": "first_drive",
                "market": "1st Drive TD", "side": "over", "label": f"{off_tm} 1st Drive TD (Yes)",
                "model_prob": p_td, "book_odds": vigged_odds_from_prob(mkt_td, vig=0.07),
                "detail": f"Off TD {off_td*100:.0f}% vs {def_tm} Allowed {def_td*100:.0f}% ({p_td*100:.0f}%)",
            }
            team_fd_cards.append({
                "team": off_tm, "opp": def_tm, "p_score": p_score, "p_td": p_td,
                "off_sc": off_sc, "def_sc": def_sc, "score_yes": score_yes, "score_no": score_no, "td_yes": td_yes,
            })
            for l_cand in [score_yes, score_no, td_yes]:
                c = dict(l_cand)
                c["ev"] = c["model_prob"] * american_to_decimal(c["book_odds"]) - 1.0
                legs_by_game[m_key].append(c)
                if c["ev"] >= 0.01 and c["model_prob"] >= 0.34:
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
            team_margin = g["proj_margin"] if pteam == home else -g["proj_margin"]
            snap_info = snap_signals.get((norm_name(pname), pteam), {})
            ngs_info = ngs_signals.get(pid, {})
            opp_info = opp_signals.get(pid, {})

            active_roster_groups.append({
                "pid": pid, "player": pname, "team": pteam, "opp": opp, "pos": ppos,
                "role_tag": role_tag, "jersey": jersey_map.get(pid, ""), "headshot": headshot_map.get(pid, ""),
                "team_margin": team_margin, "snap": snap_info, "ngs": ngs_info, "opp_sig": opp_info, "grp": grp,
            })

        rec_w = weights["recent_form"]
        ngs_w = weights["ngs_opp_props"]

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
                    raw_s, raw_l4 = float(vals.mean()), float(vals.tail(4).mean())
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
                    season_avg, last4_avg = float(vals.mean()), float(vals.tail(4).mean())

                if season_avg < min_avg:
                    continue

                mult = get_prop_mult(pinfo["team"], pinfo["opp"], kind, wx, pinfo["team_margin"], pace_ratio, ref_info)

                # Layer Snap Trends + Next Gen Stats + Expected Yards Buy-Low signals
                sig_tags = []
                adv_mult = 1.0
                if pinfo["snap"] and pinfo["pos"] != "QB":
                    s_m = pinfo["snap"]["mult"]
                    adv_mult *= (1.0 + (s_m - 1.0) * ngs_w)
                    if abs(pinfo["snap"]["delta"]) >= 0.08:
                        sig_tags.append(f"Snaps {pinfo['snap']['last2']*100:.0f}% ({pinfo['snap']['delta']*100:+.0f}%)")
                if pinfo["ngs"]:
                    if pinfo["pos"] == "QB" and "pass_mult" in pinfo["ngs"]:
                        adv_mult *= (1.0 + (pinfo["ngs"]["pass_mult"] - 1.0) * ngs_w)
                        if pinfo["ngs"].get("pass_tag"):
                            sig_tags.append(pinfo["ngs"]["pass_tag"])
                    elif kind == "rush" and "rush_mult" in pinfo["ngs"]:
                        adv_mult *= (1.0 + (pinfo["ngs"]["rush_mult"] - 1.0) * ngs_w)
                        if pinfo["ngs"].get("rush_tag"):
                            sig_tags.append(pinfo["ngs"]["rush_tag"])
                    elif "rec_mult" in pinfo["ngs"]:
                        adv_mult *= (1.0 + (pinfo["ngs"]["rec_mult"] - 1.0) * ngs_w)
                        if pinfo["ngs"].get("rec_tag"):
                            sig_tags.append(pinfo["ngs"]["rec_tag"])
                if pinfo["opp_sig"]:
                    om = pinfo["opp_sig"]["rush_mult"] if kind == "rush" else pinfo["opp_sig"]["rec_mult"]
                    adv_mult *= (1.0 + (om - 1.0) * ngs_w)
                    if pinfo["opp_sig"].get("tag"):
                        sig_tags.append(pinfo["opp_sig"]["tag"])

                tot_mult = float(np.clip(mult * adv_mult, 0.72, 1.28))
                if stat_col == "passing_interceptions" and wx["is_bad"]:
                    tot_mult = min(1.24, 1.0 + (1.0 - wx["pass_mult"]) * 0.85)

                proj = ((1.0 - rec_w) * season_avg + rec_w * last4_avg) * tot_mult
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

                # Last-5 game values & opponent labels for Props.cash mini-bar charts
                tail5 = grp.tail(5)
                last5_vals = [round(float(v), 1) for v in tail5[stat_col].tolist()]
                last5_lbls = (
                    [str(o) for o in tail5[opp_col].fillna("").tolist()]
                    if opp_col
                    else [f"W{int(w)}" for w in tail5["week"].tolist()]
                )

                conflict_key = f"prop_{pinfo['pid']}_{plabel}"
                prop_meta = {
                    "player": pinfo["player"], "prop_label": plabel, "proj": proj,
                    "season_avg": season_avg, "std": std_val, "est_line": est_line,
                    "dist_type": dist_type, "is_1st_drive": False,
                }
                over_leg = {
                    "id": f"prop_{pinfo['pid']}_{plabel}_Over", "conflict_key": conflict_key, "game": m_key,
                    "team": pinfo["team"], "player_ids": [pinfo["pid"]], "type_group": "prop", "market": plabel,
                    "side": "over", "line": est_line, "prop_meta": prop_meta,
                    "label": f"{pinfo['player']} Over {est_line} {plabel}",
                    "model_prob": p_over, "book_odds": over_odds, "detail": f"Colten proj {proj:.1f} ({p_over*100:.0f}% Over)",
                }
                under_leg = {
                    "id": f"prop_{pinfo['pid']}_{plabel}_Under", "conflict_key": conflict_key, "game": m_key,
                    "team": pinfo["team"], "player_ids": [pinfo["pid"]], "type_group": "prop", "market": plabel,
                    "side": "under", "line": est_line, "prop_meta": prop_meta,
                    "label": f"{pinfo['player']} Under {est_line} {plabel}",
                    "model_prob": p_under, "book_odds": under_odds, "detail": f"Colten proj {proj:.1f} ({p_under*100:.0f}% Under)",
                }

                rows.append({
                    "player_id": pinfo["pid"], "player": pinfo["player"], "team": pinfo["team"], "opp": pinfo["opp"],
                    "pos": pinfo["pos"], "role_tag": pinfo["role_tag"], "jersey": pinfo["jersey"],
                    "headshot": pinfo["headshot"], "prop_label": plabel, "dist_type": dist_type,
                    "conflict_key": conflict_key, "proj": proj, "est_line": est_line, "season_avg": season_avg,
                    "last4_avg": last4_avg, "std": std_val, "mult_pct": (tot_mult - 1.0) * 100.0,
                    "p_over": p_over, "p_under": p_under, "over_odds": over_odds, "under_odds": under_odds,
                    "history": vals.tolist(), "last5_vals": last5_vals, "last5_lbls": last5_lbls,
                    "sig_tags": sig_tags[:3], "over_leg": over_leg, "under_leg": under_leg,
                })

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

        # --- B. ANYTIME TD & 2+ TDs ---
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
            mult = get_prop_mult(pinfo["team"], pinfo["opp"], kind, wx, pinfo["team_margin"], pace_ratio, ref_info)
            tm_rz = float(team_epa.loc[pinfo["team"], "rz_off_td"]) if pinfo["team"] in team_epa.index else lg_rz
            opp_rz = float(team_epa.loc[pinfo["opp"], "rz_def_td"]) if pinfo["opp"] in team_epa.index else lg_rz
            rz_mult = float(np.clip(1.0 + ((tm_rz + opp_rz) / 2.0 - lg_rz) * 0.65 * weights["redzone_factor"], 0.88, 1.15))
            td_opp_m = 1.0 + (pinfo["opp_sig"].get("td_mult", 1.0) - 1.0) * ngs_w if pinfo["opp_sig"] else 1.0

            lam = max(((1.0 - rec_w) * season_td_pg + rec_w * last4_td_pg) * mult * rz_mult * td_opp_m, 0.08)
            p_atd = float(np.clip(poisson_ge_1(lam), 0.10, 0.80))
            p_2td = float(np.clip(poisson_ge_2(lam), 0.02, 0.48))

            mkt_atd = float(np.clip(poisson_ge_1(max(season_td_pg, 0.10)), 0.10, 0.76))
            mkt_2td = float(np.clip(poisson_ge_2(max(season_td_pg, 0.10)), 0.02, 0.42))
            atd_odds = vigged_odds_from_prob(mkt_atd, vig=0.07)
            two_td_odds = vigged_odds_from_prob(mkt_2td, vig=0.09)

            tail5 = grp.tail(5)
            last5_tds = [int(v) for v in tail5["anytime_tds"].tolist()]
            last5_lbls = [str(o) for o in tail5[opp_col].fillna("").tolist()] if opp_col else [f"W{int(w)}" for w in tail5["week"].tolist()]

            atd_leg = {
                "id": f"atd_{pinfo['pid']}", "conflict_key": f"td_{pinfo['pid']}", "game": m_key,
                "team": pinfo["team"], "player_ids": [pinfo["pid"]], "type_group": "td", "market": "Anytime TD",
                "side": "over", "label": f"{pinfo['player']} Anytime TD", "model_prob": p_atd, "book_odds": atd_odds,
                "detail": f"Colten {p_atd*100:.0f}% • {season_td_pg:.2f} TD/g (L4: {last4_td_pg:.2f})",
            }
            two_td_leg = {
                "id": f"td2_{pinfo['pid']}", "conflict_key": f"td_{pinfo['pid']}", "game": m_key,
                "team": pinfo["team"], "player_ids": [pinfo["pid"]], "type_group": "td", "market": "2+ TDs",
                "side": "over", "label": f"{pinfo['player']} 2+ TDs", "model_prob": p_2td, "book_odds": two_td_odds,
                "detail": f"Colten {p_2td*100:.0f}% • Fair {format_odds(prob_to_american(p_2td))}",
            }

            td_cards.append({
                "player_id": pinfo["pid"], "player": pinfo["player"], "team": pinfo["team"], "opp": pinfo["opp"],
                "pos": pinfo["pos"], "role_tag": pinfo["role_tag"], "jersey": pinfo["jersey"],
                "headshot": pinfo["headshot"], "lam": lam, "season_td_pg": season_td_pg,
                "last4_td_pg": last4_td_pg, "total_tds": int(td_vals.sum()), "games_played": len(td_vals),
                "mult_pct": (mult * rz_mult * td_opp_m - 1.0) * 100.0, "p_atd": p_atd, "p_2td": p_2td,
                "atd_odds": atd_odds, "two_td_odds": two_td_odds, "last5_vals": last5_tds, "last5_lbls": last5_lbls,
                "atd_leg": atd_leg, "two_td_leg": two_td_leg,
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
                "market": "Combined TDs", "side": "over", "label": f"{p1['player']} + {p2['player']} Combined 2+ TDs",
                "model_prob": p_comb_2, "book_odds": comb_2_odds, "detail": f"Expected {lam_sum:.2f} combined TDs ({p_comb_2*100:.0f}%)",
            }
            both_1_leg = {
                "id": f"both1td_{p1['player_id']}_{p2['player_id']}", "conflict_key": ckey, "game": m_key,
                "team": p1["team"], "player_ids": [p1["player_id"], p2["player_id"]], "type_group": "td_combo",
                "market": "Both Score TD", "side": "over", "label": f"{p1['player']} & {p2['player']} Both Score TD",
                "model_prob": p_both_1, "book_odds": both_1_odds, "detail": f"Colten {p_both_1*100:.0f}% • Fair {format_odds(prob_to_american(p_both_1))}",
            }
            combo_cards.append({
                "tag": tag, "p1": p1, "p2": p2, "lam_sum": lam_sum, "p_comb_2": p_comb_2, "p_both_1": p_both_1,
                "comb_2_odds": comb_2_odds, "both_1_odds": both_1_odds, "comb_2_leg": comb_2_leg, "both_1_leg": both_1_leg,
            })

            c2 = dict(comb_2_leg)
            c2["ev"] = p_comb_2 * american_to_decimal(comb_2_odds) - 1.0
            legs_by_game[m_key].append(c2)
            if same_team:
                player_legs_by_team[p1["team"]].append(c2)
            if p_comb_2 >= 0.36 and c2["ev"] >= 0.0:
                candidate_legs.append(c2)

        td_combos_by_game[m_key] = combo_cards

        # --- D. PLAYER 1ST-DRIVE PROPS ---
        for pinfo in active_roster_groups:
            grp = pinfo["grp"]
            n_g = len(grp)
            if pinfo["pos"] in ("WR", "TE", "RB") and n_g >= 3 and grp["receptions"].mean() >= 2.5:
                fd_hits = rec_fd_games.get(pinfo["pid"], 0)
                raw_rate = min(fd_hits / n_g, 0.90)
                mult = get_prop_mult(pinfo["team"], pinfo["opp"], "pass", wx, pinfo["team_margin"], pace_ratio, ref_info)
                p_fd_rec = float(np.clip(((fd_hits + 0.8) / (n_g + 2.5)) * mult, 0.14, 0.78))
                mkt_rate = float(np.clip((fd_hits + 1.0) / (n_g + 3.0), 0.16, 0.74))
                yes_odds = vigged_odds_from_prob(mkt_rate, vig=0.06)
                no_odds = vigged_odds_from_prob(1.0 - mkt_rate, vig=0.06)
                ckey = f"fd_rec_{pinfo['pid']}"

                yes_leg = {
                    "id": f"fd_rec_{pinfo['pid']}_yes", "conflict_key": ckey, "game": m_key, "team": pinfo["team"],
                    "player_ids": [pinfo["pid"]], "type_group": "first_drive", "market": "1st Drive Rec", "side": "over",
                    "label": f"{pinfo['player']} 1st Drive 1+ Rec", "model_prob": p_fd_rec, "book_odds": yes_odds,
                    "detail": f"Hit {fd_hits}/{n_g} gms ({raw_rate*100:.0f}%) • Colten {p_fd_rec*100:.0f}%",
                }
                no_leg = {
                    "id": f"fd_rec_{pinfo['pid']}_no", "conflict_key": ckey, "game": m_key, "team": pinfo["team"],
                    "player_ids": [pinfo["pid"]], "type_group": "first_drive", "market": "1st Drive Rec", "side": "under",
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
                    mult = get_prop_mult(pinfo["team"], pinfo["opp"], "pass", wx, pinfo["team_margin"], pace_ratio, ref_info)
                    proj_fd_y = avg_fd_y * mult
                    line_fd_y = max(math.floor(avg_fd_y) + 0.5, 14.5)
                    p_ov = float(np.clip(norm_cdf((proj_fd_y - line_fd_y) / std_fd_y), 0.20, 0.80))
                    p_un = 1.0 - p_ov
                    ckey = f"fd_qbyds_{pinfo['pid']}"
                    qb_fd_meta = {
                        "player": pinfo["player"], "prop_label": "Pass Yds", "proj": proj_fd_y,
                        "season_avg": avg_fd_y, "std": std_fd_y, "est_line": line_fd_y,
                        "dist_type": "norm", "is_1st_drive": True,
                    }
                    ov_leg = {
                        "id": f"fd_qbyds_{pinfo['pid']}_ov", "conflict_key": ckey, "game": m_key, "team": pinfo["team"],
                        "player_ids": [pinfo["pid"]], "type_group": "first_drive", "market": "1st Drive Pass Yds",
                        "side": "over", "line": line_fd_y, "prop_meta": qb_fd_meta,
                        "label": f"{pinfo['player']} 1st Drive Over {line_fd_y} Pass Yds", "model_prob": p_ov,
                        "book_odds": -115, "detail": f"Avg {avg_fd_y:.1f} yds on 1st drive • Proj {proj_fd_y:.1f}",
                    }
                    un_leg = {
                        "id": f"fd_qbyds_{pinfo['pid']}_un", "conflict_key": ckey, "game": m_key, "team": pinfo["team"],
                        "player_ids": [pinfo["pid"]], "type_group": "first_drive", "market": "1st Drive Pass Yds",
                        "side": "under", "line": line_fd_y, "prop_meta": qb_fd_meta,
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



        feed_labels = {
        "pbp": "Play-by-Play (EPA / Success / ST / 1st Drive)",
        "sched": "Schedules & Vegas Lines",
        "players": "Weekly Player Stats",
        "teams": "Team Logos & Colors",
        "rosters": "Active Rosters & Jerseys",
        "depth": "Depth Charts (QB1 / Skill)",
        "injuries": "Injury Report (Out / Doubtful)",
        "snaps": "Snap Count Trends",
        "ngs_pass": "Next Gen Stats (Passing CPOE)",
        "ngs_rec": "Next Gen Stats (WR Separation)",
        "ngs_rush": "Next Gen Stats (RB RYOE)",
        "pfr_pass": "PFR Trenches (OL Pressure)",
        "pfr_def": "PFR Trenches (DL Pressure)",
        "officials": "Referee Crew Assignments",
        "ff_opp": "Expected Yards/TDs (ff_opp)",
    }

    feed_health = []
    for fkey, flabel in feed_labels.items():
        fdf = raw.get(fkey, pd.DataFrame())
        n_rows = len(fdf) if isinstance(fdf, pd.DataFrame) else 0
        if n_rows > 0:
            wk_info = ""
            if "week" in fdf.columns and fdf["week"].notna().any():
                wk_info = f"Latest Wk {int(pd.to_numeric(fdf['week'], errors='coerce').max())}"
            feed_health.append({"Feed": flabel, "Status": "✅ LIVE", "Rows": n_rows, "Info": wk_info or "Loaded"})
        elif fkey in _FEED_ERRORS:
            feed_health.append({"Feed": flabel, "Status": "❌ ERROR", "Rows": 0, "Info": _FEED_ERRORS[fkey]})
        else:
            feed_health.append({"Feed": flabel, "Status": "⚠️ EMPTY", "Rows": 0, "Info": "0 rows returned (upstream lag)"})

    feed_health.append({
        "Feed": "Live Stadium Weather (Open-Meteo / NWS)",
        "Status": "✅ LIVE" if live_wx_raw else ("ℹ️ DOME/PAST" if not outdoor_queries else "⚠️ FALLBACK"),
        "Rows": len(live_wx_raw),
        "Info": f"{len(live_wx_raw)}/{len(outdoor_queries)} outdoor games matched",
    })

    feed_health.append({
        "Feed": "Pre-Game Referee Assignments",
        "Status": "✅ LIVE" if pregame_refs or any(g["deep_dive"]["ref_name"] != "TBD" for g in games_list) else "⚠️ PENDING",
        "Rows": sum(1 for g in games_list if g["deep_dive"]["ref_name"] != "TBD"),
        "Info": _LAST_REF_NOTE or f"{len(ref_stats)} crews rated",
    })
    
    feed_health.append({
        "Feed": "Live Game Lines (ESPN / DraftKings)",
        "Status": "✅ LIVE" if espn_odds_map else "ℹ️ SCHEDULE LINES",
        "Rows": len(espn_odds_map),
        "Info": f"{len(espn_odds_map)}/{len(games_list)} upcoming games synced" if espn_odds_map else "Using nflverse lines",
    })
    
     feed_health.append({
     "Feed": "Live Injuries (ESPN Free API)",
     "Status": "✅ LIVE" if espn_inj_map else "⚠️ FALLBACK",
     "Rows": sum(len(v) for v in espn_inj_map.values()),
     "Info": f"{len(swap_notes)} active starter swap(s)" if swap_notes else "Synced Out/IR/Doubtful",
    })

    n_gm = len(games_list)
    def _audit_row(name: str, vals: list[float], unit: str = "pts", extra: str = "") -> dict:
        moved = [v for v in vals if v >= 0.05]
        return {
            "Parameter": name,
            "Status": "✅ ACTIVE" if moved else "⚪ NEUTRAL",
            "Impacted": f"{len(moved)}/{n_gm} games",
            "Max Shift": f"{max(moved):.1f} {unit}" if moved else (extra or "0.0"),
        }

    param_audit = [
        {"Parameter": "SOS-Adj EPA + Success Rate (Garbage Filtered)", "Status": "✅ ACTIVE" if not team_epa.empty else "❌ OFF", "Impacted": f"{len(team_epa)} teams", "Max Shift": f"{n_gm} matchups"},
        _audit_row("Outdoor Weather (Rain/Snow/Wind/Cold)", [abs(g["wx"]["total_adj"]) for g in games_list], "pts tot"),
        _audit_row("Dome-to-Cold Grass Split", [abs(g["deep_dive"]["breakdown"]["dome_split_pts"]) for g in games_list], "pts"),
        _audit_row("Trench Matchups (OL vs DL Pressure)", [abs(g["deep_dive"]["breakdown"]["trench_diff"]) for g in games_list], "pts"),
        _audit_row("Turnover Luck Regression", [abs(g["deep_dive"]["breakdown"]["to_diff"]) for g in games_list], "pts"),
        _audit_row("Rest & Short-Week Fatigue", [abs(g["deep_dive"]["breakdown"]["rest_diff"]) for g in games_list], "pts"),
        _audit_row("Special Teams & Field Position EPA", [abs(g["deep_dive"]["breakdown"]["st_diff"]) for g in games_list], "pts"),
        _audit_row("Neutral Pace Adjustment", [abs(g["deep_dive"]["breakdown"]["pace_pts"]) for g in games_list], "pts tot"),
        _audit_row("Referee Crew Tendencies", [abs(g["deep_dive"]["breakdown"]["ref_tot_adj"]) for g in games_list], "pts tot", extra="Refs TBD"),
        {"Parameter": "Divisional Spread Tightener", "Status": "✅ ACTIVE" if any(g["deep_dive"]["breakdown"]["is_div"] for g in games_list) else "⚪ NONE", "Impacted": f"{sum(1 for g in games_list if g['deep_dive']['breakdown']['is_div'])}/{n_gm} games", "Max Shift": "-10% margin"},
        {"Parameter": "Active Roster / Injury / QB1 Lock", "Status": "✅ ACTIVE" if active_team_map else "⚠️ FALLBACK", "Impacted": f"{len(qb1_by_team)} QB1s locked", "Max Shift": f"{len(ruled_out_ids)} excluded"},
        {"Parameter": "Snap Count Trends", "Status": "✅ ACTIVE" if snap_signals else "⚠️ EMPTY", "Impacted": f"{len(snap_signals)} players", "Max Shift": "±12% cap"},
        {"Parameter": "Next Gen Stats (CPOE / Sep / RYOE)", "Status": "✅ ACTIVE" if ngs_signals else "⚠️ EMPTY", "Impacted": f"{len(ngs_signals)} players", "Max Shift": "±8% cap"},
        {"Parameter": "Expected Yds/TDs Buy-Low (ff_opp)", "Status": "✅ ACTIVE" if opp_signals else "⚠️ EMPTY", "Impacted": f"{len(opp_signals)} players", "Max Shift": "±14% cap"},
    ]

    wx_tag = f"Live Weather ({len(live_wx_raw)} outdoor)" if live_wx_raw else "Roof & Weather"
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
        "feed_health": feed_health,
        "param_audit": param_audit,
        "team_rosters": team_rosters,
        "swap_notes": swap_notes,
        "filter_note": " + ".join(filter_status + adv_tags + [wx_tag]),
    }
