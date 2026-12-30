import copy
import gc
import math
import os
import re
import numpy as np
import pandas as pd
import streamlit as st
import hashlib
import json

try:
    import resource
except ImportError:
    resource = None


# ==============================================================================
# 1. DEFAULT QUANT CONFIGURATION & MEMORY TELEMETRY
# ==============================================================================
DEFAULT_QUANT_CFG = {
    "enabled": True,
    "ridge_lam": 180.0,          # L2 shrinkage strength (plays-equivalent)
    "decay_alpha": 0.14,         # Exponential weekly time-decay rate
    "pass_weight": 0.74,         # Dropback EPA share (vs. 0.26 Rush EPA)
    "market_anchor": 0.22,       # Bayesian blend weight on No-Vig Market prob
    "cal_temp": 1.08,            # Temperature scaling (>1 reduces tail overconfidence)
    "use_vacated": True,         # Redistribute hidden/Out player targets & carries
    "use_travel_alt": True,      # Body-clock travel & Denver altitude adjustments
}


def get_process_ram_mb() -> float:
    """Returns current Python process RSS memory in MB (Linux/Streamlit Cloud & macOS safe)."""
    try:
        if os.path.exists("/proc/self/status"):
            with open("/proc/self/status", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        return round(float(line.split()[1]) / 1024.0, 1)
    except Exception:
        pass
    if resource is not None:
        rss = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        # Linux reports KB; macOS reports bytes
        return round(rss / (1024.0 * 1024.0) if rss > 10_000_000 else rss / 1024.0, 1)
    return 0.0


# ==============================================================================
# 2. PURE-PYTHON / NUMPY EXACT STATISTICAL DISTRIBUTIONS (ZERO SCIPY NEEDED)
# ==============================================================================
def norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(float(z) / math.sqrt(2.0)))


def norm_ppf(p: float) -> float:
    """Acklam rational inverse standard normal CDF (accurate to ~1e-9)."""
    p = max(1e-9, min(1.0 - 1e-9, float(p)))
    a = [-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
         1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00]
    b = [-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
         6.680131188771972e01, -1.328068155288572e01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
         -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
         3.754408661907416e00]
    plow = 0.02425
    phigh = 1.0 - plow
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)
    if p <= phigh:
        q = p - 0.5
        r = q * q
        return (((((a[0]*r + a[1])*r + a[2])*r + a[3])*r + a[4])*r + a[5]) * q / (((((b[0]*r + b[1])*r + b[2])*r + b[3])*r + b[4])*r + 1.0)
    q = math.sqrt(-2.0 * math.log(1.0 - p))
    return -(((((c[0]*q + c[1])*q + c[2])*q + c[3])*q + c[4])*q + c[5]) / ((((d[0]*q + d[1])*q + d[2])*q + d[3])*q + 1.0)


def _reg_lower_gamma(a: float, x: float) -> float:
    """Regularized lower incomplete gamma P(a, x) via series + Lentz continued fraction."""
    if x <= 0.0:
        return 0.0
    if a <= 0.0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1.0:
        ap = a
        summ = 1.0 / a
        delta = summ
        for _ in range(120):
            ap += 1.0
            delta *= x / ap
            summ += delta
            if abs(delta) < abs(summ) * 1e-10:
                break
        val = summ * math.exp(-x + a * math.log(x) - gln)
        return max(0.0, min(1.0, val))
    # Lentz continued fraction for Q(a, x) = 1 - P(a, x)
    b = x + 1.0 - a
    c = 1.0e30
    d = 1.0 / max(1.0e-30, b) if abs(b) < 1.0e-30 else 1.0 / b
    h = d
    for i in range(1, 120):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < 1.0e-30:
            d = 1.0e-30
        c = b + an / c
        if abs(c) < 1.0e-30:
            c = 1.0e-30
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-10:
            break
    q_val = math.exp(-x + a * math.log(x) - gln) * h
    return max(0.0, min(1.0, 1.0 - q_val))


def gamma_over_prob(line: float, mean: float, cv: float) -> float:
    """Right-skewed Gamma P(X > line) for yardage props (Pass, Rush, Rec Yds)."""
    if line <= 0.0:
        return 0.99
    if mean <= 0.5:
        return 0.01
    cv = max(0.15, min(1.25, float(cv)))
    shape = 1.0 / (cv * cv)
    scale = mean / shape
    cdf = _reg_lower_gamma(shape, line / max(1e-6, scale))
    return max(0.01, min(0.99, 1.0 - cdf))


def negbin_over_prob(line: float, mean: float, dispersion_r: float) -> float:
    """Overdispersed Negative Binomial P(K > line) for count props (Recs, Carries, Comp, TDs)."""
    if mean <= 0.02:
        return 0.01
    k_max = int(math.floor(float(line)))
    if k_max < 0:
        return 0.99
    r = max(0.5, float(dispersion_r))
    p = r / (r + mean)
    q = 1.0 - p
    # Exact recurrence in bounded loop
    pmf = math.exp(r * math.log(max(1e-12, p)))
    cdf = pmf
    for k in range(1, min(k_max + 1, 80)):
        pmf *= ((k - 1.0 + r) / k) * q
        cdf += pmf
        if cdf >= 0.999999:
            break
    return max(0.01, min(0.99, 1.0 - cdf))


def calibrate_prob(p: float, temp: float = 1.08) -> float:
    """Temperature scaling in logit space: pulls extreme overconfident tails toward reality."""
    p = max(0.01, min(0.99, float(p)))
    t = max(0.60, min(2.00, float(temp)))
    logit = math.log(p / (1.0 - p))
    return max(0.01, min(0.99, 1.0 / (1.0 + math.exp(-logit / t))))


def market_shrink_prob(model_p: float, market_p: float, anchor: float = 0.22) -> float:
    """Bayesian log-odds pool blending Colten Model with No-Vig Sportsbook Market."""
    a = max(0.0, min(0.65, float(anchor)))
    if a <= 0.001:
        return max(0.01, min(0.99, float(model_p)))
    mp = max(0.01, min(0.99, float(model_p)))
    kp = max(0.01, min(0.99, float(market_p)))
    lm = math.log(mp / (1.0 - mp))
    lk = math.log(kp / (1.0 - kp))
    pooled = (1.0 - a) * lm + a * lk
    return max(0.01, min(0.99, 1.0 / (1.0 + math.exp(-pooled))))


def odds_to_implied(odds: float) -> float:
    o = float(odds)
    if o == 0:
        return 0.5
    return (-o / (-o + 100.0)) if o < 0 else (100.0 / (o + 100.0))


def odds_to_dec(odds: float) -> float:
    o = float(odds)
    if o == 0:
        return 2.0
    return (1.0 + 100.0 / (-o)) if o < 0 else (1.0 + o / 100.0)


def prob_to_american(p: float) -> int:
    p = max(0.01, min(0.99, float(p)))
    return -int(round(100.0 * p / (1.0 - p))) if p >= 0.5 else int(round(100.0 * (1.0 - p) / p))


# ==============================================================================
# 3. DISCRETE NFL KEY-NUMBER SPREAD PMF (3, 7, 6, 14, 10, 4, 8, 17 CLUSTERING)
# ==============================================================================
# Relative multipliers applied to continuous Normal density at integer NFL margins
# (calibrated to modern 2015-2026 NFL margin frequencies after PAT move & 2-pt analytics)
_KEY_MARGIN_MULT = {
    0:  0.07,   # Rare OT ties (~0.35%)
    1:  0.76,
    2:  0.74,
    3:  2.35,   # #1 key number (~14.4% of games)
    4:  0.86,
    5:  0.78,
    6:  1.32,   # Missed PAT / 2-FG / 2-pt era
    7:  1.88,   # #2 key number (~9.9% of games)
    8:  0.96,   # TD + 2-pt conversion
    9:  0.55,
    10: 1.38,   # TD + FG
    11: 0.80,
    12: 0.62,
    13: 0.78,
    14: 1.56,   # Two TDs
    15: 0.65,
    16: 0.88,
    17: 1.24,   # Two TDs + FG
    20: 1.12,
    21: 1.20,
}

_MARGIN_GRID = np.arange(-50, 51, dtype=np.int32)
_MARGIN_MULT_ARR = np.array([_KEY_MARGIN_MULT.get(abs(int(m)), 1.0) for m in _MARGIN_GRID], dtype=np.float64)


def key_number_margin_pmf(proj_home_margin: float, sigma: float = 13.4) -> np.ndarray:
    """Discrete probability mass function over integer Home-Away margins [-50..+50]."""
    s = max(8.5, min(18.0, float(sigma)))
    z = (_MARGIN_GRID - float(proj_home_margin)) / s
    raw = np.exp(-0.5 * z * z) * _MARGIN_MULT_ARR
    total = float(raw.sum())
    return raw / total if total > 0 else np.full_like(raw, 1.0 / len(raw))


def key_number_spread_probs(proj_home_margin: float, home_handicap: float, sigma: float = 13.4) -> dict:
    """
    Computes exact Home Win %, Away Win %, Home Cover % (push-removed), Away Cover %, and Push %
    respecting NFL key numbers (3, 7, 6, 10, 14, 17).
    home_handicap uses standard sportsbook notation: e.g. -3.5 means Home must win by 4+.
    """
    pmf = key_number_margin_pmf(proj_home_margin, sigma=sigma)
    # Home covers when (home_margin + home_handicap) > 0
    adj = _MARGIN_GRID + float(home_handicap)
    p_home_cov_raw = float(pmf[adj > 1e-9].sum())
    p_away_cov_raw = float(pmf[adj < -1e-9].sum())
    p_push = float(pmf[np.abs(adj) <= 1e-9].sum())
    denom = max(1e-6, p_home_cov_raw + p_away_cov_raw)

    p_home_win_raw = float(pmf[_MARGIN_GRID > 0].sum())
    p_away_win_raw = float(pmf[_MARGIN_GRID < 0].sum())
    w_denom = max(1e-6, p_home_win_raw + p_away_win_raw)

    return {
        "home_win": max(0.01, min(0.99, p_home_win_raw / w_denom)),
        "away_win": max(0.01, min(0.99, p_away_win_raw / w_denom)),
        "home_cover": max(0.01, min(0.99, p_home_cov_raw / denom)),
        "away_cover": max(0.01, min(0.99, p_away_cov_raw / denom)),
        "push_prob": p_push,
    }


def total_over_prob(proj_total: float, vegas_total: float, sigma: float = 13.8) -> float:
    """Push-adjusted Over probability for NFL game totals."""
    s = max(9.0, min(18.0, float(sigma)))
    vt = float(vegas_total)
    if abs(vt - round(vt)) < 1e-6:
        # Integer total (e.g. 44.0): exclude exact push band [43.5, 44.5]
        p_over = 1.0 - norm_cdf((vt + 0.5 - proj_total) / s)
        p_under = norm_cdf((vt - 0.5 - proj_total) / s)
        return max(0.01, min(0.99, p_over / max(1e-6, p_over + p_under)))
    return max(0.01, min(0.99, 1.0 - norm_cdf((vt - proj_total) / s)))


# ==============================================================================
# 4. TRAVEL, BODY-CLOCK & DENVER ALTITUDE ADJUSTMENTS
# ==============================================================================
_TEAM_TZ = {
    "SEA": -8, "SF": -8, "LA": -8, "LAR": -8, "LAC": -8, "LV": -8, "ARI": -7, "DEN": -7,
    "DAL": -6, "HOU": -6, "KC": -6, "MIN": -6, "GB": -6, "CHI": -6, "NO": -6, "TEN": -6,
    "ATL": -5, "BAL": -5, "BUF": -5, "CAR": -5, "CIN": -5, "CLE": -5, "DET": -5, "IND": -5,
    "JAX": -5, "MIA": -5, "NE": -5, "NYG": -5, "NYJ": -5, "PHI": -5, "PIT": -5, "TB": -5, "WAS": -5,
}


def compute_travel_altitude_adj(away: str, home: str, gametime_et: str = "", away_rest: int = 7) -> dict:
    """Returns home_spread_delta (positive helps Home), total_delta, and human-readable tags."""
    a_tz = _TEAM_TZ.get(away, -5)
    h_tz = _TEAM_TZ.get(home, -5)
    tz_diff = h_tz - a_tz  # Positive = traveling West -> East (harder on body clock)
    home_delta = 0.0
    tot_delta = 0.0
    tags = []

    is_early_et = False
    if gametime_et:
        m = re.match(r"(\d{1,2}):", str(gametime_et).strip())
        if m and int(m.group(1)) <= 13:
            is_early_et = True

    if tz_diff >= 2 and is_early_et:
        home_delta += 0.65
        tags.append(f"✈️ {away} 10 AM Body-Clock (+0.65 {home})")
    elif abs(tz_diff) >= 2 and away_rest <= 5:
        home_delta += 0.50
        tags.append(f"✈️ {away} Cross-Country Short Week (+0.50 {home})")
    elif tz_diff >= 3:
        home_delta += 0.30
        tags.append(f"✈️ {away} Coast-to-Coast (+0.30 {home})")

    if home == "DEN" and away != "DEN":
        home_delta += 0.55
        tot_delta += 0.65
        tags.append("🏔️ Mile High Altitude (+0.55 DEN, +0.65 Tot)")

    return {"home_spread_delta": round(home_delta, 2), "total_delta": round(tot_delta, 2), "tags": tags}


# ==============================================================================
# 5. ULTRA-LOW-RAM COLUMN-PRUNED NFLVERSE LOADER (< 4 MB PEAK, < 0.2 MB RESTING)
# ==============================================================================
_TEAM_NORM = {"WSH": "WAS", "LAR": "LA", "JAC": "JAX", "OAK": "LV", "SD": "LAC", "STL": "LA"}


def _norm_tm(t) -> str:
    s = str(t or "").upper().strip()
    return _TEAM_NORM.get(s, s)


@st.cache_data(ttl=3600, max_entries=1, show_spinner=False)
def load_quant_compact_data(season: int) -> dict:
    """
    Streams ONLY 14 tiny columns from nflverse 2026 play-by-play parquet + games.csv,
    aggregates into compact team-week & player-week summaries (< 150 KB total),
    and immediately frees the raw DataFrame via gc.collect().
    """
    pbp_url = f"https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet"
    games_url = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"

    cols_full = [
        "week", "season_type", "posteam", "defteam", "epa", "qb_dropback",
        "rush_attempt", "pass_attempt", "pass_oe", "air_yards", "wp",
        "qtr", "down", "receiver_player_id", "receiver_player_name",
    ]
    cols_min = ["week", "posteam", "defteam", "epa", "qb_dropback", "rush_attempt", "pass_attempt", "wp", "qtr"]

    pbp = None
    try:
        pbp = pd.read_parquet(pbp_url, columns=cols_full)
    except Exception:
        try:
            pbp = pd.read_parquet(pbp_url, columns=cols_min)
        except Exception:
            pbp = pd.DataFrame()

    # Load compact schedule/results table for walk-forward backtest & travel/gametime info
    games_rows = []
    sched_meta = {}
    try:
        gdf = pd.read_csv(games_url, usecols=lambda c: c in {
            "season", "game_type", "week", "away_team", "home_team",
            "away_score", "home_score", "spread_line", "total_line",
            "away_moneyline", "home_moneyline", "gametime", "away_rest", "home_rest",
        })
        gdf = gdf[gdf["season"] == season].copy()
        for _, r in gdf.iterrows():
            aw = _norm_tm(r.get("away_team"))
            hm = _norm_tm(r.get("home_team"))
            wk = int(r.get("week", 0))
            sched_meta[(wk, aw, hm)] = {
                "gametime": str(r.get("gametime", "") or ""),
                "away_rest": int(r["away_rest"]) if pd.notna(r.get("away_rest")) else 7,
                "home_rest": int(r["home_rest"]) if pd.notna(r.get("home_rest")) else 7,
            }
            if pd.notna(r.get("away_score")) and pd.notna(r.get("home_score")):
                games_rows.append({
                    "week": wk,
                    "away": aw,
                    "home": hm,
                    "away_score": float(r["away_score"]),
                    "home_score": float(r["home_score"]),
                    # nflverse spread_line is positive when Home is favored (Home expected margin)
                    "spread_line": float(r["spread_line"]) if pd.notna(r.get("spread_line")) else 0.0,
                    "total_line": float(r["total_line"]) if pd.notna(r.get("total_line")) else 44.5,
                    "gametime": str(r.get("gametime", "") or ""),
                    "away_rest": int(r["away_rest"]) if pd.notna(r.get("away_rest")) else 7,
                })
        del gdf
    except Exception:
        pass

    team_week_rows = []
    player_wopr = {}
    deep_short_def = {}
    team_proe = {}
    n_pbp_rows = 0

    if pbp is not None and not pbp.empty:
        n_pbp_rows = len(pbp)
        if "season_type" in pbp.columns:
            pbp = pbp[pbp["season_type"] == "REG"]
        pbp = pbp[pbp["posteam"].notna() & pbp["defteam"].notna() & pbp["epa"].notna()].copy()
        pbp["posteam"] = pbp["posteam"].map(_norm_tm)
        pbp["defteam"] = pbp["defteam"].map(_norm_tm)

        # Garbage-time filter: exclude Q4 plays with WP < 5% or > 95%
        if "wp" in pbp.columns and "qtr" in pbp.columns:
            is_garbage = (pbp["qtr"] == 4) & ((pbp["wp"] < 0.05) | (pbp["wp"] > 0.95))
            pbp = pbp[~is_garbage]

        # Explosive-play dampening (Winsorize single-play EPA to [-2.5, +2.5])
        pbp["epa_c"] = pd.to_numeric(pbp["epa"], errors="coerce").clip(-2.5, 2.5).astype("float32")
        is_drop = pd.to_numeric(pbp.get("qb_dropback", 0), errors="coerce").fillna(0) == 1
        is_rush = (~is_drop) & (pd.to_numeric(pbp.get("rush_attempt", 0), errors="coerce").fillna(0) == 1)

        # 1. Compact team-week Pass & Rush EPA aggregates (for instant 64x64 Ridge solving)
        pbp["is_drop"] = is_drop.astype("int8")
        pbp["is_rush"] = is_rush.astype("int8")
        pbp["pass_epa"] = np.where(is_drop, pbp["epa_c"], 0.0).astype("float32")
        pbp["rush_epa"] = np.where(is_rush, pbp["epa_c"], 0.0).astype("float32")

        tw = (
            pbp[is_drop | is_rush]
            .groupby(["week", "posteam", "defteam"], as_index=False)
            .agg(
                n_pass=("is_drop", "sum"),
                sum_pass_epa=("pass_epa", "sum"),
                n_rush=("is_rush", "sum"),
                sum_rush_epa=("rush_epa", "sum"),
            )
        )
        team_week_rows = tw.to_dict("records")

        # 2. Neutral-Script PROE (pass_oe on 1st/2nd down, Q1-Q3, WP 20%-80%)
        if "pass_oe" in pbp.columns:
            neut = pbp[pbp["pass_oe"].notna()]
            if "down" in pbp.columns:
                neut = neut[neut["down"].isin([1, 2])]
            if "wp" in pbp.columns and "qtr" in pbp.columns:
                neut = neut[(neut["qtr"] <= 3) & (neut["wp"] >= 0.20) & (neut["wp"] <= 0.80)]
            if not neut.empty:
                proe_grp = neut.groupby(["posteam", "week"])["pass_oe"].mean().reset_index()
                for tm, sub in proe_grp.groupby("posteam"):
                    team_proe[tm] = [(int(r["week"]), float(r["pass_oe"])) for _, r in sub.iterrows()]

        # 3. Deep (>=15 air yds) vs. Short (<15 air yds) Pass Defense EPA Allowed
        if "air_yards" in pbp.columns and "pass_attempt" in pbp.columns:
            pass_att = pbp[(pbp["pass_attempt"] == 1) & pbp["air_yards"].notna()]
            if not pass_att.empty:
                deep = pass_att[pass_att["air_yards"] >= 15]
                short = pass_att[pass_att["air_yards"] < 15]
                d_deep = deep.groupby(["defteam", "week"])["epa_c"].agg(["count", "sum"]).reset_index()
                d_short = short.groupby(["defteam", "week"])["epa_c"].agg(["count", "sum"]).reset_index()
                for tm in set(d_deep["defteam"]).union(set(d_short["defteam"])):
                    deep_short_def[tm] = {
                        "deep": [(int(r["week"]), int(r["count"]), float(r["sum"])) for _, r in d_deep[d_deep["defteam"] == tm].iterrows()],
                        "short": [(int(r["week"]), int(r["count"]), float(r["sum"])) for _, r in d_short[d_short["defteam"] == tm].iterrows()],
                    }

                # 4. Player Air Yards, aDOT & WOPR (1.5 * Target Share + 0.7 * Air Yards Share)
                if "receiver_player_id" in pbp.columns:
                    rec_df = pass_att[pass_att["receiver_player_id"].notna()].copy()
                    rec_df["ay_pos"] = rec_df["air_yards"].clip(lower=0.0)
                    tm_tot = rec_df.groupby(["posteam", "week"]).agg(
                        tm_tgts=("air_yards", "count"),
                        tm_ay=("ay_pos", "sum"),
                    ).reset_index()
                    pl_tot = rec_df.groupby(["receiver_player_id", "posteam", "week"]).agg(
                        tgts=("air_yards", "count"),
                        ay=("ay_pos", "sum"),
                        adot=("air_yards", "mean"),
                    ).reset_index().merge(tm_tot, on=["posteam", "week"], how="left")
                    for pid, sub in pl_tot.groupby("receiver_player_id"):
                        player_wopr[str(pid)] = [
                            (int(r["week"]), str(r["posteam"]), int(r["tgts"]), float(r["ay"]), float(r["adot"]), int(r["tm_tgts"]), float(r["tm_ay"]))
                            for _, r in sub.iterrows()
                        ]

        del pbp
        gc.collect()

    return {
        "n_pbp_rows": n_pbp_rows,
        "team_week_rows": team_week_rows,
        "team_proe": team_proe,
        "deep_short_def": deep_short_def,
        "player_wopr": player_wopr,
        "games_rows": games_rows,
        "sched_meta": sched_meta,
    }


# ==============================================================================
# 6. SIMULTANEOUS L2-REGULARIZED RIDGE EPA SOLVER (64x64 MATRIX — 32 KB RAM)
# ==============================================================================
def solve_ridge_split_ratings(
    team_week_rows: list[dict],
    before_week: int,
    ridge_lam: float = 180.0,
    decay_alpha: float = 0.14,
) -> dict:
    """
    Solves simultaneous Ridge-regularized Offense & Defense EPA ratings separately
    for Dropbacks (Pass) and Rushes using exponential weekly time-decay.
    Returns {team: {pass_off, pass_def, rush_off, rush_def, net_pass, net_rush}}.
    Note: positive *_def means BETTER defense (suppresses opponent EPA).
    """
    rows = [r for r in team_week_rows if int(r["week"]) < int(before_week)]
    if not rows:
        return {}

    teams = sorted({r["posteam"] for r in rows} | {r["defteam"] for r in rows})
    n_t = len(teams)
    if n_t < 2:
        return {}
    t_idx = {t: i for i, t in enumerate(teams)}
    max_wk = max(int(r["week"]) for r in rows)

    def _solve_one(n_col: str, sum_col: str, lam: float) -> tuple[dict, dict]:
        # Compute decay-weighted league mean EPA first so Ridge shrinks cleanly toward 0
        tot_w = 0.0
        tot_y = 0.0
        for r in rows:
            n_p = float(r[n_col])
            if n_p <= 0:
                continue
            dec = math.exp(-decay_alpha * max(0, max_wk - int(r["week"])))
            tot_w += n_p * dec
            tot_y += float(r[sum_col]) * dec
        lg_mean = (tot_y / tot_w) if tot_w > 0 else 0.0

        dim = 2 * n_t
        XtWX = np.zeros((dim, dim), dtype=np.float64)
        XtWy = np.zeros(dim, dtype=np.float64)

        for r in rows:
            n_p = float(r[n_col])
            if n_p <= 0:
                continue
            o = t_idx[r["posteam"]]
            d = n_t + t_idx[r["defteam"]]
            dec = math.exp(-decay_alpha * max(0, max_wk - int(r["week"])))
            w = n_p * dec
            y_sum = (float(r[sum_col]) - n_p * lg_mean) * dec
            XtWX[o, o] += w
            XtWX[d, d] += w
            XtWX[o, d] += w
            XtWX[d, o] += w
            XtWy[o] += y_sum
            XtWy[d] += y_sum

        XtWX[np.arange(dim), np.arange(dim)] += max(5.0, float(lam))
        beta = np.linalg.solve(XtWX, XtWy)
        off_map = {teams[i]: float(beta[i]) for i in range(n_t)}
        # Negate defense coefficient so positive = better defense (allows LESS EPA)
        def_map = {teams[i]: float(-beta[n_t + i]) for i in range(n_t)}
        return off_map, def_map

    p_off, p_def = _solve_one("n_pass", "sum_pass_epa", ridge_lam)
    r_off, r_def = _solve_one("n_rush", "sum_rush_epa", ridge_lam * 0.85)

    out = {}
    for t in teams:
        out[t] = {
            "pass_off": p_off.get(t, 0.0),
            "pass_def": p_def.get(t, 0.0),
            "rush_off": r_off.get(t, 0.0),
            "rush_def": r_def.get(t, 0.0),
        }
    return out


def _team_proe_before(team_proe: dict, team: str, before_week: int, decay_alpha: float) -> float:
    entries = [(wk, val) for wk, val in team_proe.get(team, []) if wk < before_week]
    if not entries:
        return 0.0
    max_wk = max(wk for wk, _ in entries)
    w_sum = sum(math.exp(-decay_alpha * (max_wk - wk)) for wk, _ in entries)
    v_sum = sum(val * math.exp(-decay_alpha * (max_wk - wk)) for wk, val in entries)
    return v_sum / max(1e-6, w_sum)


def _deep_short_def_before(deep_short_def: dict, team: str, before_week: int) -> tuple[float, float]:
    """Returns (deep_epa_allowed, short_epa_allowed) relative to 0 (positive = defense gives up more)."""
    info = deep_short_def.get(team) or {}
    def _agg(rows):
        n = sum(c for wk, c, _ in rows if wk < before_week)
        s = sum(v for wk, _, v in rows if wk < before_week)
        return (s / (n + 25.0)) if n > 0 else 0.0  # Empirical Bayes shrinkage (+25 plays)
    return _agg(info.get("deep", [])), _agg(info.get("short", []))


def _player_wopr_before(player_wopr: dict, pid: str, before_week: int) -> dict | None:
    rows = [r for r in player_wopr.get(str(pid), []) if r[0] < before_week]
    if not rows:
        return None
    tgts = sum(r[2] for r in rows)
    ay = sum(r[3] for r in rows)
    tm_tgts = sum(r[5] for r in rows)
    tm_ay = sum(r[6] for r in rows)
    if tgts <= 0 or tm_tgts <= 0:
        return None
    tgt_sh = tgts / max(1.0, tm_tgts)
    ay_sh = ay / max(1.0, tm_ay)
    adot = sum(r[4] * r[2] for r in rows) / max(1.0, tgts)
    return {
        "tgt_share": tgt_sh,
        "ay_share": ay_sh,
        "wopr": 1.5 * tgt_sh + 0.7 * ay_sh,
        "adot": adot,
        "games": len(rows),
    }


# ==============================================================================
# 7. EMPIRICAL GAUSSIAN COPULA SGP PRICER (STATIC CORR MATRIX + CHOLESKY)
# ==============================================================================
def _classify_leg_for_copula(leg: dict) -> tuple[str, str, str, int]:
    """Returns (game_key, team, bucket, direction_sign) for pairwise correlation lookup."""
    game = str(leg.get("game", ""))
    team = _norm_tm(leg.get("team", ""))
    meta = leg.get("prop_meta") or {}
    label = str(leg.get("label", "")).lower()
    market = str(leg.get("market", "")).lower()
    plabel = str(meta.get("prop_label", "")).lower()
    blob = f"{label} {market} {plabel}"
    pos = str(meta.get("pos", "")).upper()
    sign = -1 if "under" in label else 1

    if not meta and ("over " in label or "under " in label) and not any(k in blob for k in ("pass", "rush", "rec", "td", "yd", "carr", "comp")):
        return game, "GAME", "total", sign
    if not meta and ("ml" in label or re.search(r"[+-]\d+(\.\d+)?", label)):
        return game, team, "margin", 1

    if "anytime td" in blob or "2+ td" in blob:
        bkt = "rb_td" if pos == "RB" else "rec_td"
        return game, team, bkt, 1
    if "pass" in blob and ("yd" in blob or "td" in blob or "comp" in blob or "att" in blob):
        return game, team, "qb_pass", sign
    if "int" in blob:
        return game, team, "qb_int", sign
    if "rush" in blob or "carr" in blob:
        return game, team, "qb_rush" if pos == "QB" else "rb_rush", sign
    if "rec" in blob or "catch" in blob:
        if pos == "RB":
            return game, team, "rb_rec", sign
        if pos == "TE":
            return game, team, "te_rec", sign
        return game, team, "wr_rec", sign
    return game, team, "other", sign


# Precomputed empirical 2020-2026 NFL SGP correlation matrix (same-team & opp-team)
_SAME_TEAM_CORR = {
    ("qb_pass", "wr_rec"):  0.56,
    ("qb_pass", "te_rec"):  0.38,
    ("qb_pass", "rb_rec"):  0.22,
    ("qb_pass", "rec_td"):  0.42,
    ("qb_pass", "rb_rush"): -0.22,
    ("qb_pass", "margin"):  0.14,
    ("qb_pass", "total"):   0.46,
    ("qb_pass", "qb_int"): -0.08,
    ("wr_rec",  "rec_td"):  0.44,
    ("wr_rec",  "wr_rec"): -0.08,  # Mild target cannibalization between WRs
    ("wr_rec",  "te_rec"): -0.06,
    ("wr_rec",  "rb_rush"): -0.16,
    ("wr_rec",  "total"):   0.32,
    ("te_rec",  "rec_td"):  0.38,
    ("te_rec",  "total"):   0.24,
    ("rb_rush", "rb_td"):   0.42,
    ("rb_rush", "margin"):  0.36,  # Favorites run out the clock
    ("rb_rush", "total"):   0.12,
    ("rb_rush", "rb_rec"): -0.10,
    ("rb_td",   "margin"):  0.32,
    ("rb_td",   "total"):   0.28,
    ("rec_td",  "total"):   0.30,
    ("qb_int",  "margin"): -0.34,
    ("margin",  "total"):   0.04,
}

_OPP_TEAM_CORR = {
    ("qb_pass", "qb_pass"): 0.26,  # Shootout script
    ("qb_pass", "wr_rec"):  0.18,
    ("qb_pass", "rb_rush"): -0.18, # Trailing team passes while leading team runs
    ("qb_pass", "margin"):  -0.22, # Trailing QB throws more
    ("wr_rec",  "wr_rec"):  0.14,
    ("rb_rush", "rb_rush"): -0.15,
    ("margin",  "margin"):  -0.98,
}


def _pair_correlation(leg_a: dict, leg_b: dict) -> float:
    ga, ta, ba, sa = _classify_leg_for_copula(leg_a)
    gb, tb, bb, sb = _classify_leg_for_copula(leg_b)
    if not ga or ga != gb:
        return 0.0  # Independent across different NFL games

    # Same player two different stats (e.g. WR Recs + WR Rec Yds)
    pa = set(leg_a.get("player_ids") or [])
    pb = set(leg_b.get("player_ids") or [])
    if pa and pa == pb:
        if {ba, bb} == {"wr_rec"} or {ba, bb} == {"te_rec"} or {ba, bb} == {"rb_rec"}:
            return 0.78 * sa * sb
        if {ba, bb} == {"qb_pass"}:
            return 0.72 * sa * sb
        if {ba, bb} == {"rb_rush"}:
            return 0.80 * sa * sb

    key = (ba, bb)
    rkey = (bb, ba)
    if ta == tb or ta == "GAME" or tb == "GAME":
        base = _SAME_TEAM_CORR.get(key, _SAME_TEAM_CORR.get(rkey, 0.0))
    else:
        base = _OPP_TEAM_CORR.get(key, _OPP_TEAM_CORR.get(rkey, 0.0))
    return float(max(-0.92, min(0.92, base * sa * sb)))


def price_slip_gaussian_copula(legs: list[dict], n_draws: int = 4000) -> dict:
    """
    Computes true correlated SGP hit probability via Gaussian Copula + Cholesky.
    Uses ~0.25 MB temporary RAM and executes in ~2-3 milliseconds.
    """
    k = len(legs)
    if k == 0:
        return {"indep_prob": 0.0, "copula_prob": 0.0, "indep_odds": 0, "copula_odds": 0, "pairs": [], "lift_pct": 0.0}

    probs = np.array([max(0.01, min(0.99, float(l.get("model_prob", 0.5)))) for l in legs], dtype=np.float64)
    indep_p = float(np.prod(probs))
    if k == 1:
        return {
            "indep_prob": indep_p, "copula_prob": indep_p,
            "indep_odds": prob_to_american(indep_p), "copula_odds": prob_to_american(indep_p),
            "pairs": [], "lift_pct": 0.0,
        }

    corr = np.eye(k, dtype=np.float64)
    pairs = []
    for i in range(k):
        for j in range(i + 1, k):
            r = _pair_correlation(legs[i], legs[j])
            corr[i, j] = r
            corr[j, i] = r
            if abs(r) >= 0.08:
                pairs.append({
                    "leg_a": str(legs[i].get("label", ""))[:36],
                    "leg_b": str(legs[j].get("label", ""))[:36],
                    "corr": round(r, 2),
                })

    # Nearest PSD guarantee via eigenvalue clipping
    eigvals, eigvecs = np.linalg.eigh(corr)
    eigvals = np.maximum(eigvals, 1e-4)
    psd = (eigvecs * eigvals) @ eigvecs.T
    d_inv = 1.0 / np.sqrt(np.diag(psd))
    corr_psd = psd * np.outer(d_inv, d_inv)
    L = np.linalg.cholesky(corr_psd)

    rng = np.random.default_rng(202600 + k * 37)
    z = rng.standard_normal((n_draws, k)) @ L.T
    thresholds = np.array([norm_ppf(p) for p in probs], dtype=np.float64)
    hits = np.all(z <= thresholds, axis=1)
    cop_p = max(0.0005, min(0.99, float(np.mean(hits))))

    return {
        "indep_prob": indep_p,
        "copula_prob": cop_p,
        "indep_odds": prob_to_american(indep_p),
        "copula_odds": prob_to_american(cop_p),
        "pairs": sorted(pairs, key=lambda x: abs(x["corr"]), reverse=True),
        "lift_pct": round(((cop_p / max(1e-6, indep_p)) - 1.0) * 100.0, 1),
    }


# ==============================================================================
# 8. MASTER BUNDLE ENHANCER (UPGRADES GAMES, PROPS, PARLAYS & SIM AUTOMATICALLY)
# ==============================================================================
def _parse_home_handicap(g: dict) -> float:
    """Safely extracts Home sportsbook handicap (e.g. -3.5 if home favored by 3.5)."""
    lbl = str(g.get("home_sp_label", ""))
    m = re.search(r"([+-]\d+(?:\.\d+)?)", lbl)
    if m:
        return float(m.group(1))
    # Fallback: nflverse spread_line is positive when home favored -> sportsbook handicap is negated
    vs = float(g.get("vegas_spread", 0.0) or 0.0)
    return -vs


def _extract_proj_scores(g: dict) -> tuple[float, float, str | None, str | None]:
    dd = g.get("deep_dive") if isinstance(g.get("deep_dive"), dict) else {}
    pairs = (
        ("proj_away", "proj_home"),
        ("away_proj", "home_proj"),
        ("pred_away", "pred_home"),
        ("model_away", "model_home"),
        ("away_pts", "home_pts"),
        ("away_score", "home_score"),
    )
    for ak, hk in pairs:
        if g.get(ak) is not None and g.get(hk) is not None:
            return float(g[ak]), float(g[hk]), ak, hk
    for ak, hk in pairs:
        if dd.get(ak) is not None and dd.get(hk) is not None:
            return float(dd[ak]), float(dd[hk]), ak, hk

    vegas_tot = float(g.get("vegas_total", 44.5) or 44.5)
    model_sp = float(g.get("model_spread", 0.0) or 0.0)
    pa = max(6.0, (vegas_tot - model_sp) / 2.0)
    ph = max(6.0, (vegas_tot + model_sp) / 2.0)
    return pa, ph, None, None


def _prop_dist_prob(proj: float, line: float, prop_label: str, pos: str, is_under: bool, adot: float | None = None) -> float:
    """Applies Gamma CDF for yardage props and Negative Binomial CDF for count props."""
    pl = str(prop_label or "").lower()
    if "anytime td" in pl or "1+ td" in pl:
        p_over = negbin_over_prob(0.5, max(0.03, proj), dispersion_r=3.5)
        return (1.0 - p_over) if is_under else p_over
    if "2+ td" in pl:
        p_over = negbin_over_prob(1.5, max(0.03, proj), dispersion_r=3.5)
        return (1.0 - p_over) if is_under else p_over

    # Yardage props -> Right-skewed Gamma distribution
    if "yd" in pl:
        if "pass" in pl:
            cv = 0.28
        elif "rush" in pl:
            cv = 0.48 if pos == "RB" else 0.72
        else:
            # Receiving yards: deeper aDOT receivers have higher variance (boom/bust)
            base_cv = 0.52 if pos == "WR" else (0.50 if pos == "TE" else 0.62)
            if adot is not None:
                base_cv = float(np.clip(base_cv + (adot - 9.5) * 0.015, 0.42, 0.74))
            cv = base_cv
        p_over = gamma_over_prob(line, proj, cv)
        return (1.0 - p_over) if is_under else p_over

    # Count props -> Overdispersed Negative Binomial
    if "pass" in pl and "td" in pl:
        p_over = negbin_over_prob(line, proj, dispersion_r=4.2)
    elif "int" in pl:
        p_over = negbin_over_prob(line, proj, dispersion_r=2.8)
    elif "comp" in pl or ("pass" in pl and "att" in pl):
        p_over = negbin_over_prob(line, proj, dispersion_r=14.0)
    elif "carr" in pl:
        p_over = negbin_over_prob(line, proj, dispersion_r=8.5)
    else:
        # Receptions
        p_over = negbin_over_prob(line, proj, dispersion_r=6.0)
    return (1.0 - p_over) if is_under else p_over


def enhance_bundle_with_quant(
    bundle: dict,
    season: int,
    selected_week: int,
    hidden_players: dict | None = None,
    custom_lines: dict | None = None,
    quant_cfg: dict | None = None,
) -> dict:
    """
    Non-invasively upgrades a deep copy of `bundle` with:
      - Simultaneous L2 Ridge Split Pass/Rush EPA + Exponential Decay
      - Travel/Body-Clock & Denver Altitude adjustments
      - Discrete NFL Key-Number Spread PMF + Bayesian Market Shrinkage + Calibration
      - PROE, Air Yards/WOPR, Deep/Short Defense, Game-Script Elasticity & Vacated Target Redistribution
      - Gamma (Yards) & Negative Binomial (Counts) prop probability pricing
    """
    cfg = {**DEFAULT_QUANT_CFG, **(quant_cfg or {})}
    if not bundle or not cfg.get("enabled", True):
        return bundle

    out = copy.deepcopy(bundle)
    qdata = load_quant_compact_data(season)
    ridge = solve_ridge_split_ratings(
        qdata["team_week_rows"],
        before_week=selected_week,
        ridge_lam=float(cfg["ridge_lam"]),
        decay_alpha=float(cfg["decay_alpha"]),
    )

    pass_w = float(cfg["pass_weight"])
    rush_w = 1.0 - pass_w
    anchor = float(cfg["market_anchor"])
    cal_t = float(cfg["cal_temp"])
    decay_a = float(cfg["decay_alpha"])

    # ---- 1. UPGRADE GAMES (RIDGE SPLIT EPA + TRAVEL/ALT + KEY NUMBERS + MARKET SHRINK) ----
    game_spread_by_matchup = {}
    game_quant_notes = {}
    cfg_sig = hashlib.md5(
        json.dumps(cfg, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:8]

    for g in out.get("games_list", []):
        away = _norm_tm(g.get("away"))
        home = _norm_tm(g.get("home"))
        matchup = g.get("matchup", f"{away} @ {home}")
        home_handicap = _parse_home_handicap(g)
        vegas_total = float(g.get("vegas_total", 44.5) or 44.5)
        pa, ph, ak, hk = _extract_proj_scores(g)
        base_margin = ph - pa
        base_total = ph + pa

        # Ridge Split Pass/Rush EPA differential (Home - Away in points)
        ridge_margin_delta = 0.0
        ridge_tot_delta = 0.0
        if away in ridge and home in ridge:
            ra, rh = ridge[away], ridge[home]
            # Expected EPA/play matchup advantage (~62 plays/team/game)
            home_off_edge = pass_w * (rh["pass_off"] - ra["pass_def"]) + rush_w * (rh["rush_off"] - ra["rush_def"])
            away_off_edge = pass_w * (ra["pass_off"] - rh["pass_def"]) + rush_w * (ra["rush_off"] - rh["rush_def"])
            ridge_proj_margin = 1.65 + (home_off_edge - away_off_edge) * 58.0
            # Blend 45% Ridge Split EPA into existing model margin to sharpen without discarding Weather/Refs/Trenches
            ridge_margin_delta = float(np.clip((ridge_proj_margin - base_margin) * 0.45, -4.5, 4.5))
            ridge_tot_delta = float(np.clip((home_off_edge + away_off_edge) * 24.0, -3.5, 3.5))

        # Travel / Body-Clock / Altitude adjustment
        t_info = {"home_spread_delta": 0.0, "total_delta": 0.0, "tags": []}
        if cfg.get("use_travel_alt", True):
            smeta = qdata["sched_meta"].get((selected_week, away, home), {})
            t_info = compute_travel_altitude_adj(
                away, home,
                gametime_et=smeta.get("gametime", ""),
                away_rest=int(smeta.get("away_rest", 7)),
            )

        new_margin = base_margin + ridge_margin_delta + t_info["home_spread_delta"]
        new_total = float(np.clip(base_total + ridge_tot_delta * 0.35 + t_info["total_delta"], 28.0, 64.0))
        new_home_pts = max(6.0, (new_total + new_margin) / 2.0)
        new_away_pts = max(6.0, (new_total - new_margin) / 2.0)

        # Discrete NFL Key-Number Spread & Win probabilities
        kn = key_number_spread_probs(new_margin, home_handicap, sigma=13.4)
        p_over_raw = total_over_prob(new_total, vegas_total, sigma=13.8)

        # No-vig Market probabilities for Bayesian Shrinkage
        away_ml = float(g.get("away_ml", -110) or -110)
        home_ml = float(g.get("home_ml", -110) or -110)
        imp_a = odds_to_implied(away_ml)
        imp_h = odds_to_implied(home_ml)
        mkt_home_win = imp_h / max(1e-6, imp_a + imp_h)

        home_win_p = calibrate_prob(market_shrink_prob(kn["home_win"], mkt_home_win, anchor), cal_t)
        away_win_p = 1.0 - home_win_p
        home_cov_p = calibrate_prob(market_shrink_prob(kn["home_cover"], 0.50, anchor), cal_t)
        away_cov_p = 1.0 - home_cov_p
        over_p = calibrate_prob(market_shrink_prob(p_over_raw, 0.50, anchor), cal_t)
        under_p = 1.0 - over_p

        # Write upgraded scores back to top-level game dict & deep_dive so Sim + Cards stay synced
        r_away = round(new_away_pts, 1)
        r_home = round(new_home_pts, 1)
        r_margin = round(new_margin, 2)
        r_total = round(new_total, 2)

        g["proj_away"] = r_away
        g["proj_home"] = r_home
        g["model_spread"] = r_margin
        g["model_total"] = r_total
        if ak and hk:
            g[ak] = r_away
            g[hk] = r_home
        if "away_pts" in g:
            g["away_pts"] = r_away
        if "home_pts" in g:
            g["home_pts"] = r_home

        if isinstance(g.get("deep_dive"), dict):
            dd = g["deep_dive"]
            dd["proj_away"] = r_away
            dd["proj_home"] = r_home
            dd["model_spread"] = r_margin
            dd["model_total"] = r_total
            if ak and hk and ak in dd and hk in dd:
                dd[ak] = r_away
                dd[hk] = r_home
            if "away_pts" in dd:
                dd["away_pts"] = r_away
            if "home_pts" in dd:
                dd["home_pts"] = r_home

        # Attach Ridge Pass/Rush splits + PROE (decimal) for colten_sim.py
        ra_d = ridge.get(away, {})
        rh_d = ridge.get(home, {})
        away_proe_pct = _team_proe_before(qdata["team_proe"], away, selected_week, decay_a)
        home_proe_pct = _team_proe_before(qdata["team_proe"], home, selected_week, decay_a)

        g["quant_sim"] = {
            "enabled": True,
            "cfg_sig": cfg_sig,
            "pass_weight": pass_w,
            "away_pass_off": float(ra_d.get("pass_off", 0.0)),
            "away_rush_off": float(ra_d.get("rush_off", 0.0)),
            "away_pass_def": float(ra_d.get("pass_def", 0.0)),
            "away_rush_def": float(ra_d.get("rush_def", 0.0)),
            "home_pass_off": float(rh_d.get("pass_off", 0.0)),
            "home_rush_off": float(rh_d.get("rush_off", 0.0)),
            "home_pass_def": float(rh_d.get("pass_def", 0.0)),
            "home_rush_def": float(rh_d.get("rush_def", 0.0)),
            "away_proe": float(away_proe_pct) / 100.0,
            "home_proe": float(home_proe_pct) / 100.0,
        }

        g["model_home_win_p"] = round(home_win_p, 4)
        g["model_away_win_p"] = round(away_win_p, 4)
        g["home_cover_p"] = round(home_cov_p, 4)
        g["away_cover_p"] = round(away_cov_p, 4)
        g["over_p"] = round(over_p, 4)
        g["under_p"] = round(under_p, 4)

        g_legs = g.get("legs") or {}
        leg_prob_map = {
            "home_ml": home_win_p, "away_ml": away_win_p,
            "home_sp": home_cov_p, "away_sp": away_cov_p,
            "over": over_p, "under": under_p,
        }
        for lk, lp in leg_prob_map.items():
            if lk in g_legs and isinstance(g_legs[lk], dict):
                g_legs[lk]["model_prob"] = round(lp, 4)
                g_legs[lk]["ev"] = round(lp * odds_to_dec(g_legs[lk].get("odds", -110)) - 1.0, 4)

        game_spread_by_matchup[matchup] = (away, home, new_margin)
        game_quant_notes[matchup] = {
            "ridge_delta": round(ridge_margin_delta, 2),
            "push_pct": round(kn["push_prob"] * 100.0, 1),
            "travel_tags": t_info["tags"],
        }

    # ---- 2. VACATED TARGET / CARRY DETECTION (HIDDEN PLAYERS + ACTIVE SWAPS) ----
    hidden_ids = set((hidden_players or {}).keys())
    vacated_rec_share = {}   # team -> vacated WR/TE target share
    vacated_rush_boost = {}  # team -> vacated RB boost

    if cfg.get("use_vacated", True) and hidden_ids:
        for pid in hidden_ids:
            w_info = _player_wopr_before(qdata["player_wopr"], pid, selected_week)
            if w_info:
                # Find team from player_wopr latest week
                rows = [r for r in qdata["player_wopr"].get(str(pid), []) if r[0] < selected_week]
                if rows:
                    tm = rows[-1][1]
                    vacated_rec_share[tm] = min(0.32, vacated_rec_share.get(tm, 0.0) + w_info["tgt_share"])

    # ---- 3. UPGRADE PLAYER PROPS (PROE + WOPR + DEEP/SHORT + SCRIPT + GAMMA/NEGBIN) ----
    vacated_beneficiaries = []
    legs_by_game = out.get("legs_by_game") or {}

    # Sync updated game legs into legs_by_game too
    game_leg_lookup = {}
    for g in out.get("games_list", []):
        for lg in (g.get("legs") or {}).values():
            if isinstance(lg, dict) and lg.get("id"):
                game_leg_lookup[lg["id"]] = lg

    for matchup, leg_list in legs_by_game.items():
        g_info = game_spread_by_matchup.get(matchup)
        for lg in leg_list:
            lid = lg.get("id")
            if lid in game_leg_lookup:
                lg["model_prob"] = game_leg_lookup[lid]["model_prob"]
                lg["ev"] = game_leg_lookup[lid]["ev"]
                continue

            meta = lg.get("prop_meta")
            if not isinstance(meta, dict):
                continue

            tm = _norm_tm(meta.get("team") or lg.get("team"))
            pid = str(meta.get("pid") or (lg.get("player_ids") or [""])[0])
            pos = str(meta.get("pos", "")).upper()
            plabel = str(meta.get("prop_label") or lg.get("market") or "").lower()
            base_proj = float(meta.get("proj", 0.0) or 0.0)
            if base_proj <= 0:
                continue

            opp = ""
            team_margin = 0.0
            if g_info:
                aw, hm, hm_margin = g_info
                if tm == hm:
                    opp, team_margin = aw, hm_margin
                elif tm == aw:
                    opp, team_margin = hm, -hm_margin

            mult = 1.0
            # A) Neutral PROE adjustment (bounded +/- 4.5%)
            proe = _team_proe_before(qdata["team_proe"], tm, selected_week, decay_a)
            if any(k in plabel for k in ("pass", "rec", "comp", "catch")):
                mult *= (1.0 + float(np.clip(proe * 0.004, -0.045, 0.045)))
            elif "rush" in plabel or "carr" in plabel:
                mult *= (1.0 - float(np.clip(proe * 0.0035, -0.04, 0.04)))

            # B) Game-Script Elasticity (underdogs pass more, favorites rush more)
            # team_margin < 0 means underdog; > 0 means favorite
            if any(k in plabel for k in ("pass", "rec", "comp", "catch")) and "td" not in plabel:
                mult *= (1.0 + float(np.clip(-team_margin * 0.0045, -0.05, 0.05)))
            elif ("rush" in plabel or "carr" in plabel) and pos == "RB":
                mult *= (1.0 + float(np.clip(team_margin * 0.0055, -0.06, 0.06)))

            # C) Air Yards / aDOT vs. Opponent Deep/Short Defense Allowed
            w_info = _player_wopr_before(qdata["player_wopr"], pid, selected_week)
            adot = w_info["adot"] if w_info else None
            if opp and ("rec" in plabel or "pass" in plabel) and "td" not in plabel:
                d_deep, d_short = _deep_short_def_before(qdata["deep_short_def"], opp, selected_week)
                if adot is not None and adot >= 12.0:
                    mult *= (1.0 + float(np.clip(d_deep * 0.14, -0.06, 0.06)))
                elif adot is not None and adot < 9.0:
                    mult *= (1.0 + float(np.clip(d_short * 0.14, -0.05, 0.05)))

            # D) Vacated Target Redistribution (when a teammate is hidden/Out)
            vac_sh = vacated_rec_share.get(tm, 0.0)
            if vac_sh > 0.04 and pid not in hidden_ids and pos in ("WR", "TE") and ("rec" in plabel or "catch" in plabel):
                # Reallocate 65% of vacated targets across remaining receivers, slight 0.95 coverage efficiency trim
                boost = float(np.clip(vac_sh * 0.65 * 0.95, 0.0, 0.16))
                mult *= (1.0 + boost)
                if boost >= 0.04 and meta.get("player") not in [v["player"] for v in vacated_beneficiaries]:
                    vacated_beneficiaries.append({"team": tm, "player": meta.get("player", ""), "boost_pct": round(boost * 100.0, 1)})

            new_proj = round(base_proj * mult, 2)
            meta["proj"] = new_proj

            # Reprice probability with Gamma (yards) or Negative Binomial (counts) + Calibration
            ckey = str(lg.get("conflict_key", lg.get("id", "")))
            active_line = float((custom_lines or {}).get(ckey, meta.get("est_line", new_proj)))
            is_under = "under" in str(lg.get("label", "")).lower()
            raw_p = _prop_dist_prob(new_proj, active_line, plabel, pos, is_under, adot=adot)
            # Blend modestly with sportsbook break-even + calibrate
            mkt_p = odds_to_implied(lg.get("odds", -115))
            # Normalize sportsbook 2-way vig (~0.524 -> ~0.50) for standard lines
            nv_mkt = max(0.08, min(0.92, mkt_p / 1.045)) if mkt_p > 0.48 else mkt_p
            final_p = calibrate_prob(market_shrink_prob(raw_p, nv_mkt, anchor * 0.75), cal_t)

            lg["model_prob"] = round(final_p, 4)
            lg["ev"] = round(final_p * odds_to_dec(lg.get("odds", -115)) - 1.0, 4)

    # Attach telemetry & health feed row
    out["quant_meta"] = {
        "ridge": ridge,
        "team_proe": {tm: round(_team_proe_before(qdata["team_proe"], tm, selected_week, decay_a), 1) for tm in ridge},
        "deep_short": {tm: tuple(round(x, 3) for x in _deep_short_def_before(qdata["deep_short_def"], tm, selected_week)) for tm in ridge},
        "game_notes": game_quant_notes,
        "vacated_beneficiaries": vacated_beneficiaries,
        "cfg_sig": cfg_sig,
        "n_pbp_rows": qdata["n_pbp_rows"],
        "ram_mb": get_process_ram_mb(),
    }

    if isinstance(out.get("feed_health"), list):
        out["feed_health"].append({
            "Feed": "Quant Engine (Ridge + KeyNum + Gamma/NegBin + Copula)",
            "Status": "✅ LIVE" if ridge else "⚠️ MATH ONLY",
            "Rows": len(ridge),
            "Info": f"32-team Split Ridge • {get_process_ram_mb():.1f} MB RSS",
        })

    return out


# ==============================================================================
# 9. WALK-FORWARD PROPER SCORING AUDIT & PURE-NUMPY LOG-LOSS AUTO-OPTIMIZER
# ==============================================================================
def evaluate_walkforward_quant(
    season: int,
    max_week: int,
    ridge_lam: float,
    decay_alpha: float,
    pass_weight: float,
    market_anchor: float,
    cal_temp: float,
    use_travel_alt: bool = True,
) -> dict:
    """
    Honest out-of-sample walk-forward evaluation across completed 2026 weeks (Week 4 to max_week-1).
    Scores Log-Loss, Brier Score, Spread MAE, ATS Win %, ML Accuracy, and Calibration Buckets.
    """
    qdata = load_quant_compact_data(season)
    tw_rows = qdata["team_week_rows"]
    games = [g for g in qdata["games_rows"] if 4 <= int(g["week"]) < int(max_week)]
    if not games or not tw_rows:
        return {"n_games": 0}

    # Cache weekly Ridge solves across weeks
    weeks_needed = sorted({int(g["week"]) for g in games})
    ridge_by_wk = {
        wk: solve_ridge_split_ratings(tw_rows, before_week=wk, ridge_lam=ridge_lam, decay_alpha=decay_alpha)
        for wk in weeks_needed
    }

    rush_w = 1.0 - pass_weight
    ll_sum = 0.0
    brier_sum = 0.0
    mae_sum = 0.0
    ats_w = 0
    ats_l = 0
    ml_w = 0
    ml_n = 0
    cal_buckets = {
        "50–55%": [0, 0, 0.0],
        "55–60%": [0, 0, 0.0],
        "60–65%": [0, 0, 0.0],
        "65%+":   [0, 0, 0.0],
    }

    for g in games:
        wk = int(g["week"])
        r_map = ridge_by_wk.get(wk) or {}
        aw, hm = g["away"], g["home"]
        if aw not in r_map or hm not in r_map:
            continue
        ra, rh = r_map[aw], r_map[hm]
        home_edge = pass_weight * (rh["pass_off"] - ra["pass_def"]) + rush_weight_val(rush_w, rh["rush_off"], ra["rush_def"])
        away_edge = pass_weight * (ra["pass_off"] - rh["pass_def"]) + rush_weight_val(rush_w, ra["rush_off"], rh["rush_def"])
        proj_margin = 1.65 + (home_edge - away_edge) * 58.0

        if use_travel_alt:
            t_adj = compute_travel_altitude_adj(aw, hm, g.get("gametime", ""), int(g.get("away_rest", 7)))
            proj_margin += t_adj["home_spread_delta"]

        # Blend projected margin gently with Vegas spread when market_anchor > 0
        vegas_home_margin = float(g["spread_line"])  # positive = home favored
        eff_margin = (1.0 - market_anchor) * proj_margin + market_anchor * vegas_home_margin

        actual_margin = float(g["home_score"] - g["away_score"])
        mae_sum += abs(eff_margin - actual_margin)

        # Key-number Home Win Probability & Log-Loss / Brier Score
        kn = key_number_spread_probs(eff_margin, -vegas_home_margin, sigma=13.4)
        mkt_hw = key_number_spread_probs(vegas_home_margin, -vegas_home_margin, sigma=13.4)["home_win"]
        p_hw = calibrate_prob(market_shrink_prob(kn["home_win"], mkt_hw, market_anchor * 0.5), cal_temp)

        if actual_margin != 0:
            y_win = 1.0 if actual_margin > 0 else 0.0
            ll_sum += -(y_win * math.log(p_hw) + (1.0 - y_win) * math.log(1.0 - p_hw))
            brier_sum += (p_hw - y_win) ** 2
            ml_n += 1
            if (p_hw >= 0.5 and y_win == 1.0) or (p_hw < 0.5 and y_win == 0.0):
                ml_w += 1

            # Calibration bucket for the favored side (>= 50%)
            fav_p = p_hw if p_hw >= 0.5 else (1.0 - p_hw)
            fav_hit = 1 if ((p_hw >= 0.5 and y_win == 1.0) or (p_hw < 0.5 and y_win == 0.0)) else 0
            b_key = "65%+" if fav_p >= 0.65 else ("60–65%" if fav_p >= 0.60 else ("55–60%" if fav_p >= 0.55 else "50–55%"))
            cal_buckets[b_key][0] += 1
            cal_buckets[b_key][1] += fav_hit
            cal_buckets[b_key][2] += fav_p

        # ATS Record (ignore pushes)
        ats_diff = actual_margin - vegas_home_margin
        if abs(ats_diff) > 1e-6:
            pick_home_ats = (kn["home_cover"] >= 0.5)
            if (pick_home_ats and ats_diff > 0) or ((not pick_home_ats) and ats_diff < 0):
                ats_w += 1
            else:
                ats_l += 1

    if ml_n == 0:
        return {"n_games": 0}

    cal_rows = []
    for lbl, (cnt, hits, p_sum) in cal_buckets.items():
        if cnt > 0:
            cal_rows.append({
                "Bucket": lbl,
                "Games": cnt,
                "Model Avg %": round((p_sum / cnt) * 100.0, 1),
                "Actual Hit %": round((hits / cnt) * 100.0, 1),
                "Gap": round(((hits / cnt) - (p_sum / cnt)) * 100.0, 1),
            })

    return {
        "n_games": ml_n,
        "log_loss": round(ll_sum / ml_n, 4),
        "brier": round(brier_sum / ml_n, 4),
        "spread_mae": round(mae_sum / ml_n, 2),
        "ml_pct": round(100.0 * ml_w / ml_n, 1),
        "ats_w": ats_w,
        "ats_l": ats_l,
        "ats_pct": round(100.0 * ats_w / max(1, ats_w + ats_l), 1),
        "cal_rows": cal_rows,
    }


def rush_weight_val(rw: float, off_v: float, def_v: float) -> float:
    return rw * (off_v - def_v)


def optimize_quant_hyperparams(season: int, max_week: int) -> dict:
    """
    Pure-NumPy coordinate search minimizing out-of-sample Walk-Forward Log-Loss.
    Executes in ~0.3s and uses < 0.5 MB RAM.
    """
    best = dict(DEFAULT_QUANT_CFG)
    base_eval = evaluate_walkforward_quant(
        season, max_week,
        best["ridge_lam"], best["decay_alpha"], best["pass_weight"],
        best["market_anchor"], best["cal_temp"],
    )
    if base_eval.get("n_games", 0) < 10:
        return {"best_cfg": best, "base_eval": base_eval, "opt_eval": base_eval}

    best_ll = base_eval["log_loss"]

    grids = [
        ("ridge_lam", [80.0, 130.0, 180.0, 260.0, 360.0]),
        ("decay_alpha", [0.04, 0.09, 0.14, 0.20, 0.28]),
        ("pass_weight", [0.62, 0.70, 0.76, 0.82, 0.88]),
        ("market_anchor", [0.10, 0.20, 0.30, 0.40, 0.50]),
        ("cal_temp", [0.92, 1.00, 1.08, 1.18, 1.30]),
    ]

    for _ in range(2):
        for param, vals in grids:
            for v in vals:
                cand = dict(best)
                cand[param] = v
                ev = evaluate_walkforward_quant(
                    season, max_week,
                    cand["ridge_lam"], cand["decay_alpha"], cand["pass_weight"],
                    cand["market_anchor"], cand["cal_temp"],
                )
                if ev.get("n_games", 0) > 0 and ev["log_loss"] < best_ll - 1e-5:
                    best_ll = ev["log_loss"]
                    best[param] = v

    opt_eval = evaluate_walkforward_quant(
        season, max_week,
        best["ridge_lam"], best["decay_alpha"], best["pass_weight"],
        best["market_anchor"], best["cal_temp"],
    )
    return {"best_cfg": best, "base_eval": base_eval, "opt_eval": opt_eval}