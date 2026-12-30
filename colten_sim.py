import hashlib
import html
import json
import math
import random
import re
import numpy as np
import streamlit as st
import streamlit.components.v1 as components


# ==============================================================================
# 1. NFL TEAM COLORS, NICKNAMES & ESPN LOGO FALLBACKS
# ==============================================================================
NFL_TEAM_STYLE = {
    "ARI": ("Cardinals", "#97233F", "#FFB612", "ari"),
    "ATL": ("Falcons", "#A71930", "#A5ACAF", "atl"),
    "BAL": ("Ravens", "#241773", "#9E7C0C", "bal"),
    "BUF": ("Bills", "#00338D", "#C60C30", "buf"),
    "CAR": ("Panthers", "#0085CA", "#BFC0BF", "car"),
    "CHI": ("Bears", "#0B162A", "#C83803", "chi"),
    "CIN": ("Bengals", "#FB4F14", "#111111", "cin"),
    "CLE": ("Browns", "#311D00", "#FF3C00", "cle"),
    "DAL": ("Cowboys", "#041E42", "#869397", "dal"),
    "DEN": ("Broncos", "#FB4F14", "#002244", "den"),
    "DET": ("Lions", "#0076B6", "#B0B7BC", "det"),
    "GB":  ("Packers", "#203731", "#FFB612", "gb"),
    "HOU": ("Texans", "#03202F", "#A71930", "hou"),
    "IND": ("Colts", "#002C5F", "#A2AAAD", "ind"),
    "JAX": ("Jaguars", "#006778", "#D7A22A", "jax"),
    "KC":  ("Chiefs", "#E31837", "#FFB81C", "kc"),
    "LA":  ("Rams", "#003594", "#FFA300", "lar"),
    "LAR": ("Rams", "#003594", "#FFA300", "lar"),
    "LAC": ("Chargers", "#0080C6", "#FFC20E", "lac"),
    "LV":  ("Raiders", "#101820", "#A5ACAF", "lv"),
    "MIA": ("Dolphins", "#008E97", "#FC4C02", "mia"),
    "MIN": ("Vikings", "#4F2683", "#FFC62F", "min"),
    "NE":  ("Patriots", "#002244", "#C60C30", "ne"),
    "NO":  ("Saints", "#101820", "#D3BC8D", "no"),
    "NYG": ("Giants", "#0B2265", "#A71930", "nyg"),
    "NYJ": ("Jets", "#125740", "#FFFFFF", "nyj"),
    "PHI": ("Eagles", "#004C54", "#A5ACAF", "phi"),
    "PIT": ("Steelers", "#101820", "#FFB612", "pit"),
    "SEA": ("Seahawks", "#002244", "#69BE28", "sea"),
    "SF":  ("49ers", "#AA0000", "#B3995D", "sf"),
    "TB":  ("Buccaneers", "#D50A0A", "#B1BABF", "tb"),
    "TEN": ("Titans", "#0C2340", "#4B92DB", "ten"),
    "WAS": ("Commanders", "#5A1414", "#FFB612", "wsh"),
}


def _team_info(abbr: str, team_meta: dict) -> dict:
    ab = str(abbr or "NFL").upper()
    nick, c1, c2, espn = NFL_TEAM_STYLE.get(ab, (ab, "#1E293B", "#38BDF8", ab.lower()))
    meta = (team_meta or {}).get(ab, {}) if isinstance(team_meta, dict) else {}
    logo = (
        meta.get("logo")
        or meta.get("team_logo_espn")
        or meta.get("team_logo_wikipedia")
        or f"https://a.espncdn.com/i/teamlogos/nfl/500/{espn}.png"
    )
    color1 = meta.get("color") or meta.get("team_color") or c1
    color2 = meta.get("color2") or meta.get("team_color2") or c2
    name = meta.get("nick") or meta.get("team_nick") or meta.get("name") or nick
    return {"abbr": ab, "name": str(name), "color1": str(color1), "color2": str(color2), "logo": str(logo)}


def _abbr_name(full_name: str) -> str:
    parts = [p for p in str(full_name or "Player").strip().split() if p]
    if len(parts) <= 1:
        return (parts[0] if parts else "PLY")[:10]
    suffixes = {"jr.", "jr", "sr.", "sr", "ii", "iii", "iv", "v"}
    last = parts[-2] if len(parts) >= 3 and parts[-1].lower() in suffixes else parts[-1]
    return f"{parts[0][0]}. {last[:11]}"


def _safe_float(val, default: float) -> float:
    try:
        v = float(val)
        return default if (math.isnan(v) or math.isinf(v)) else v
    except Exception:
        return default


def _prob_to_american(p: float) -> int:
    p = max(0.002, min(0.985, float(p)))
    if p >= 0.5:
        return -int(round(100.0 * p / (1.0 - p)))
    return int(round(100.0 * (1.0 - p) / p))


def _fmt_american(odds: int) -> str:
    return f"+{odds}" if odds > 0 else str(odds)


# ==============================================================================
# 2. EXTRACT COLTEN MODEL TEAM PROJECTIONS & CALIBRATED TARGET SHARES
# ==============================================================================
def _extract_game_context(game_obj: dict) -> dict:
    dd = game_obj.get("deep_dive") or {}
    away = str(game_obj.get("away", "AWY"))
    home = str(game_obj.get("home", "HOM"))

    proj_away = None
    proj_home = None
    for ak, hk in [
        ("proj_away", "proj_home"),
        ("away_proj", "home_proj"),
        ("pred_away", "pred_home"),
        ("model_away", "model_home"),
        ("away_pts", "home_pts"),
    ]:
        if game_obj.get(ak) is not None and game_obj.get(hk) is not None:
            proj_away = _safe_float(game_obj[ak], 22.0)
            proj_home = _safe_float(game_obj[hk], 22.5)
            break
        if dd.get(ak) is not None and dd.get(hk) is not None:
            proj_away = _safe_float(dd[ak], 22.0)
            proj_home = _safe_float(dd[hk], 22.5)
            break

    vegas_spread = _safe_float(game_obj.get("vegas_spread", game_obj.get("spread_line", 0.0)), 0.0)
    vegas_total = _safe_float(game_obj.get("vegas_total", game_obj.get("total_line", 44.5)), 44.5)
    model_spread = _safe_float(game_obj.get("model_spread", dd.get("model_spread", vegas_spread)), vegas_spread)
    model_total = _safe_float(game_obj.get("model_total", dd.get("model_total", vegas_total)), vegas_total)

    if proj_away is None or proj_home is None:
        proj_home = max(10.0, (model_total + model_spread) / 2.0)
        proj_away = max(10.0, (model_total - model_spread) / 2.0)

    wx_blob = " ".join([
        str(game_obj.get("weather_badge", "")),
        str(game_obj.get("weather_str", "")),
        str(game_obj.get("weather", "")),
        str(dd.get("weather_note", "")),
        str(dd.get("weather_str", "")),
    ]).lower()
    wind_m = re.search(r"(\d+(?:\.\d+)?)\s*mph", wx_blob)
    wind_mph = float(wind_m.group(1)) if wind_m else _safe_float(game_obj.get("wind", dd.get("wind", 5.0)), 5.0)
    wx_type = "clear"
    if any(k in wx_blob for k in ("snow", "flurr", "blizzard", "sleet")):
        wx_type = "snow"
    elif any(k in wx_blob for k in ("rain", "shower", "storm", "drizzle")):
        wx_type = "rain"
    elif wind_mph >= 13.0 or "wind" in wx_blob:
        wx_type = "wind"

    return {
        "away": away,
        "home": home,
        "matchup": game_obj.get("matchup", f"{away} @ {home}"),
        "proj_away": float(np.clip(proj_away, 9.0, 40.0)),
        "proj_home": float(np.clip(proj_home, 9.0, 40.0)),
        "vegas_spread": vegas_spread,
        "vegas_total": vegas_total,
        "model_spread": model_spread,
        "model_total": model_total,
        "wind_mph": wind_mph,
        "wx_type": wx_type,
        "wx_label": str(game_obj.get("weather_badge") or game_obj.get("weather_str") or dd.get("weather_note") or "Clear / Indoor"),
        "quant_sim": game_obj.get("quant_sim") or {"enabled": False, "cfg_sig": "base"},
    }


def _extract_team_unit(
    team: str,
    game_legs: list[dict],
    team_rosters: dict,
    hidden_ids: set,
    custom_lines: dict,
) -> tuple[dict, list[dict]]:
    players: dict[str, dict] = {}
    tracked_props: list[dict] = []
    seen_prop_keys = set()

    roster_lookup = {}
    for rp in (team_rosters or {}).get(team, []):
        roster_lookup[str(rp.get("pid", ""))] = rp
        roster_lookup[str(rp.get("player", "")).lower()] = rp

    for leg in game_legs:
        if any(pid in hidden_ids for pid in leg.get("player_ids", [])):
            continue
        meta = leg.get("prop_meta") or {}
        if not meta:
            continue
        l_team = str(meta.get("team") or leg.get("team") or "").upper()
        if l_team != team:
            continue
        pname = str(meta.get("player") or "").strip()
        if not pname:
            continue
        pid = str(meta.get("pid") or (leg.get("player_ids") or [pname])[0])
        rp = roster_lookup.get(pid) or roster_lookup.get(pname.lower()) or {}
        pos = str(meta.get("pos") or rp.get("pos") or "").upper()
        plabel = str(meta.get("prop_label") or leg.get("market") or "").lower()
        proj = _safe_float(meta.get("proj"), 0.0)
        ckey = str(leg.get("conflict_key", leg.get("id", "")))
        active_line = _safe_float(custom_lines.get(ckey, meta.get("est_line", proj)), proj)

        # Skip non-standard / combined / opening-drive markets from overwriting core stats
        if any(skip in plabel for skip in ("1st drive", "first drive", "longest", "rush + rec", "rush+rec", "scrimmage")):
            continue

        if not pos:
            if "pass" in plabel or "comp" in plabel or "int" in plabel:
                pos = "QB"
            elif "rush" in plabel or "carr" in plabel:
                pos = "RB"
            else:
                pos = "WR"

        p = players.setdefault(pid, {
            "pid": pid, "name": pname, "abbr": _abbr_name(pname), "pos": pos,
            "jersey": str(rp.get("jersey", "")),
            "pass_yds": 0.0, "pass_tds": 0.0, "comp": 0.0, "att": 0.0, "ints": 0.75,
            "rush_yds": 0.0, "carries": 0.0, "rec_yds": 0.0, "recs": 0.0, "td_proj": 0.25,
        })

        stat_key = None
        if "pass" in plabel and "yd" in plabel:
            p["pass_yds"] = max(p["pass_yds"], float(np.clip(proj, 90.0, 360.0)))
            p["pos"] = "QB"
            stat_key = "pass_yds"
        elif "pass" in plabel and "td" in plabel:
            p["pass_tds"] = max(p["pass_tds"], float(np.clip(proj, 0.3, 3.8)))
            p["pos"] = "QB"
            stat_key = "pass_tds"
        elif "comp" in plabel:
            p["comp"] = max(p["comp"], float(np.clip(proj, 8.0, 34.0)))
            p["pos"] = "QB"
            stat_key = "comp"
        elif "pass" in plabel and "att" in plabel:
            p["att"] = max(p["att"], float(np.clip(proj, 14.0, 48.0)))
            p["pos"] = "QB"
            stat_key = "att"
        elif "interception" in plabel or re.search(r"\bints?\b", plabel):
            p["ints"] = max(0.25, min(2.2, proj))
            p["pos"] = "QB"
            stat_key = "ints"
        elif "rush" in plabel and "yd" in plabel and "rec" not in plabel:
            p["rush_yds"] = max(p["rush_yds"], float(np.clip(proj, 4.0, 145.0)))
            stat_key = "rush_yds"
        elif "carr" in plabel or ("rush" in plabel and "att" in plabel):
            p["carries"] = max(p["carries"], float(np.clip(proj, 1.0, 26.0)))
            stat_key = "carries"
        elif "rec" in plabel and "yd" in plabel and "rush" not in plabel:
            cap_y = 62.0 if p["pos"] == "RB" else 135.0
            p["rec_yds"] = max(p["rec_yds"], float(np.clip(proj, 4.0, cap_y)))
            stat_key = "rec_yds"
        elif ("reception" in plabel or "catch" in plabel or re.search(r"\brecs?\b", plabel)) and "yd" not in plabel and "td" not in plabel:
            cap_r = 6.2 if p["pos"] == "RB" else 10.5
            p["recs"] = max(p["recs"], float(np.clip(proj, 0.5, cap_r)))
            stat_key = "recs"

        if stat_key and ckey not in seen_prop_keys:
            seen_prop_keys.add(ckey)
            tracked_props.append({
                "team": team, "pid": pid, "player": pname, "pos": p["pos"],
                "market": str(meta.get("prop_label") or leg.get("market") or stat_key),
                "stat_key": stat_key, "line": round(active_line, 1), "model_proj": round(proj, 1),
            })

    for leg in game_legs:
        if any(pid in hidden_ids for pid in leg.get("player_ids", [])):
            continue
        lbl = str(leg.get("label", "")).lower()
        if "anytime td" in lbl and str(leg.get("team", "")).upper() == team:
            pids = leg.get("player_ids") or []
            if pids and str(pids[0]) in players:
                p_td = _safe_float(leg.get("model_prob"), 0.25)
                players[str(pids[0])]["td_proj"] = max(
                    players[str(pids[0])]["td_proj"], -math.log(max(0.05, 1.0 - min(0.92, p_td)))
                )

    qbs = sorted([p for p in players.values() if p["pos"] == "QB"], key=lambda x: (x["pass_yds"], x["att"]), reverse=True)
    rbs = sorted([p for p in players.values() if p["pos"] == "RB"], key=lambda x: (x["rush_yds"], x["carries"], x["rec_yds"]), reverse=True)
    recs = sorted([p for p in players.values() if p["pos"] in ("WR", "TE")], key=lambda x: (x["rec_yds"], x["recs"]), reverse=True)

    for rp in (team_rosters or {}).get(team, []):
        rpid = str(rp.get("pid", ""))
        if rpid in hidden_ids or rpid in players:
            continue
        rpos = str(rp.get("pos", "")).upper()
        base_entry = {
            "pid": rpid, "name": rp["player"], "abbr": _abbr_name(rp["player"]),
            "pos": rpos, "jersey": str(rp.get("jersey", "")),
            "pass_yds": 215.0 if rpos == "QB" else 0.0, "pass_tds": 1.35 if rpos == "QB" else 0.0,
            "comp": 20.0 if rpos == "QB" else 0.0, "att": 32.0 if rpos == "QB" else 0.0, "ints": 0.75,
            "rush_yds": 55.0 if rpos == "RB" else (18.0 if rpos == "QB" else 2.0),
            "carries": 13.0 if rpos == "RB" else (3.5 if rpos == "QB" else 0.2),
            "rec_yds": 46.0 if rpos == "WR" else (34.0 if rpos == "TE" else 14.0),
            "recs": 3.6 if rpos == "WR" else (3.1 if rpos == "TE" else 1.8),
            "td_proj": 0.35,
        }
        if rpos == "QB" and not qbs:
            qbs.append(base_entry)
        elif rpos == "RB" and len(rbs) < 2:
            rbs.append(base_entry)
        elif rpos in ("WR", "TE") and len(recs) < 4:
            recs.append(base_entry)

    if not qbs:
        qbs.append({"pid": f"{team}_QB1", "name": f"{team} QB1", "abbr": f"{team} QB1", "pos": "QB", "jersey": "1",
                    "pass_yds": 225.0, "pass_tds": 1.4, "comp": 21.0, "att": 33.0, "ints": 0.75, "rush_yds": 18.0, "carries": 3.5, "rec_yds": 0.0, "recs": 0.0, "td_proj": 0.15})
    while len(rbs) < 2:
        idx = len(rbs) + 1
        rbs.append({"pid": f"{team}_RB{idx}", "name": f"{team} RB{idx}", "abbr": f"{team} RB{idx}", "pos": "RB", "jersey": str(20 + idx),
                    "pass_yds": 0.0, "pass_tds": 0.0, "comp": 0.0, "att": 0.0, "ints": 0.0, "rush_yds": 58.0 if idx == 1 else 24.0,
                    "carries": 14.0 if idx == 1 else 6.0, "rec_yds": 18.0 if idx == 1 else 8.0, "recs": 2.2 if idx == 1 else 1.0, "td_proj": 0.45 if idx == 1 else 0.18})
    while len(recs) < 4:
        idx = len(recs) + 1
        pos_f = "TE" if idx == 4 else "WR"
        recs.append({"pid": f"{team}_{pos_f}{idx}", "name": f"{team} {pos_f}{idx}", "abbr": f"{team} {pos_f}{idx}", "pos": pos_f, "jersey": str(80 + idx),
                     "pass_yds": 0.0, "pass_tds": 0.0, "comp": 0.0, "att": 0.0, "ints": 0.0, "rush_yds": 0.0, "carries": 0.0,
                     "rec_yds": max(20.0, 66.0 - idx * 12.0), "recs": max(2.0, 5.0 - idx * 0.8), "td_proj": max(0.15, 0.45 - idx * 0.07)})

    qb = qbs[0]
    if qb["pass_yds"] < 80:
        qb["pass_yds"] = 220.0
    if qb["att"] < 15:
        qb["att"] = max(24.0, qb["pass_yds"] / 7.1)
    if qb["comp"] < 10:
        qb["comp"] = qb["att"] * 0.65

    # ---- CALIBRATE MISSING RECEPTIONS / REC YDS & REALISTIC RB TARGET SHARE ----
    pass_catchers = recs[:4] + rbs[:2]
    for idx_pc, p in enumerate(pass_catchers):
        ppos = p["pos"]
        def_ypc = 8.2 if ppos == "RB" else (10.5 if ppos == "TE" else 12.6)
        if p["recs"] <= 0.1 and p["rec_yds"] > 1.0:
            p["recs"] = round(p["rec_yds"] / def_ypc, 2)
        elif p["rec_yds"] <= 1.0 and p["recs"] > 0.1:
            p["rec_yds"] = round(p["recs"] * def_ypc, 1)
        elif p["recs"] <= 0.1 and p["rec_yds"] <= 1.0:
            if ppos == "RB":
                p["recs"] = 2.0 if idx_pc == len(recs[:4]) else 0.9
                p["rec_yds"] = p["recs"] * 8.0
            elif ppos == "TE":
                p["recs"] = 2.8; p["rec_yds"] = 29.0
            else:
                p["recs"] = 3.0; p["rec_yds"] = 38.0

        # Positional realism bounds (stops RBs from mimicking WR1 volume or Y/R)
        if ppos == "RB":
            p["recs"] = float(np.clip(p["recs"], 0.6, 5.5))
            p["rec_yds"] = float(np.clip(p["rec_yds"], 5.0, 52.0))
            p["ypc"] = float(np.clip(p["rec_yds"] / max(0.8, p["recs"]), 5.5, 9.6))
        elif ppos == "TE":
            p["recs"] = float(np.clip(p["recs"], 1.2, 8.5))
            p["ypc"] = float(np.clip(p["rec_yds"] / max(1.0, p["recs"]), 7.8, 13.5))
        else:
            p["recs"] = float(np.clip(p["recs"], 1.5, 10.0))
            p["ypc"] = float(np.clip(p["rec_yds"] / max(1.0, p["recs"]), 9.2, 16.5))

    # Build target weights strictly from projected receptions, with NFL RB room cap (<= 22% share)
    wrte_weights = [max(1.2, p["recs"]) for p in recs[:4]]
    rb_weights = [max(0.4, p["recs"] * 0.80) for p in rbs[:2]]
    wrte_sum = sum(wrte_weights)
    rb_sum = sum(rb_weights)
    max_rb_sum = wrte_sum * (0.22 / 0.78)  # RB room <= 22% of total team pass targets
    if rb_sum > max_rb_sum and rb_sum > 0:
        scale_rb = max_rb_sum / rb_sum
        rb_weights = [w * scale_rb for w in rb_weights]
    rec_weights = wrte_weights + rb_weights

    # Calibrate carries for RBs/QB
    rushers = rbs[:2] + [qb]
    rush_weights = [max(4.0, p["carries"] * 4.5 + p["rush_yds"] * 0.55) for p in rbs[:2]] + [max(2.5, qb["carries"] * 3.0 + qb["rush_yds"] * 0.35)]

    unit = {
        "team": team,
        "qb": qb,
        "rbs": rbs[:2],
        "recs": recs[:4],
        "pass_catchers": pass_catchers,
        "rec_weights": rec_weights,
        "rushers": rushers,
        "rush_weights": rush_weights,
        "kicker": f"{team} K",
        "punter": f"{team} P",
    }
    return unit, tracked_props


# ==============================================================================
# 3. FULL PLAY-BY-PLAY NFL GAME SIMULATOR (CALIBRATED + COIN TOSS + FINAL BOX)
# ==============================================================================
def _live_win_prob(score_diff_home: int, seconds_rem: int, base_home_spread: float) -> float:
    frac = max(0.0, min(1.0, seconds_rem / 3600.0))
    effective_margin = score_diff_home + base_home_spread * (frac ** 0.85)
    denom = max(1.8, 13.5 * math.sqrt(max(0.015, frac)))
    z = effective_margin / denom
    wp = 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
    return float(max(0.01, min(0.99, wp)))


def _fmt_clock(sec_left: int) -> str:
    s = max(0, int(sec_left))
    return f"{s // 60}:{s % 60:02d}"


def _fmt_spot(abs_yd: int, away: str, home: str) -> str:
    y = int(max(1, min(99, abs_yd)))
    if y == 50:
        return "50"
    return f"{away} {y}" if y < 50 else f"{home} {100 - y}"

def _quant_offense_profile(ctx: dict, side: str, base_eff: float) -> dict:
    """Builds separate pass/rush efficiency multipliers and a PROE-driven pass rate from quant_sim."""
    opp = "home" if side == "away" else "away"
    q = ctx.get("quant_sim") or {}
    if not q.get("enabled", False):
        return {
            "base_pass_rate": 0.565 + (0.035 if base_eff > 1.05 else -0.02),
            "pass_eff": base_eff,
            "rush_eff": base_eff,
        }

    # Matches colten_quant.py convention: positive pass_def/rush_def = stronger defense
    pass_edge = _safe_float(q.get(f"{side}_pass_off"), 0.0) - _safe_float(q.get(f"{opp}_pass_def"), 0.0)
    rush_edge = _safe_float(q.get(f"{side}_rush_off"), 0.0) - _safe_float(q.get(f"{opp}_rush_def"), 0.0)
    proe = float(np.clip(_safe_float(q.get(f"{side}_proe"), 0.0), -0.08, 0.08))
    pass_w = float(np.clip(_safe_float(q.get("pass_weight"), 0.72), 0.50, 0.95))

    matchup_lean = float(np.clip(0.18 * (pass_edge - rush_edge), -0.045, 0.045))
    base_pass_rate = float(np.clip(0.565 + proe + matchup_lean, 0.44, 0.70))

    pass_factor = float(np.clip(1.0 + 0.48 * pass_edge * (pass_w / 0.72), 0.82, 1.22))
    rush_factor = float(np.clip(1.0 + 0.48 * rush_edge * ((1.0 - pass_w) / 0.28), 0.82, 1.22))

    return {
        "base_pass_rate": base_pass_rate,
        "pass_eff": float(np.clip(base_eff * pass_factor, 0.65, 1.48)),
        "rush_eff": float(np.clip(base_eff * rush_factor, 0.65, 1.48)),
    }

def _simulate_single_game(
    ctx: dict,
    away_unit: dict,
    home_unit: dict,
    seed: int,
    record_plays: bool = True,
) -> dict:
    rng = random.Random(seed)
    away = ctx["away"]
    home = ctx["home"]
    units = {away: away_unit, home: home_unit}
    opp_of = {away: home, home: away}

    eff = {
        away: float(np.clip(ctx["proj_away"] / 22.0, 0.68, 1.42)),
        home: float(np.clip(ctx["proj_home"] / 22.0, 0.68, 1.42)),
    }
    prof_by_tm = {
        away: _quant_offense_profile(ctx, "away", eff[away]),
        home: _quant_offense_profile(ctx, "home", eff[home]),
    }
    wx_pass_pen = 0.045 if ctx["wx_type"] in ("rain", "snow") else (0.025 if ctx["wx_type"] == "wind" else 0.0)
    wx_yd_mult = 0.92 if ctx["wx_type"] in ("rain", "snow") else (0.96 if ctx["wx_type"] == "wind" else 1.0)

    scores = {away: 0, home: 0}
    q_scores = {away: [0, 0, 0, 0, 0], home: [0, 0, 0, 0, 0]}
    stats: dict[str, dict] = {}

    def get_st(team_ab: str, p_obj: dict) -> dict:
        pid = p_obj["pid"]
        if pid not in stats:
            stats[pid] = {
                "pid": pid, "team": team_ab, "name": p_obj["name"], "abbr": p_obj["abbr"], "pos": p_obj["pos"],
                "comp": 0, "att": 0, "pass_yds": 0, "pass_tds": 0, "ints": 0, "sacks": 0,
                "carries": 0, "rush_yds": 0, "rush_tds": 0,
                "recs": 0, "targets": 0, "rec_yds": 0, "rec_tds": 0,
            }
        return stats[pid]

    for tm_ab, u in units.items():
        get_st(tm_ab, u["qb"])
        for p in u["rbs"]:
            get_st(tm_ab, p)
        for p in u["recs"]:
            get_st(tm_ab, p)

    def add_pts(tm_ab: str, pts: int, q_num: int):
        scores[tm_ab] += pts
        q_idx = min(4, max(0, q_num - 1))
        q_scores[tm_ab][q_idx] += pts

    plays: list[dict] = []
    play_id = 0

    def to_abs(poss_tm: str, own_yd: int) -> int:
        y = int(max(0, min(100, own_yd)))
        return y if poss_tm == away else (100 - y)

    def snapshot_box() -> dict:
        return {
            pid: [
                v["comp"], v["att"], v["pass_yds"], v["pass_tds"], v["ints"],
                v["carries"], v["rush_yds"], v["rush_tds"],
                v["recs"], v["rec_yds"], v["rec_tds"],
            ]
            for pid, v in stats.items()
        }

    def log_play(
        qtr: int, sec_left: int, poss_tm: str, down: int, togo: int,
        start_own: int, end_own: int, ptype: str, result: str, yards: int,
        desc: str, primary: str = "", secondary: str = "",
        route: str = "", air_yds: int = 0, is_td: bool = False,
        is_turnover: bool = False, is_score: bool = False, extra: dict | None = None,
    ):
        nonlocal play_id
        if not record_plays:
            return
        play_id += 1
        total_sec_rem = max(0, (4 - min(4, qtr)) * 900 + sec_left) if qtr <= 4 else max(0, sec_left)
        home_wp = _live_win_prob(scores[home] - scores[away], total_sec_rem, ctx["model_spread"])
        s_abs = to_abs(poss_tm, start_own)
        e_abs = to_abs(poss_tm, end_own)
        fd_abs = to_abs(poss_tm, min(100, start_own + togo))
        item = {
            "id": play_id, "qtr": qtr, "clock": _fmt_clock(sec_left), "poss": poss_tm,
            "down": down, "togo": togo, "spot": _fmt_spot(s_abs, away, home),
            "s_abs": s_abs, "e_abs": e_abs, "fd_abs": fd_abs, "type": ptype,
            "result": result, "yards": int(yards), "desc": desc, "p1": primary, "p2": secondary,
            "route": route, "air_yds": int(air_yds), "td": bool(is_td), "to": bool(is_turnover),
            "score": bool(is_score), "away_sc": scores[away], "home_sc": scores[home],
            "home_wp": round(home_wp * 100.0, 1), "box": snapshot_box(),
        }
        if extra:
            item.update(extra)
        plays.append(item)

    # ---- OPENING COIN TOSS ----
    coin_face = "HEADS" if rng.random() < 0.5 else "TAILS"
    toss_winner = home if rng.random() < 0.5 else away
    toss_defers = rng.random() < 0.80
    first_rec = opp_of[toss_winner] if toss_defers else toss_winner
    second_rec = opp_of[first_rec]
    toss_action = "defers to the 2nd half" if toss_defers else "elects to RECEIVE"

    log_play(
        1, 900, first_rec, 1, 10, 50, 50, "coin_toss", f"{coin_face} • {toss_winner}", 0,
        f"🪙 COIN TOSS: Lands on {coin_face}! {toss_winner} wins the toss and {toss_action} — {first_rec} will receive the opening kickoff.",
        primary=away, secondary=home,
        extra={"coin_face": coin_face, "toss_winner": toss_winner, "toss_choice": "DEFER" if toss_defers else "RECEIVE", "first_rec": first_rec},
    )

    def do_kickoff(kicking_tm: str, rec_tm: str, qtr: int, sec_left: int) -> tuple[int, int]:
        if rng.random() < 0.72:
            ret_own = 30
            log_play(qtr, sec_left, rec_tm, 1, 10, 0, ret_own, "kickoff", "Touchback", 30,
                     f"{kicking_tm} kicks off into the end zone — touchback to the {rec_tm} 30.",
                     primary=units[kicking_tm]["kicker"], secondary=units[rec_tm]["rbs"][-1]["abbr"])
            return ret_own, max(0, sec_left - 2)
        ret_own = int(max(16, min(46, rng.gauss(27, 6.5))))
        log_play(qtr, sec_left, rec_tm, 1, 10, 4, ret_own, "kickoff", f"{ret_own - 4} yd return", ret_own - 4,
                 f"{kicking_tm} kicks off, {units[rec_tm]['rbs'][-1]['abbr']} returns {ret_own - 4} yards to the {rec_tm} {ret_own}.",
                 primary=units[kicking_tm]["kicker"], secondary=units[rec_tm]["rbs"][-1]["abbr"])
        return ret_own, max(0, sec_left - 6)

    qtr = 1
    sec_left = 900
    poss = first_rec
    own_yd, sec_left = do_kickoff(opp_of[poss], poss, qtr, sec_left)
    down = 1
    togo = 10
    second_half_started = False
    ot_started = False
    max_plays = 190
    loop_count = 0

    while loop_count < max_plays:
        loop_count += 1

        if sec_left <= 0:
            if qtr == 1:
                qtr = 2; sec_left = 900
            elif qtr == 2:
                qtr = 3; sec_left = 900
                if not second_half_started:
                    second_half_started = True
                    poss = second_rec
                    own_yd, sec_left = do_kickoff(opp_of[poss], poss, qtr, sec_left)
                    down, togo = 1, 10
            elif qtr == 3:
                qtr = 4; sec_left = 900
            elif qtr == 4:
                if scores[away] != scores[home]:
                    break
                qtr = 5; sec_left = 600
                if not ot_started:
                    ot_started = True
                    poss = away if rng.random() < 0.5 else home
                    own_yd, sec_left = do_kickoff(opp_of[poss], poss, qtr, sec_left)
                    down, togo = 1, 10
            else:
                break

        u = units[poss]
        qb = u["qb"]
        qb_st = get_st(poss, qb)
        prof = prof_by_tm[poss]
        p_eff = prof["pass_eff"]
        r_eff = prof["rush_eff"]
        score_diff = scores[poss] - scores[opp_of[poss]]
        hurry_up = (qtr in (2, 4, 5) and sec_left <= 150 and score_diff <= 3)

        # ---- 4TH DOWN DECISIONS ----
        if down == 4:
            fg_dist = (100 - own_yd) + 17
            need_td_late = (qtr >= 4 and sec_left <= 240 and score_diff < -3)
            go_for_it = (
                (need_td_late and own_yd >= 35)
                or (togo <= 2 and 45 <= own_yd <= 68 and rng.random() < 0.42)
                or (togo <= 1 and own_yd >= 96 and rng.random() < 0.50)
            )
            if not go_for_it:
                if fg_dist <= 56 and (not need_td_late or score_diff >= -3):
                    make_p = float(np.clip(0.985 - max(0, fg_dist - 25) * 0.011 - (0.04 if ctx["wx_type"] != "clear" else 0.0), 0.45, 0.99))
                    if rng.random() < make_p:
                        add_pts(poss, 3, qtr)
                        log_play(qtr, sec_left, poss, 4, togo, own_yd, 100, "fg_good", f"{fg_dist} yd FG GOOD", 0,
                                 f"🥅 {poss} {fg_dist}-yard field goal is GOOD! ({away} {scores[away]} – {home} {scores[home]})",
                                 primary=u["kicker"], is_score=True)
                        sec_left = max(0, sec_left - 5)
                        if qtr == 5 and scores[away] != scores[home]:
                            break
                        poss = opp_of[poss]
                        own_yd, sec_left = do_kickoff(opp_of[poss], poss, qtr, sec_left)
                        down, togo = 1, 10
                        continue
                    else:
                        log_play(qtr, sec_left, poss, 4, togo, own_yd, 100, "fg_miss", f"{fg_dist} yd FG MISSED", 0,
                                 f"❌ {poss} {fg_dist}-yard field goal drifts wide — turnover on downs!",
                                 primary=u["kicker"], is_turnover=True)
                        sec_left = max(0, sec_left - 5)
                        poss = opp_of[poss]
                        own_yd = max(20, 100 - own_yd)
                        down, togo = 1, 10
                        continue
                else:
                    punt_yds = int(max(30, min(62, rng.gauss(46, 6))))
                    land = own_yd + punt_yds
                    if land >= 100:
                        opp_own = 20; end_own = 100
                        desc = f"{poss} punts {100 - own_yd} yards into the end zone — touchback."
                    else:
                        ret = int(max(0, rng.gauss(6, 5)))
                        opp_own = max(5, min(95, (100 - land) + ret))
                        end_own = 100 - opp_own
                        desc = f"{poss} punts {punt_yds} yards to the {_fmt_spot(to_abs(opp_of[poss], opp_own), away, home)}."
                    log_play(qtr, sec_left, poss, 4, togo, own_yd, end_own, "punt", f"{punt_yds} yd punt", punt_yds,
                             desc, primary=u["punter"])
                    sec_left = max(0, sec_left - 8)
                    poss = opp_of[poss]; own_yd = opp_own; down, togo = 1, 10
                    continue

        # ---- PLAY CALLING ----
        base_pass_rate = prof["base_pass_rate"] - wx_pass_pen
        if down == 3 and togo >= 4:
            base_pass_rate += 0.24
        elif down == 2 and togo >= 8:
            base_pass_rate += 0.12
        elif down == 1 and togo == 10:
            base_pass_rate -= 0.08
        if score_diff <= -7 and qtr >= 3:
            base_pass_rate += 0.12
        elif score_diff >= 10 and qtr == 4:
            base_pass_rate -= 0.20
        if hurry_up:
            base_pass_rate = max(base_pass_rate, 0.84)
        if own_yd >= 95:
            base_pass_rate -= 0.10
        is_pass = rng.random() < float(np.clip(base_pass_rate, 0.24, 0.90))

        max_gain = 100 - own_yd
        runoff = rng.randint(13, 21) if hurry_up else rng.randint(29, 40)

        if is_pass:
            sack_p = float(np.clip(0.068 / math.sqrt(p_eff), 0.038, 0.105))
            if rng.random() < sack_p:
                loss = rng.randint(4, 10)
                new_own = max(1, own_yd - loss)
                qb_st["sacks"] += 1
                log_play(qtr, sec_left, poss, down, togo, own_yd, new_own, "sack", f"SACK -{loss} yds", -loss,
                         f"💥 {qb['abbr']} SACKED by {opp_of[poss]} pass rush for a loss of {loss} yards!",
                         primary=qb["abbr"], secondary=f"{opp_of[poss]} DL")
                own_yd = new_own; down += 1; togo += loss
                sec_left = max(0, sec_left - (18 if hurry_up else rng.randint(28, 36)))
                if down > 4:
                    poss = opp_of[poss]; own_yd = 100 - own_yd; down, togo = 1, 10
                continue

            qb_st["att"] += 1
            tgt = rng.choices(u["pass_catchers"], weights=u["rec_weights"], k=1)[0]
            tgt_st = get_st(poss, tgt)
            tgt_st["targets"] += 1
            route = (
                rng.choice(["screen", "out", "curl"])
                if tgt["pos"] == "RB"
                else rng.choice(["slant", "post", "out", "curl", "corner", "go"])
            )

            int_p = float(np.clip((qb["ints"] / max(24.0, qb["att"])) * (1.05 / p_eff), 0.010, 0.042))
            if rng.random() < int_p:
                qb_st["ints"] += 1
                air = min(max_gain, rng.randint(6, 26))
                pick_own = min(99, own_yd + air)
                ret = rng.randint(4, 22)
                opp_own = min(96, max(5, (100 - pick_own) + ret))
                log_play(qtr, sec_left, poss, down, togo, own_yd, 100 - opp_own, "int", "INTERCEPTED!", 0,
                         f"🚨 INTERCEPTION! {qb['abbr']}'s pass intended for {tgt['abbr']} is PICKED OFF by {opp_of[poss]} ({ret} yd return)!",
                         primary=qb["abbr"], secondary=f"{opp_of[poss]} DB", route=route, air_yds=air, is_turnover=True)
                sec_left = max(0, sec_left - 10)
                poss = opp_of[poss]; own_yd = opp_own; down, togo = 1, 10
                continue

            # Position-aware completion rate (RB checkdowns slightly higher catch %, shorter air yards)
            pos_comp_adj = 0.06 if tgt["pos"] == "RB" else (0.02 if tgt["pos"] == "TE" else -0.01)
            base_comp = float(np.clip((qb["comp"] / max(18.0, qb["att"])) * (0.94 + 0.08 * p_eff) + pos_comp_adj - wx_pass_pen, 0.48, 0.80))
            if own_yd >= 90:
                base_comp -= 0.09
            if rng.random() < base_comp:
                # Position-calibrated yards per catch (prevents RBs from getting WR deep-ball averages)
                tgt_ypc = float(tgt.get("ypc", 8.0 if tgt["pos"] == "RB" else 11.8)) * (0.93 + 0.07 * p_eff) * wx_yd_mult
                if tgt["pos"] == "RB":
                    raw_yds = rng.expovariate(1.0 / max(3.8, tgt_ypc - 1.2)) + rng.uniform(-1.0, 2.0)
                    if rng.random() < 0.025 * p_eff:
                        raw_yds += rng.uniform(8.0, 20.0)
                else:
                    raw_yds = rng.expovariate(1.0 / max(5.5, tgt_ypc - 1.5)) + rng.uniform(-1.0, 3.0)
                    if rng.random() < 0.06 * p_eff:
                        raw_yds += rng.uniform(12.0, 30.0)
                gain = int(max(1, min(max_gain, round(raw_yds))))
                air = (
                    int(max(1, min(gain, round(gain * rng.uniform(0.15, 0.45)))))
                    if tgt["pos"] == "RB"
                    else int(max(1, min(gain, round(gain * rng.uniform(0.45, 0.85)))))
                )

                qb_st["comp"] += 1; qb_st["pass_yds"] += gain
                tgt_st["recs"] += 1; tgt_st["rec_yds"] += gain
                new_own = own_yd + gain

                if new_own >= 100:
                    qb_st["pass_tds"] += 1; tgt_st["rec_tds"] += 1
                    xp_good = rng.random() < 0.945
                    add_pts(poss, 7 if xp_good else 6, qtr)
                    log_play(qtr, sec_left, poss, down, togo, own_yd, 100, "pass", f"TD! +{gain} yds", gain,
                             f"🎉 TOUCHDOWN {poss}! {qb['abbr']} fires to {tgt['abbr']} for {gain} yards! ({away} {scores[away]} – {home} {scores[home]})",
                             primary=qb["abbr"], secondary=tgt["abbr"], route=route, air_yds=air, is_td=True, is_score=True)
                    sec_left = max(0, sec_left - 8)
                    if qtr == 5 and scores[away] != scores[home]:
                        break
                    poss = opp_of[poss]
                    own_yd, sec_left = do_kickoff(opp_of[poss], poss, qtr, sec_left)
                    down, togo = 1, 10
                    continue
                else:
                    first_txt = " — FIRST DOWN!" if gain >= togo else ""
                    log_play(qtr, sec_left, poss, down, togo, own_yd, new_own, "pass", f"+{gain} yds", gain,
                             f"{qb['abbr']} pass complete to {tgt['abbr']} for {gain} yards{first_txt}",
                             primary=qb["abbr"], secondary=tgt["abbr"], route=route, air_yds=air)
                    own_yd = new_own
                    if gain >= togo:
                        down, togo = 1, min(10, 100 - own_yd)
                    else:
                        down += 1; togo -= gain
                    sec_left = max(0, sec_left - runoff)
            else:
                air = min(max_gain, rng.randint(2, 10) if tgt["pos"] == "RB" else rng.randint(5, 22))
                log_play(qtr, sec_left, poss, down, togo, own_yd, own_yd, "inc", "Incomplete", 0,
                         f"{qb['abbr']} pass incomplete intended for {tgt['abbr']}.",
                         primary=qb["abbr"], secondary=tgt["abbr"], route=route, air_yds=air)
                down += 1; sec_left = max(0, sec_left - rng.randint(5, 8))
        else:
            runner = rng.choices(u["rushers"], weights=u["rush_weights"], k=1)[0]
            r_st = get_st(poss, runner)
            r_st["carries"] += 1

            if rng.random() < 0.009:
                f_gain = rng.randint(0, min(5, max_gain))
                f_own = min(98, own_yd + f_gain)
                log_play(qtr, sec_left, poss, down, togo, own_yd, f_own, "fumble", "FUMBLE LOST!", f_gain,
                         f"🔥 FUMBLE! {runner['abbr']} loses the football and {opp_of[poss]} recovers!",
                         primary=qb["abbr"], secondary=runner["abbr"], is_turnover=True)
                sec_left = max(0, sec_left - 10)
                poss = opp_of[poss]; own_yd = 100 - f_own; down, togo = 1, 10
                continue

            base_ypc = (runner["rush_yds"] / max(3.0, runner["carries"])) if runner["carries"] >= 2 else 4.3
            base_ypc = float(np.clip(base_ypc, 3.2, 6.2)) * (0.93 + 0.07 * r_eff)
            raw_r = rng.expovariate(1.0 / max(2.8, base_ypc)) + rng.uniform(-1.5, 1.2)
            if rng.random() < 0.05 * r_eff:
                raw_r += rng.uniform(10.0, 26.0)
            gain = int(max(-3, min(max_gain, round(raw_r))))
            r_st["rush_yds"] += gain
            new_own = max(1, own_yd + gain)
            lane = "scramble" if runner["pos"] == "QB" else rng.choice(["left", "middle", "right"])

            if new_own >= 100:
                r_st["rush_tds"] += 1
                xp_good = rng.random() < 0.945
                add_pts(poss, 7 if xp_good else 6, qtr)
                log_play(qtr, sec_left, poss, down, togo, own_yd, 100, "run", f"TD! +{gain} yds", gain,
                         f"🎉 TOUCHDOWN {poss}! {runner['abbr']} powers in from {gain} yards out! ({away} {scores[away]} – {home} {scores[home]})",
                         primary=qb["abbr"], secondary=runner["abbr"], route=lane, is_td=True, is_score=True)
                sec_left = max(0, sec_left - 7)
                if qtr == 5 and scores[away] != scores[home]:
                    break
                poss = opp_of[poss]
                own_yd, sec_left = do_kickoff(opp_of[poss], poss, qtr, sec_left)
                down, togo = 1, 10
                continue
            else:
                verb = "scrambles" if runner["pos"] == "QB" else f"rushes {lane}"
                first_txt = " — FIRST DOWN!" if gain >= togo else ""
                log_play(qtr, sec_left, poss, down, togo, own_yd, new_own, "run", f"{gain:+d} yds", gain,
                         f"{runner['abbr']} {verb} for {gain} yards{first_txt}",
                         primary=qb["abbr"], secondary=runner["abbr"], route=lane)
                own_yd = new_own
                if gain >= togo:
                    down, togo = 1, min(10, 100 - own_yd)
                else:
                    down += 1; togo -= gain
                sec_left = max(0, sec_left - (runoff + 4))

        if down > 4:
            poss = opp_of[poss]
            own_yd = max(1, min(99, 100 - own_yd))
            down, togo = 1, 10

    if record_plays:
        winner_ab = home if scores[home] > scores[away] else (away if scores[away] > scores[home] else "TIE")
        log_play(
            qtr, 0, winner_ab if winner_ab != "TIE" else home, 1, 10, 50, 50, "final_box",
            f"FINAL: {away} {scores[away]} – {home} {scores[home]}", 0,
            f"🏆 FINAL SCORE: {away} {scores[away]}, {home} {scores[home]} — Full Sim Box Score & MVP.",
            primary=winner_ab,
        )
        if plays:
            plays[-1]["home_wp"] = 100.0 if scores[home] > scores[away] else (0.0 if scores[away] > scores[home] else 50.0)

    return {
        "seed": seed,
        "away_score": scores[away],
        "home_score": scores[home],
        "q_scores": q_scores,
        "has_ot": (qtr >= 5),
        "plays": plays,
        "stats": stats,
    }


# ==============================================================================
# 4. 1,000-SIM ENGINE + TRUE CONSENSUS PICKER + 3-STYLE SIM PARLAY STUDIO
# ==============================================================================
_ALT_RUNGS = {
    "pass_yds": [150, 175, 200, 225, 250, 275, 300, 325, 350],
    "pass_tds": [1, 2, 3, 4],
    "rush_yds": [15, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 125],
    "rec_yds":  [15, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 125],
    "recs":     [2, 3, 4, 5, 6, 7, 8, 9],
}

# Hard floor on individual Fair Leg Odds: NEVER juicier than -1500 (<= 93.75% implied prob)
_MIN_FAIR_LEG_ODDS = -1500


def _pick_tier_rung(
    true_val: float,
    sim_vals: list[float],
    market_key: str,
    target_hr: float,
    min_hr: float,
    max_hr: float,
) -> tuple[float | None, float, int]:
    """
    Finds the best sportsbook alt rung that:
      1) STRICTLY HIT in the True Consensus Sim (rung <= true_val),
      2) Has Fair Leg Odds >= -1500 (so it is actually available on FanDuel/DraftKings),
      3) Sits closest to the requested tier's target hit rate (Conservative / Middle / Juiced).
    """
    rungs = _ALT_RUNGS.get(market_key, [])
    if not rungs or not sim_vals:
        return None, 0.0, 0
    n = len(sim_vals)

    eligible = []
    for r in rungs:
        if r > true_val:
            continue
        hr = sum(1 for v in sim_vals if v >= r) / n
        f_odds = _prob_to_american(hr)
        if f_odds < _MIN_FAIR_LEG_ODDS:
            continue  # Skip unbettable -2000 / -5000 legs
        if min_hr <= hr <= max_hr:
            eligible.append((abs(hr - target_hr), r, hr, f_odds))

    if not eligible:
        # Fallback: accept any strictly-hit rung with Fair Odds >= -1500 and hr >= 0.22
        for r in rungs:
            if r > true_val:
                continue
            hr = sum(1 for v in sim_vals if v >= r) / n
            f_odds = _prob_to_american(hr)
            if f_odds >= _MIN_FAIR_LEG_ODDS and hr >= 0.22:
                eligible.append((abs(hr - target_hr), r, hr, f_odds))

    if not eligible:
        return None, 0.0, 0
    eligible.sort(key=lambda x: x[0])
    _, best_r, best_hr, best_odds = eligible[0]
    return float(best_r), best_hr, best_odds


def _build_tier_parlay_pool(
    tier_name: str,
    target_hr: float,
    min_hr: float,
    max_hr: float,
    roster_objs: dict,
    true_stats: dict,
    dist_map: dict,
    away_scores: list[int],
    home_scores: list[int],
    true_sim: dict,
    ctx: dict,
    n_sims: int,
) -> tuple[list[dict], dict[int, float]]:
    """Builds up to 16 strictly-hit, SGP-legal, >= -1500 Fair Odds legs for a specific parlay tier."""
    away = ctx["away"]
    home = ctx["home"]
    win_ab = home if true_sim["home_score"] >= true_sim["away_score"] else away
    win_margin_true = (true_sim["home_score"] - true_sim["away_score"]) if win_ab == home else (true_sim["away_score"] - true_sim["home_score"])
    true_tot = true_sim["away_score"] + true_sim["home_score"]

    cands = []
    for pid, pinfo in roster_objs.items():
        ts = true_stats.get(pid) or {}
        pos = pinfo["pos"]
        tm = pinfo["team"]
        abbr = pinfo["abbr"]
        full_nm = pinfo["name"]

        if pos == "QB":
            checks = [
                ("pass_yds", "Pass Yds", float(ts.get("pass_yds", 0))),
                ("pass_tds", "Pass TDs", float(ts.get("pass_tds", 0))),
                ("rush_yds", "Rush Yds", float(ts.get("rush_yds", 0))),
            ]
        elif pos == "RB":
            checks = [
                ("rush_yds", "Rush Yds", float(ts.get("rush_yds", 0))),
                ("rec_yds",  "Rec Yds",  float(ts.get("rec_yds", 0))),
                ("recs",     "Recs",     float(ts.get("recs", 0))),
            ]
        else:
            checks = [
                ("rec_yds",  "Rec Yds",  float(ts.get("rec_yds", 0))),
                ("recs",     "Recs",     float(ts.get("recs", 0))),
            ]

        for sk, disp_stat, t_val in checks:
            if t_val <= 0:
                continue
            s_vals = dist_map[(pid, sk)]
            rung, hr, f_odds = _pick_tier_rung(t_val, s_vals, sk, target_hr, min_hr, max_hr)
            if rung is None or f_odds < _MIN_FAIR_LEG_ODDS:
                continue
            rung_int = int(round(rung))
            unit_lbl = "Pass TD" if (sk == "pass_tds" and rung_int == 1) else disp_stat
            cands.append({
                "id": f"sim_{tier_name}_{pid}_{sk}_{rung_int}",
                "conflict_key": f"sim_alt_{pid}_{sk}",
                "pid": pid,
                "player": full_nm,
                "abbr": abbr,
                "team": tm,
                "pos": pos,
                "market": f"{disp_stat} (Alt)",
                "stat_key": sk,
                "alt_line": rung_int,
                "true_sim_val": int(round(t_val)),
                "label": f"{abbr} {rung_int}+ {unit_lbl}",
                "sim_hit_rate": round(hr, 4),
                "fair_odds": f_odds,
                "hits_arr": [1 if v >= rung else 0 for v in s_vals],
                "is_game": False,
                "fit_score": abs(hr - target_hr),
            })

        # Anytime TD — strictly for players who actually scored a TD in the True Sim
        td_true = int(ts.get("rush_tds", 0) + ts.get("rec_tds", 0))
        if td_true >= 1:
            s_vals = dist_map[(pid, "anytime_td")]
            hr = sum(1 for v in s_vals if v >= 1) / max(1, n_sims)
            f_odds = _prob_to_american(hr)
            if f_odds >= _MIN_FAIR_LEG_ODDS and hr >= 0.22:
                # Prioritize TDs slightly earlier in Juiced & Middle tiers, later in Conservative
                td_fit = abs(hr - target_hr) + (0.28 if tier_name == "cons" else (0.04 if tier_name == "mid" else -0.06))
                cands.append({
                    "id": f"sim_{tier_name}_{pid}_atd_1",
                    "conflict_key": f"sim_alt_{pid}_atd",
                    "pid": pid,
                    "player": full_nm,
                    "abbr": abbr,
                    "team": tm,
                    "pos": pos,
                    "market": "Anytime TD",
                    "stat_key": "anytime_td",
                    "alt_line": 1,
                    "true_sim_val": td_true,
                    "label": f"{abbr} Anytime TD",
                    "sim_hit_rate": round(hr, 4),
                    "fair_odds": f_odds,
                    "hits_arr": [1 if v >= 1 else 0 for v in s_vals],
                    "is_game": False,
                    "fit_score": td_fit,
                })

    # Game-level Winner / Alt Spread leg that strictly hit in the True Sim
    sp_options = (
        [6.5, 3.5, 0.0] if tier_name == "cons"
        else ([0.0, -2.5, 3.5] if tier_name == "mid" else [-2.5, -5.5, -6.5, 0.0])
    )
    best_sp = None
    for sp_v in sp_options:
        if (win_margin_true + sp_v) <= 0:
            continue  # Must strictly hit in True Sim
        sp_hits = [
            1 if ((home_scores[i] - away_scores[i] + sp_v) > 0 if win_ab == home else (away_scores[i] - home_scores[i] + sp_v) > 0) else 0
            for i in range(n_sims)
        ]
        hr = sum(sp_hits) / n_sims
        f_odds = _prob_to_american(hr)
        if f_odds >= _MIN_FAIR_LEG_ODDS and 0.25 <= hr <= 0.935:
            lbl = f"{win_ab} ML" if sp_v == 0.0 else f"{win_ab} {sp_v:+.1f} (Alt Spread)"
            cand_sp = {
                "id": f"sim_{tier_name}_sp_{win_ab}_{sp_v}",
                "conflict_key": "sim_alt_game_spread",
                "pid": f"GAME_SP_{win_ab}",
                "player": f"{win_ab} Side",
                "abbr": win_ab,
                "team": win_ab,
                "pos": "GAME",
                "market": "Moneyline" if sp_v == 0.0 else "Alt Spread",
                "stat_key": "spread",
                "alt_line": sp_v,
                "true_sim_val": int(win_margin_true),
                "label": lbl,
                "sim_hit_rate": round(hr, 4),
                "fair_odds": f_odds,
                "hits_arr": sp_hits,
                "is_game": True,
                "fit_score": abs(hr - target_hr),
            }
            if best_sp is None or cand_sp["fit_score"] < best_sp["fit_score"]:
                best_sp = cand_sp
    if best_sp:
        cands.append(best_sp)

    # Game-level Alt Total leg that strictly hit in the True Sim
    tot_mult = 0.78 if tier_name == "cons" else (0.88 if tier_name == "mid" else 0.96)
    alt_tot = max(27.5, round((true_tot * tot_mult) * 2.0) / 2.0)
    if alt_tot == int(alt_tot):
        alt_tot -= 0.5
    if true_tot > alt_tot:
        tot_hits = [1 if (away_scores[i] + home_scores[i]) > alt_tot else 0 for i in range(n_sims)]
        hr = sum(tot_hits) / n_sims
        f_odds = _prob_to_american(hr)
        if f_odds >= _MIN_FAIR_LEG_ODDS and 0.25 <= hr <= 0.935:
            cands.append({
                "id": f"sim_{tier_name}_tot_{alt_tot}",
                "conflict_key": "sim_alt_game_total",
                "pid": "GAME_TOT",
                "player": "Alt Game Total",
                "abbr": "TOTAL",
                "team": home,
                "pos": "GAME",
                "market": "Alt Total",
                "stat_key": "total",
                "alt_line": alt_tot,
                "true_sim_val": int(true_tot),
                "label": f"Over {alt_tot:.1f} Total Pts (Alt)",
                "sim_hit_rate": round(hr, 4),
                "fair_odds": f_odds,
                "hits_arr": tot_hits,
                "is_game": True,
                "fit_score": abs(hr - target_hr),
            })

    # Rank by best fit to the requested tier (with unique players prioritized for the first 6-8 legs)
    cands.sort(key=lambda x: (x["fit_score"], -x["sim_hit_rate"]))
    primary = []
    secondary = []
    seen_pids = set()
    for c in cands:
        if c["pid"] not in seen_pids:
            primary.append(c)
            seen_pids.add(c["pid"])
        else:
            secondary.append(c)
    ordered = (primary + secondary)[:16]

    # Compute exact correlated joint hit rates across all 1,000 sims for leg counts 1..len
    joint_by_n = {}
    running_mask = [1] * n_sims
    running_indep = 1.0
    for idx, leg in enumerate(ordered, start=1):
        h_arr = leg["hits_arr"]
        running_mask = [running_mask[j] & h_arr[j] for j in range(n_sims)]
        raw_joint = sum(running_mask) / max(1, n_sims)
        running_indep *= max(0.05, float(leg["sim_hit_rate"]))
        # Use exact empirical 1,000-sim joint rate when >= 0.5%, else smooth tail estimate
        joint_by_n[idx] = round(raw_joint if raw_joint >= 0.005 else max(0.001, running_indep * 1.15), 4)

    clean_pool = [{k: v for k, v in c.items() if k not in ("hits_arr", "fit_score")} for c in ordered]
    return clean_pool, joint_by_n


@st.cache_data(ttl=1800, max_entries=16, show_spinner=False)
def run_consensus_sim_suite(
    ctx_json: str,
    away_unit_json: str,
    home_unit_json: str,
    props_json: str,
    n_sims: int = 1000,
    base_seed: int = 2026,
) -> dict:
    ctx = json.loads(ctx_json)
    away_unit = json.loads(away_unit_json)
    home_unit = json.loads(home_unit_json)
    tracked_props = json.loads(props_json)

    away = ctx["away"]
    home = ctx["home"]
    v_spread = ctx["vegas_spread"]
    v_total = ctx["vegas_total"]

    roster_objs = {}
    for u in (away_unit, home_unit):
        for p in [u["qb"]] + u["rbs"] + u["recs"]:
            roster_objs[p["pid"]] = {**p, "team": u["team"]}

    a_qb_pid = away_unit["qb"]["pid"]
    h_qb_pid = home_unit["qb"]["pid"]
    a_rb_pid = away_unit["rbs"][0]["pid"]
    h_rb_pid = home_unit["rbs"][0]["pid"]
    a_wr_pid = away_unit["recs"][0]["pid"]
    h_wr_pid = home_unit["recs"][0]["pid"]

    sim_records = []
    away_scores = []
    home_scores = []
    away_wins = 0
    home_wins = 0
    home_covers = 0
    overs = 0
    prop_hits = [0] * len(tracked_props)
    prop_sums = [0.0] * len(tracked_props)

    dist_map: dict[tuple[str, str], list[float]] = {
        (pid, sk): []
        for pid in roster_objs
        for sk in ("pass_yds", "pass_tds", "rush_yds", "rec_yds", "recs", "anytime_td")
    }

    for i in range(n_sims):
        sd = base_seed + i * 31
        res = _simulate_single_game(ctx, away_unit, home_unit, seed=sd, record_plays=False)
        a_sc = res["away_score"]
        h_sc = res["home_score"]
        st_map = res["stats"]

        away_scores.append(a_sc)
        home_scores.append(h_sc)
        if a_sc > h_sc:
            away_wins += 1
        elif h_sc > a_sc:
            home_wins += 1
        if (h_sc - a_sc) > v_spread:
            home_covers += 1
        if (a_sc + h_sc) > v_total:
            overs += 1

        sim_records.append((
            sd, a_sc, h_sc,
            (st_map.get(a_qb_pid) or {}).get("pass_yds", 0),
            (st_map.get(h_qb_pid) or {}).get("pass_yds", 0),
            (st_map.get(a_rb_pid) or {}).get("rush_yds", 0),
            (st_map.get(h_rb_pid) or {}).get("rush_yds", 0),
            (st_map.get(a_rb_pid) or {}).get("recs", 0),
            (st_map.get(h_rb_pid) or {}).get("recs", 0),
            (st_map.get(a_wr_pid) or {}).get("rec_yds", 0),
            (st_map.get(h_wr_pid) or {}).get("rec_yds", 0),
        ))

        for pid in roster_objs:
            ps = st_map.get(pid) or {}
            dist_map[(pid, "pass_yds")].append(float(ps.get("pass_yds", 0)))
            dist_map[(pid, "pass_tds")].append(float(ps.get("pass_tds", 0)))
            dist_map[(pid, "rush_yds")].append(float(ps.get("rush_yds", 0)))
            dist_map[(pid, "rec_yds")].append(float(ps.get("rec_yds", 0)))
            dist_map[(pid, "recs")].append(float(ps.get("recs", 0)))
            dist_map[(pid, "anytime_td")].append(float(ps.get("rush_tds", 0) + ps.get("rec_tds", 0)))

        for idx, tp in enumerate(tracked_props):
            val = float((st_map.get(tp["pid"]) or {}).get(tp["stat_key"], 0.0))
            prop_sums[idx] += val
            if val > tp["line"]:
                prop_hits[idx] += 1

    # ---- SELECT THE ONE TRUE CONSENSUS SIM (INCLUDING REALISTIC RB RECEPTIONS) ----
    avg_a = float(np.mean(away_scores))
    avg_h = float(np.mean(home_scores))
    avg_margin = avg_h - avg_a
    avg_tot = avg_a + avg_h
    home_favored = (home_wins >= away_wins)

    avg_aqb = float(np.mean(dist_map[(a_qb_pid, "pass_yds")]))
    avg_hqb = float(np.mean(dist_map[(h_qb_pid, "pass_yds")]))
    avg_arb = float(np.mean(dist_map[(a_rb_pid, "rush_yds")]))
    avg_hrb = float(np.mean(dist_map[(h_rb_pid, "rush_yds")]))
    avg_arb_rec = float(np.mean(dist_map[(a_rb_pid, "recs")]))
    avg_hrb_rec = float(np.mean(dist_map[(h_rb_pid, "recs")]))
    avg_awr = float(np.mean(dist_map[(a_wr_pid, "rec_yds")]))
    avg_hwr = float(np.mean(dist_map[(h_wr_pid, "rec_yds")]))

    best_seed = sim_records[0][0]
    best_loss = 1e18
    for rec in sim_records:
        sd, a_sc, h_sc, aqb, hqb, arb, hrb, arb_r, hrb_r, awr, hwr = rec
        win_pen = 0.0
        if a_sc == h_sc:
            win_pen = 50.0
        elif home_favored and h_sc < a_sc:
            win_pen = 28.0
        elif (not home_favored) and a_sc < h_sc:
            win_pen = 28.0

        rb_outlier_pen = (12.0 if arb_r >= 9 else 0.0) + (12.0 if hrb_r >= 9 else 0.0)
        loss = (
            win_pen + rb_outlier_pen
            + ((a_sc - avg_a) / 4.0) ** 2
            + ((h_sc - avg_h) / 4.0) ** 2
            + (((h_sc - a_sc) - avg_margin) / 3.5) ** 2
            + (((a_sc + h_sc) - avg_tot) / 5.5) ** 2
            + 0.45 * ((aqb - avg_aqb) / 45.0) ** 2
            + 0.45 * ((hqb - avg_hqb) / 45.0) ** 2
            + 0.35 * ((arb - avg_arb) / 22.0) ** 2
            + 0.35 * ((hrb - avg_hrb) / 22.0) ** 2
            + 0.45 * ((arb_r - avg_arb_rec) / 1.8) ** 2
            + 0.45 * ((hrb_r - avg_hrb_rec) / 1.8) ** 2
            + 0.35 * ((awr - avg_awr) / 22.0) ** 2
            + 0.35 * ((hwr - avg_hwr) / 22.0) ** 2
        )
        if loss < best_loss:
            best_loss = loss
            best_seed = sd

    true_sim = _simulate_single_game(ctx, away_unit, home_unit, seed=best_seed, record_plays=True)
    true_stats = true_sim["stats"]

    def _team_leaders(tm_ab: str) -> dict:
        rows = [v for v in true_stats.values() if v["team"] == tm_ab]
        qb = max(rows, key=lambda r: (r["pass_yds"], r["att"]), default=None)
        rb = max(rows, key=lambda r: (r["rush_yds"], r["carries"]), default=None)
        wr = max(rows, key=lambda r: (r["rec_yds"], r["recs"]), default=None)
        return {
            "pass": f"{qb['abbr']}: {qb['comp']}/{qb['att']}, {qb['pass_yds']} yds, {qb['pass_tds']} TD" if qb else "—",
            "rush": f"{rb['abbr']}: {rb['carries']} car, {rb['rush_yds']} yds, {rb['rush_tds']} TD" if rb else "—",
            "rec":  f"{wr['abbr']}: {wr['recs']} rec, {wr['rec_yds']} yds, {wr['rec_tds']} TD" if wr else "—",
        }

    win_ab = home if true_sim["home_score"] >= true_sim["away_score"] else away
    win_players = [v for v in true_stats.values() if v["team"] == win_ab]
    mvp_p = max(
        win_players,
        key=lambda r: r["pass_yds"] * 0.04 + r["pass_tds"] * 4.5 + (r["rush_yds"] + r["rec_yds"]) * 0.1 + (r["rush_tds"] + r["rec_tds"]) * 6.0 - r["ints"] * 2.5,
        default=None,
    )
    if mvp_p:
        if mvp_p["pos"] == "QB":
            mvp_line = f"{mvp_p['abbr']} ({win_ab}) • {mvp_p['pass_yds']} Pass Yds, {mvp_p['pass_tds']} TD"
        else:
            tot_y = mvp_p["rush_yds"] + mvp_p["rec_yds"]
            tot_t = mvp_p["rush_tds"] + mvp_p["rec_tds"]
            mvp_line = f"{mvp_p['abbr']} ({win_ab}) • {tot_y} Total Yds, {tot_t} TD"
    else:
        mvp_line = f"{win_ab} Offense"

    final_summary = {
        "winner": win_ab,
        "away_q": true_sim["q_scores"][away][:5 if true_sim["has_ot"] else 4],
        "home_q": true_sim["q_scores"][home][:5 if true_sim["has_ot"] else 4],
        "has_ot": true_sim["has_ot"],
        "away_leaders": _team_leaders(away),
        "home_leaders": _team_leaders(home),
        "mvp": mvp_line,
    }

    # ---- BUILD 3-STYLE SIM PARLAY STUDIO (ALL STRICTLY HIT IN TRUE SIM, >= -1500 FAIR ODDS) ----
    cons_pool, cons_joint = _build_tier_parlay_pool(
        "cons", target_hr=0.74, min_hr=0.60, max_hr=0.935,
        roster_objs=roster_objs, true_stats=true_stats, dist_map=dist_map,
        away_scores=away_scores, home_scores=home_scores, true_sim=true_sim, ctx=ctx, n_sims=n_sims,
    )
    mid_pool, mid_joint = _build_tier_parlay_pool(
        "mid", target_hr=0.58, min_hr=0.44, max_hr=0.76,
        roster_objs=roster_objs, true_stats=true_stats, dist_map=dist_map,
        away_scores=away_scores, home_scores=home_scores, true_sim=true_sim, ctx=ctx, n_sims=n_sims,
    )
    juiced_pool, juiced_joint = _build_tier_parlay_pool(
        "juiced", target_hr=0.42, min_hr=0.22, max_hr=0.60,
        roster_objs=roster_objs, true_stats=true_stats, dist_map=dist_map,
        away_scores=away_scores, home_scores=home_scores, true_sim=true_sim, ctx=ctx, n_sims=n_sims,
    )

    prop_summary = []
    for idx, tp in enumerate(tracked_props):
        hit_pct = 100.0 * prop_hits[idx] / max(1, n_sims)
        sim_avg = prop_sums[idx] / max(1, n_sims)
        prop_summary.append({
            **tp,
            "sim_avg": round(sim_avg, 1),
            "over_pct": round(hit_pct, 1),
            "under_pct": round(100.0 - hit_pct, 1),
        })
    prop_summary.sort(key=lambda x: abs(x["over_pct"] - 50.0), reverse=True)

    return {
        "n_sims": n_sims,
        "away_win_pct": round(100.0 * away_wins / max(1, n_sims), 1),
        "home_win_pct": round(100.0 * home_wins / max(1, n_sims), 1),
        "avg_away": round(avg_a, 1),
        "avg_home": round(avg_h, 1),
        "home_cover_pct": round(100.0 * home_covers / max(1, n_sims), 1),
        "over_pct": round(100.0 * overs / max(1, n_sims), 1),
        "true_sim": true_sim,
        "final_summary": final_summary,
        "prop_summary": prop_summary,
        "sim_parlays": {
            "conservative": {"pool": cons_pool, "joint": cons_joint},
            "middle":       {"pool": mid_pool,  "joint": mid_joint},
            "juiced":       {"pool": juiced_pool, "joint": juiced_joint},
        },
    }


# ==============================================================================
# 5. ROTOBOT-STYLE LARGE DIGITAL FIELD (FIXED CONTAINER-ONLY PBP AUTO-SCROLL)
# ==============================================================================
_SIM_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  body { background: #0B1220; color: #F8FAFC; overflow-x: hidden; padding: 2px 2px 10px 2px; }

  .sim-shell {
    background: linear-gradient(180deg, #0F172A 0%, #0B1220 100%);
    border: 1px solid #1E293B;
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 12px 32px rgba(0,0,0,0.5);
  }

  .scorebug {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 8px;
    padding: 12px 14px 8px 14px;
    background: linear-gradient(135deg, #111827 0%, #0F172A 100%);
    border-bottom: 1px solid #1E293B;
  }
  .tm-side { display: flex; align-items: center; gap: 10px; }
  .tm-side.home { justify-content: flex-end; text-align: right; }
  .tm-logo { width: 40px; height: 40px; object-fit: contain; filter: drop-shadow(0 2px 6px rgba(0,0,0,0.65)); }
  .tm-abbr { font-size: 1.05rem; font-weight: 900; letter-spacing: 0.03em; display: flex; align-items: center; gap: 5px; }
  .tm-side.home .tm-abbr { justify-content: flex-end; }
  .tm-name { font-size: 0.75rem; color: #94A3B8; font-weight: 600; }
  .tm-score { font-size: 1.95rem; font-weight: 900; font-variant-numeric: tabular-nums; line-height: 1; padding: 0 4px; }
  .poss-dot { width: 9px; height: 9px; border-radius: 50%; background: #FACC15; box-shadow: 0 0 8px #FACC15; display: none; }
  .poss-dot.active { display: inline-block; }

  .bug-center { text-align: center; min-width: 122px; }
  .bug-clock {
    display: inline-block;
    background: #1E293B;
    border: 1px solid #334155;
    border-radius: 999px;
    padding: 4px 12px;
    font-size: 0.80rem;
    font-weight: 900;
    color: #38BDF8;
    font-variant-numeric: tabular-nums;
  }
  .bug-down { font-size: 0.78rem; color: #E2E8F0; font-weight: 800; margin-top: 4px; }
  .bug-wx { font-size: 0.70rem; color: #94A3B8; margin-top: 2px; }

  .wp-wrap { padding: 6px 14px 8px 14px; background: #0D1526; border-bottom: 1px solid #1E293B; }
  .wp-labels { display: flex; justify-content: space-between; font-size: 0.74rem; font-weight: 800; color: #CBD5E1; margin-bottom: 4px; }
  .wp-track { height: 8px; border-radius: 999px; overflow: hidden; display: flex; background: #1E293B; }
  .wp-away, .wp-home { height: 100%; transition: width 0.35s ease; }

  .field-wrap { position: relative; width: 100%; background: #061810; padding: 6px 6px; }
  canvas#fieldCanvas {
    display: block;
    width: 100%;
    aspect-ratio: 960 / 540;
    border-radius: 10px;
    background: #0B3B24;
    border: 1px solid #1F4E37;
  }

  .play-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 14px;
    background: #111C2F;
    border-top: 1px solid #1E293B;
    border-bottom: 1px solid #1E293B;
    min-height: 54px;
  }
  .play-desc { font-size: 0.88rem; font-weight: 700; color: #F8FAFC; line-height: 1.38; }
  .play-pill {
    flex-shrink: 0;
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 0.74rem;
    font-weight: 900;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    background: rgba(56,189,248,0.16);
    color: #38BDF8;
    border: 1px solid rgba(56,189,248,0.35);
  }
  .play-pill.td { background: rgba(0,230,118,0.20); color: #00E676; border-color: rgba(0,230,118,0.5); }
  .play-pill.to { background: rgba(248,113,113,0.20); color: #F87171; border-color: rgba(248,113,113,0.5); }
  .play-pill.fg { background: rgba(250,204,21,0.18); color: #FACC15; border-color: rgba(250,204,21,0.5); }

  .controls { padding: 10px 14px 12px 14px; background: #0D1526; border-bottom: 1px solid #1E293B; }
  .scrub-wrap { position: relative; padding: 6px 0 10px 0; }
  .scrub-markers { position: relative; height: 9px; margin-bottom: 2px; }
  .mk-dot {
    position: absolute;
    top: 1px;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    transform: translateX(-50%);
    pointer-events: none;
  }
  input[type="range"]#scrubber {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 8px;
    border-radius: 999px;
    background: #1E293B;
    outline: none;
    cursor: pointer;
  }
  input[type="range"]#scrubber::-webkit-slider-thumb {
    -webkit-appearance: none;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: #00E676;
    border: 2px solid #0B1220;
    box-shadow: 0 0 10px rgba(0,230,118,0.75);
    cursor: grab;
  }
  .ctrl-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; margin-top: 6px; }
  .btn-grp { display: flex; align-items: center; gap: 6px; }
  .cbtn {
    background: #1E293B;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 7px 12px;
    font-size: 0.80rem;
    font-weight: 800;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .cbtn:hover { background: #334155; }
  .cbtn.primary { background: #00E676; color: #052E16; border-color: #00E676; }
  .cbtn.active { background: #38BDF8; color: #082F49; border-color: #38BDF8; }
  .play-counter { font-size: 0.76rem; color: #94A3B8; font-weight: 700; font-variant-numeric: tabular-nums; }

  .sub-tabs { display: flex; border-bottom: 1px solid #1E293B; background: #0F172A; }
  .stab {
    flex: 1;
    padding: 10px;
    text-align: center;
    font-size: 0.83rem;
    font-weight: 800;
    color: #94A3B8;
    cursor: pointer;
    border-bottom: 2px solid transparent;
  }
  .stab.active { color: #00E676; border-bottom-color: #00E676; background: rgba(0,230,118,0.06); }

  .panel { position: relative; display: none; max-height: 290px; overflow-y: auto; padding: 8px 10px; background: #0B1220; overscroll-behavior: contain; }
  .panel.active { display: block; }

  .pbp-item {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 7px 8px;
    border-radius: 8px;
    border-bottom: 1px solid rgba(30,41,59,0.6);
    cursor: pointer;
    font-size: 0.81rem;
  }
  .pbp-item:hover { background: rgba(56,189,248,0.08); }
  .pbp-item.curr { background: rgba(0,230,118,0.13); border: 1px solid rgba(0,230,118,0.4); }
  .pbp-time { flex-shrink: 0; width: 64px; font-size: 0.73rem; font-weight: 800; color: #38BDF8; font-variant-numeric: tabular-nums; }
  .pbp-txt { color: #E2E8F0; line-height: 1.35; flex: 1; }
  .pbp-sc { flex-shrink: 0; font-size: 0.73rem; font-weight: 800; color: #94A3B8; font-variant-numeric: tabular-nums; }

  .box-grid { display: grid; grid-template-columns: 1fr; gap: 10px; }
  @media (min-width: 660px) { .box-grid { grid-template-columns: 1fr 1fr; } }
  .box-card { background: #0F172A; border: 1px solid #1E293B; border-radius: 10px; padding: 9px 11px; }
  .box-hdr { font-size: 0.84rem; font-weight: 900; margin-bottom: 6px; display: flex; justify-content: space-between; }
  .box-sec { font-size: 0.70rem; font-weight: 800; color: #94A3B8; text-transform: uppercase; margin: 6px 0 3px 0; }
  table.btbl { width: 100%; border-collapse: collapse; font-size: 0.76rem; }
  table.btbl th { text-align: right; color: #64748B; font-weight: 700; padding: 2px 4px; border-bottom: 1px solid #1E293B; }
  table.btbl th:first-child, table.btbl td:first-child { text-align: left; }
  table.btbl td { text-align: right; padding: 3px 4px; color: #E2E8F0; font-variant-numeric: tabular-nums; }
</style>
</head>
<body>
<div class="sim-shell">
  <div class="scorebug">
    <div class="tm-side away">
      <img id="awayLogo" class="tm-logo" src="" alt="" />
      <div>
        <div class="tm-abbr"><span id="awayAbbr">AWY</span><span id="awayPoss" class="poss-dot"></span></div>
        <div id="awayName" class="tm-name">Away</div>
      </div>
      <div id="awayScore" class="tm-score">0</div>
    </div>
    <div class="bug-center">
      <div id="bugClock" class="bug-clock">PREGAME</div>
      <div id="bugDown" class="bug-down">COIN TOSS</div>
      <div id="bugWx" class="bug-wx">True Consensus Sim</div>
    </div>
    <div class="tm-side home">
      <div id="homeScore" class="tm-score">0</div>
      <div>
        <div class="tm-abbr"><span id="homePoss" class="poss-dot"></span><span id="homeAbbr">HOM</span></div>
        <div id="homeName" class="tm-name">Home</div>
      </div>
      <img id="homeLogo" class="tm-logo" src="" alt="" />
    </div>
  </div>

  <div class="wp-wrap">
    <div class="wp-labels">
      <span id="wpAwayTxt">AWY 50%</span>
      <span style="color:#64748B; font-weight:700;">LIVE WIN PROBABILITY</span>
      <span id="wpHomeTxt">HOM 50%</span>
    </div>
    <div class="wp-track">
      <div id="wpAwayBar" class="wp-away" style="width:50%;"></div>
      <div id="wpHomeBar" class="wp-home" style="width:50%;"></div>
    </div>
  </div>

  <div class="field-wrap">
    <canvas id="fieldCanvas"></canvas>
  </div>

  <div class="play-banner">
    <div id="playDesc" class="play-desc">Coin toss underway — drag the timeline anytime to jump to any play or Final Box Score.</div>
    <div id="playPill" class="play-pill">COIN TOSS</div>
  </div>

  <div class="controls">
    <div class="scrub-wrap">
      <div id="scrubMarkers" class="scrub-markers"></div>
      <input type="range" id="scrubber" min="0" max="1" value="0" step="1" />
    </div>
    <div class="ctrl-row">
      <div class="btn-grp">
        <button class="cbtn" id="btnPrev" title="Previous Play">⏮</button>
        <button class="cbtn primary" id="btnPlay">⏸ Pause</button>
        <button class="cbtn" id="btnNext" title="Next Play">⏭</button>
        <button class="cbtn" id="btnEnd" title="Final Box Score">🏆 Final Box</button>
      </div>
      <div class="btn-grp">
        <button class="cbtn active" data-spd="1">1x</button>
        <button class="cbtn" data-spd="2">2x</button>
        <button class="cbtn" data-spd="4">4x</button>
      </div>
      <div id="playCounter" class="play-counter">Play 1 / 1</div>
    </div>
  </div>

  <div class="sub-tabs">
    <div class="stab active" data-tab="pbp">📋 Live Play-by-Play</div>
    <div class="stab" data-tab="box">📊 Live Box Score</div>
  </div>
  <div id="panel-pbp" class="panel active"></div>
  <div id="panel-box" class="panel"></div>
</div>

<script>
const SIM = __SIM_DATA__;
const PLAYS = SIM.plays || [];
const AWAY = SIM.away;
const HOME = SIM.home;
const FSUM = SIM.final_summary || {};

const canvas = document.getElementById("fieldCanvas");
const ctx = canvas.getContext("2d");
const scrubber = document.getElementById("scrubber");
const btnPlay = document.getElementById("btnPlay");
const btnPrev = document.getElementById("btnPrev");
const btnNext = document.getElementById("btnNext");
const btnEnd = document.getElementById("btnEnd");
const pbpPanel = document.getElementById("panel-pbp");
const boxPanel = document.getElementById("panel-box");

function drawRoundRect(x, y, w, h, r) {
  const rad = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.arcTo(x + w, y, x + w, y + h, rad);
  ctx.arcTo(x + w, y + h, x, y + h, rad);
  ctx.arcTo(x, y + h, x, y, rad);
  ctx.arcTo(x, y, x + w, y, rad);
  ctx.closePath();
}

document.getElementById("awayLogo").src = AWAY.logo;
document.getElementById("homeLogo").src = HOME.logo;
document.getElementById("awayAbbr").textContent = AWAY.abbr;
document.getElementById("homeAbbr").textContent = HOME.abbr;
document.getElementById("awayName").textContent = AWAY.name;
document.getElementById("homeName").textContent = HOME.name;
document.getElementById("wpAwayBar").style.background = AWAY.color1;
document.getElementById("wpHomeBar").style.background = HOME.color1;
document.getElementById("bugWx").textContent = SIM.sim_label + " • " + SIM.wx_label;

const awayImg = new Image(); awayImg.crossOrigin = "anonymous"; awayImg.src = AWAY.logo;
const homeImg = new Image(); homeImg.crossOrigin = "anonymous"; homeImg.src = HOME.logo;

scrubber.max = Math.max(0, PLAYS.length - 1);
const mkHost = document.getElementById("scrubMarkers");
PLAYS.forEach((pl, idx) => {
  if (pl.td || pl.to || pl.type === "fg_good" || pl.type === "coin_toss" || pl.type === "final_box") {
    const dot = document.createElement("div");
    dot.className = "mk-dot";
    dot.style.left = (PLAYS.length > 1 ? (idx / (PLAYS.length - 1)) * 100 : 0) + "%";
    dot.style.background = pl.td ? "#00E676" : (pl.to ? "#F87171" : (pl.type === "coin_toss" || pl.type === "final_box" ? "#38BDF8" : "#FACC15"));
    mkHost.appendChild(dot);
  }
});

const pbpNodes = [];
PLAYS.forEach((pl, idx) => {
  const row = document.createElement("div");
  row.className = "pbp-item";
  const qStr = pl.type === "coin_toss" ? "TOSS" : (pl.type === "final_box" ? "FINAL" : (pl.qtr <= 4 ? ("Q" + pl.qtr) : "OT"));
  row.innerHTML = `<div class="pbp-time">${qStr} ${pl.type === "coin_toss" || pl.type === "final_box" ? "" : pl.clock}</div><div class="pbp-txt">${pl.desc}</div><div class="pbp-sc">${AWAY.abbr} ${pl.away_sc}-${pl.home_sc} ${HOME.abbr}</div>`;
  row.onclick = () => { jumpToPlay(idx, false); };
  pbpPanel.appendChild(row);
  pbpNodes.push(row);
});

document.querySelectorAll(".stab").forEach(tab => {
  tab.onclick = () => {
    document.querySelectorAll(".stab").forEach(t => t.classList.remove("active"));
    document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
    tab.classList.add("active");
    document.getElementById("panel-" + tab.dataset.tab).classList.add("active");
  };
});

const wxParts = Array.from({length: 60}, () => ({
  x: Math.random() * 960, y: Math.random() * 540,
  spd: 2.5 + Math.random() * 4.5, sz: 1.8 + Math.random() * 2.5
}));

let curIdx = 0;
let playT = 0.0;
let isPlaying = true;
let speedMult = 1;
let lastTs = performance.now();

const W = 960, H = 540;
const PAD_X = 16, PAD_Y = 16;
const FW = W - PAD_X * 2;
const FH = H - PAD_Y * 2;
function ydToX(absYd) { return PAD_X + ((absYd + 10) / 120) * FW; }
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function lerp(a, b, t) { return a + (b - a) * t; }
function easeOut(t) { return 1 - Math.pow(1 - clamp(t, 0, 1), 3); }

function resizeCanvas() {
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.max(320, Math.round(rect.width * dpr));
  canvas.height = Math.max(180, Math.round(rect.height * dpr));
}
window.addEventListener("resize", resizeCanvas);
resizeCanvas();

function ordDown(d) { return d === 1 ? "1ST" : d === 2 ? "2ND" : d === 3 ? "3RD" : "4TH"; }

function updateBoxScore(pl) {
  const box = pl.box || {};
  const meta = SIM.player_meta || {};
  const buildTeamCard = (tmObj) => {
    const ab = tmObj.abbr;
    const rows = Object.keys(box).filter(pid => meta[pid] && meta[pid].team === ab).map(pid => ({
      ...meta[pid], st: box[pid]
    }));
    const passers = rows.filter(r => r.st[1] > 0 || r.pos === "QB").sort((a,b) => b.st[2] - a.st[2]).slice(0, 2);
    const rushers = rows.filter(r => r.st[5] > 0 || r.pos === "RB").sort((a,b) => b.st[6] - a.st[6]).slice(0, 3);
    const receivers = rows.filter(r => r.st[8] > 0 || r.pos === "WR" || r.pos === "TE").sort((a,b) => b.st[9] - a.st[9]).slice(0, 5);

    let h = `<div class="box-card"><div class="box-hdr" style="color:${tmObj.color2 || '#F8FAFC'};"><span>${tmObj.abbr} ${tmObj.name}</span><span>${ab === AWAY.abbr ? pl.away_sc : pl.home_sc} PTS</span></div>`;
    h += `<div class="box-sec">Passing</div><table class="btbl"><tr><th>Player</th><th>C/A</th><th>YDS</th><th>TD</th><th>INT</th></tr>`;
    passers.forEach(r => { h += `<tr><td>${r.abbr}</td><td>${r.st[0]}/${r.st[1]}</td><td>${r.st[2]}</td><td>${r.st[3]}</td><td>${r.st[4]}</td></tr>`; });
    h += `</table><div class="box-sec">Rushing</div><table class="btbl"><tr><th>Player</th><th>CAR</th><th>YDS</th><th>TD</th></tr>`;
    rushers.forEach(r => { h += `<tr><td>${r.abbr}</td><td>${r.st[5]}</td><td>${r.st[6]}</td><td>${r.st[7]}</td></tr>`; });
    h += `</table><div class="box-sec">Receiving</div><table class="btbl"><tr><th>Player</th><th>REC</th><th>YDS</th><th>TD</th></tr>`;
    receivers.forEach(r => { h += `<tr><td>${r.abbr}</td><td>${r.st[8]}</td><td>${r.st[9]}</td><td>${r.st[10]}</td></tr>`; });
    h += `</table></div>`;
    return h;
  };
  boxPanel.innerHTML = `<div class="box-grid">${buildTeamCard(AWAY)}${buildTeamCard(HOME)}</div>`;
}

function syncUI(idx) {
  if (!PLAYS.length) return;
  const pl = PLAYS[idx];
  document.getElementById("awayScore").textContent = pl.away_sc;
  document.getElementById("homeScore").textContent = pl.home_sc;

  if (pl.type === "coin_toss") {
    document.getElementById("bugClock").textContent = "PREGAME";
    document.getElementById("bugDown").textContent = "🪙 COIN TOSS";
  } else if (pl.type === "final_box") {
    document.getElementById("bugClock").textContent = "FINAL";
    document.getElementById("bugDown").textContent = "🏆 BOX SCORE";
  } else {
    const qStr = pl.qtr <= 4 ? ("Q" + pl.qtr) : "OT";
    document.getElementById("bugClock").textContent = `${qStr} • ${pl.clock}`;
    document.getElementById("bugDown").textContent = pl.type === "kickoff"
      ? "KICKOFF"
      : `${ordDown(pl.down)} & ${pl.togo} • ${pl.spot}`;
  }

  document.getElementById("awayPoss").classList.toggle("active", pl.type !== "coin_toss" && pl.type !== "final_box" && pl.poss === AWAY.abbr);
  document.getElementById("homePoss").classList.toggle("active", pl.type !== "coin_toss" && pl.type !== "final_box" && pl.poss === HOME.abbr);

  const hWp = clamp(pl.home_wp, 0, 100);
  const aWp = (100 - hWp).toFixed(1);
  document.getElementById("wpAwayTxt").textContent = `${AWAY.abbr} ${aWp}%`;
  document.getElementById("wpHomeTxt").textContent = `${HOME.abbr} ${hWp.toFixed(1)}%`;
  document.getElementById("wpAwayBar").style.width = `${aWp}%`;
  document.getElementById("wpHomeBar").style.width = `${hWp}%`;

  document.getElementById("playDesc").textContent = pl.desc;
  const pill = document.getElementById("playPill");
  pill.textContent = pl.result;
  pill.className = "play-pill" + (pl.td || pl.type === "final_box" ? " td" : (pl.to || pl.type === "sack" ? " to" : (pl.type === "fg_good" || pl.type === "coin_toss" ? " fg" : "")));

  scrubber.value = idx;
  document.getElementById("playCounter").textContent = `Play ${idx + 1} / ${PLAYS.length}`;

  pbpNodes.forEach((n, i) => n.classList.toggle("curr", i === idx));

  // Scroll ONLY inside the #panel-pbp feed box (NEVER scroll the outer webpage!)
  if (pbpNodes[idx] && pbpPanel.classList.contains("active")) {
    const el = pbpNodes[idx];
    const targetTop = el.offsetTop - (pbpPanel.clientHeight / 2) + (el.offsetHeight / 2);
    pbpPanel.scrollTo({ top: Math.max(0, targetTop), behavior: "smooth" });
  }
  updateBoxScore(pl);
}

function jumpToPlay(idx, keepPlaying = false) {
  curIdx = clamp(idx, 0, Math.max(0, PLAYS.length - 1));
  playT = 0.0;
  isPlaying = keepPlaying;
  btnPlay.textContent = isPlaying ? "⏸ Pause" : "▶ Play";
  syncUI(curIdx);
}

scrubber.addEventListener("input", () => jumpToPlay(parseInt(scrubber.value, 10), false));
btnPlay.onclick = () => {
  if (curIdx >= PLAYS.length - 1 && playT >= 0.99) { curIdx = 0; playT = 0; }
  isPlaying = !isPlaying;
  btnPlay.textContent = isPlaying ? "⏸ Pause" : "▶ Play";
};
btnPrev.onclick = () => jumpToPlay(curIdx - 1, false);
btnNext.onclick = () => jumpToPlay(curIdx + 1, false);
btnEnd.onclick = () => {
  curIdx = Math.max(0, PLAYS.length - 1);
  playT = 0.0;
  isPlaying = false;
  btnPlay.textContent = "↺ Replay";
  syncUI(curIdx);
};

document.querySelectorAll("[data-spd]").forEach(b => {
  b.onclick = () => {
    speedMult = parseFloat(b.dataset.spd);
    document.querySelectorAll("[data-spd]").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
  };
});

function drawField(pl, t) {
  for (let y = 0; y < 100; y += 5) {
    const x1 = ydToX(y), x2 = ydToX(y + 5);
    ctx.fillStyle = (y / 5) % 2 === 0 ? "#0E4D2D" : "#0B4025";
    ctx.fillRect(x1, PAD_Y, x2 - x1, FH);
  }

  const ezW = ydToX(0) - ydToX(-10);
  ctx.fillStyle = AWAY.color1;
  ctx.globalAlpha = (pl && pl.td && pl.poss === HOME.abbr) ? (0.75 + 0.25 * Math.sin(t * 25)) : 0.88;
  ctx.fillRect(ydToX(-10), PAD_Y, ezW, FH);

  ctx.fillStyle = HOME.color1;
  ctx.globalAlpha = (pl && pl.td && pl.poss === AWAY.abbr) ? (0.75 + 0.25 * Math.sin(t * 25)) : 0.88;
  ctx.fillRect(ydToX(100), PAD_Y, ezW, FH);
  ctx.globalAlpha = 1;

  if (awayImg.complete && awayImg.naturalWidth) {
    ctx.save(); ctx.globalAlpha = 0.30;
    ctx.drawImage(awayImg, ydToX(-10) + ezW/2 - 32, PAD_Y + FH/2 - 32, 64, 64);
    ctx.restore();
  }
  if (homeImg.complete && homeImg.naturalWidth) {
    ctx.save(); ctx.globalAlpha = 0.30;
    ctx.drawImage(homeImg, ydToX(100) + ezW/2 - 32, PAD_Y + FH/2 - 32, 64, 64);
    ctx.restore();
  }

  ctx.save();
  ctx.fillStyle = "rgba(255,255,255,0.88)";
  ctx.font = "900 22px sans-serif";
  ctx.textAlign = "center";
  ctx.translate(ydToX(-5), PAD_Y + FH / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText(AWAY.name.toUpperCase(), 0, 8);
  ctx.restore();

  ctx.save();
  ctx.fillStyle = "rgba(255,255,255,0.88)";
  ctx.font = "900 22px sans-serif";
  ctx.textAlign = "center";
  ctx.translate(ydToX(105), PAD_Y + FH / 2);
  ctx.rotate(Math.PI / 2);
  ctx.fillText(HOME.name.toUpperCase(), 0, 8);
  ctx.restore();

  ctx.strokeStyle = "rgba(255,255,255,0.72)";
  ctx.lineWidth = 2.4;
  ctx.strokeRect(ydToX(-10), PAD_Y, ydToX(110) - ydToX(-10), FH);

  for (let y = 0; y <= 100; y += 5) {
    const x = ydToX(y);
    ctx.strokeStyle = (y === 0 || y === 100) ? "#FFFFFF" : "rgba(255,255,255,0.30)";
    ctx.lineWidth = (y === 0 || y === 100 || y === 50) ? 2.6 : 1.1;
    ctx.beginPath(); ctx.moveTo(x, PAD_Y); ctx.lineTo(x, PAD_Y + FH); ctx.stroke();

    if (y > 0 && y < 100 && y % 10 === 0) {
      const disp = y <= 50 ? y : 100 - y;
      ctx.fillStyle = "rgba(255,255,255,0.40)";
      ctx.font = "900 21px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(String(disp), x, PAD_Y + 42);
      ctx.fillText(String(disp), x, PAD_Y + FH - 22);
    }
  }

  ctx.strokeStyle = "rgba(255,255,255,0.25)";
  ctx.lineWidth = 1.2;
  for (let y = 1; y < 100; y++) {
    const x = ydToX(y);
    ctx.beginPath();
    ctx.moveTo(x, PAD_Y + FH * 0.36); ctx.lineTo(x, PAD_Y + FH * 0.36 + 7);
    ctx.moveTo(x, PAD_Y + FH * 0.64 - 7); ctx.lineTo(x, PAD_Y + FH * 0.64);
    ctx.stroke();
  }

  ctx.save();
  ctx.beginPath();
  ctx.arc(ydToX(50), PAD_Y + FH / 2, 36, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(15,23,42,0.58)";
  ctx.fill();
  ctx.strokeStyle = "rgba(0,230,118,0.55)";
  ctx.lineWidth = 2.4;
  ctx.stroke();
  ctx.fillStyle = "rgba(255,255,255,0.80)";
  ctx.font = "900 12px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText("COLTEN", ydToX(50), PAD_Y + FH / 2 - 2);
  ctx.fillStyle = "#00E676";
  ctx.fillText("SIM", ydToX(50), PAD_Y + FH / 2 + 14);
  ctx.restore();

  ctx.strokeStyle = "#FACC15";
  ctx.lineWidth = 3.5;
  [ydToX(-10) + 4, ydToX(110) - 4].forEach(gx => {
    ctx.beginPath();
    ctx.moveTo(gx, PAD_Y + FH/2 - 28);
    ctx.lineTo(gx, PAD_Y + FH/2 + 28);
    ctx.stroke();
  });
}

function drawPlayerDot(x, y, fill, stroke, label = "", highlight = false, radius = 10.5) {
  if (highlight) {
    ctx.save();
    ctx.beginPath();
    ctx.arc(x, y, radius + 6, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(250,204,21,0.92)";
    ctx.lineWidth = 2.8;
    ctx.stroke();
    ctx.restore();
  }
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 2.4;
  ctx.stroke();

  if (label) {
    ctx.font = "900 13.5px sans-serif";
    const tw = ctx.measureText(label).width;
    const lx = clamp(x, PAD_X + tw/2 + 12, W - PAD_X - tw/2 - 12);
    const by = Math.max(PAD_Y + 6, y - radius - 26);
    ctx.fillStyle = "rgba(10,16,30,0.92)";
    drawRoundRect(lx - tw/2 - 7, by, tw + 14, 20, 6);
    ctx.fill();
    ctx.strokeStyle = highlight ? "#FACC15" : "rgba(148,163,184,0.55)";
    ctx.lineWidth = 1.4;
    ctx.stroke();
    ctx.fillStyle = "#FFFFFF";
    ctx.textAlign = "center";
    ctx.fillText(label, lx, by + 14.5);
  }
}

function drawFootball(x, y, lift = 0, angle = 0) {
  if (lift > 1) {
    ctx.save();
    ctx.fillStyle = "rgba(0,0,0,0.38)";
    ctx.beginPath();
    ctx.ellipse(x, y + 8, 9, 4.5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }
  const sc = 1 + lift * 0.014;
  ctx.save();
  ctx.translate(x, y - lift);
  ctx.rotate(angle);
  ctx.scale(sc, sc);
  ctx.fillStyle = "#A04C1C";
  ctx.strokeStyle = "#FDE68A";
  ctx.lineWidth = 1.6;
  ctx.beginPath();
  ctx.ellipse(0, 0, 10.5, 6.2, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  ctx.strokeStyle = "#FFFFFF";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(-4, 0); ctx.lineTo(4, 0);
  ctx.moveTo(-2, -2.4); ctx.lineTo(-2, 2.4);
  ctx.moveTo(2, -2.4); ctx.lineTo(2, 2.4);
  ctx.stroke();
  ctx.restore();
}

function drawCallout(x, y, text, bg = "#00E676", fg = "#052E16") {
  ctx.save();
  ctx.font = "900 16px sans-serif";
  const tw = ctx.measureText(text).width;
  const cx = clamp(x, PAD_X + tw/2 + 24, W - PAD_X - tw/2 - 24);
  const cy = clamp(y, PAD_Y + 42, H - PAD_Y - 28);
  ctx.fillStyle = bg;
  drawRoundRect(cx - tw/2 - 14, cy - 16, tw + 28, 30, 999);
  ctx.fill();
  ctx.fillStyle = fg;
  ctx.textAlign = "center";
  ctx.fillText(text, cx, cy + 5);
  ctx.restore();
}

function drawWeather() {
  if (SIM.wx_type === "clear") return;
  ctx.save();
  wxParts.forEach(p => {
    if (SIM.wx_type === "rain") {
      p.x += 2.4; p.y += p.spd * 2.2;
      if (p.y > H) { p.y = 0; p.x = Math.random() * W; }
      if (p.x > W) p.x = 0;
      ctx.strokeStyle = "rgba(125,211,252,0.45)";
      ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + 6, p.y + 13); ctx.stroke();
    } else if (SIM.wx_type === "snow") {
      p.x += Math.sin(p.y * 0.03) * 1.0 + 0.6; p.y += p.spd * 0.6;
      if (p.y > H) { p.y = 0; p.x = Math.random() * W; }
      ctx.fillStyle = "rgba(255,255,255,0.72)";
      ctx.beginPath(); ctx.arc(p.x, p.y, p.sz, 0, Math.PI * 2); ctx.fill();
    } else if (SIM.wx_type === "wind") {
      p.x += p.spd * 2.2;
      if (p.x > W) { p.x = 0; p.y = Math.random() * H; }
      ctx.strokeStyle = "rgba(203,213,225,0.20)";
      ctx.lineWidth = 1.4;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + 32, p.y); ctx.stroke();
    }
  });
  ctx.restore();
}

function drawCoinToss(pl, t) {
  drawField(pl, t);
  const cx = W / 2, cy = H / 2;
  drawPlayerDot(cx - 120, cy + 25, AWAY.color1, "#FFF", AWAY.abbr + " CAP", pl.toss_winner === AWAY.abbr && t > 0.65, 13);
  drawPlayerDot(cx + 120, cy + 25, HOME.color1, "#FFF", HOME.abbr + " CAP", pl.toss_winner === HOME.abbr && t > 0.65, 13);

  ctx.save();
  ctx.fillStyle = "rgba(10,16,30,0.82)";
  drawRoundRect(cx - 250, 48, 500, 128, 16);
  ctx.fill();
  ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 2.2; ctx.stroke();

  ctx.fillStyle = "#FACC15"; ctx.font = "900 14px sans-serif"; ctx.textAlign = "center";
  ctx.fillText("OFFICIAL PRE-GAME COIN TOSS • 1,000-SIM CONSENSUS", cx, 78);

  if (t < 0.62) {
    ctx.fillStyle = "#F8FAFC"; ctx.font = "900 24px sans-serif";
    ctx.fillText(`${AWAY.name.toUpperCase()}  vs  ${HOME.name.toUpperCase()}`, cx, 114);
    ctx.fillStyle = "#94A3B8"; ctx.font = "700 14px sans-serif";
    ctx.fillText("Coin is in the air...", cx, 146);
  } else {
    ctx.fillStyle = "#00E676"; ctx.font = "900 24px sans-serif";
    ctx.fillText(`${pl.coin_face || "HEADS"}!  ${pl.toss_winner} WINS THE TOSS`, cx, 114);
    ctx.fillStyle = "#E2E8F0"; ctx.font = "800 15px sans-serif";
    const act = pl.toss_choice === "DEFER" ? `DEFERS — ${pl.first_rec} RECEIVES KICKOFF` : `ELECTS TO RECEIVE OPENING KICKOFF`;
    ctx.fillText(act, cx, 148);
  }
  ctx.restore();

  const flipT = clamp(t / 0.62, 0, 1);
  const arcY = cy + 60 - Math.sin(flipT * Math.PI) * 145;
  const spinX = t < 0.62 ? Math.max(0.12, Math.abs(Math.cos(flipT * Math.PI * 10))) : 1.0;
  const coinR = 44 + (t < 0.62 ? Math.sin(flipT * Math.PI) * 14 : 0);

  if (t >= 0.62) {
    const pt = clamp((t - 0.62) / 0.30, 0, 1);
    ctx.beginPath(); ctx.arc(cx, cy + 60, 44 + pt * 52, 0, Math.PI * 2);
    ctx.strokeStyle = `rgba(250,204,21,${1 - pt})`; ctx.lineWidth = 4; ctx.stroke();
  }

  ctx.save();
  ctx.translate(cx, arcY);
  ctx.scale(spinX, 1);
  const grad = ctx.createRadialGradient(-10, -10, 6, 0, 0, coinR);
  grad.addColorStop(0, "#FEF08A"); grad.addColorStop(0.65, "#EAB308"); grad.addColorStop(1, "#A16207");
  ctx.fillStyle = grad;
  ctx.beginPath(); ctx.arc(0, 0, coinR, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = "#FEF9C3"; ctx.lineWidth = 3.5; ctx.stroke();
  ctx.fillStyle = "#422006"; ctx.font = "900 18px sans-serif"; ctx.textAlign = "center";
  ctx.fillText(t < 0.62 ? (Math.floor(flipT * 10) % 2 === 0 ? "HEADS" : "TAILS") : (pl.coin_face || "HEADS"), 0, 6);
  ctx.restore();
}

function drawFinalBoxOverlay(pl, t) {
  drawField(pl, t);
  const reveal = easeOut(clamp(t / 0.45, 0, 1));
  ctx.save();
  ctx.fillStyle = `rgba(7,12,24,${0.72 * reveal})`;
  ctx.fillRect(0, 0, W, H);

  const cardW = 860, cardH = 468;
  const cx = (W - cardW) / 2;
  const cy = (H - cardH) / 2 + (1 - reveal) * 32;
  ctx.globalAlpha = reveal;

  ctx.fillStyle = "#0F172A";
  drawRoundRect(cx, cy, cardW, cardH, 18); ctx.fill();
  ctx.strokeStyle = "#00E676"; ctx.lineWidth = 2.6; ctx.stroke();

  ctx.fillStyle = "#111C2F";
  drawRoundRect(cx + 2, cy + 2, cardW - 4, 48, 16); ctx.fill();
  ctx.fillStyle = "#00E676"; ctx.font = "900 16px sans-serif"; ctx.textAlign = "center";
  ctx.fillText("🏆 FINAL BOX SCORE — COLTEN MODEL TRUE CONSENSUS SIM (1,000 RUNS)", W / 2, cy + 32);

  const scY = cy + 98;
  if (awayImg.complete && awayImg.naturalWidth) ctx.drawImage(awayImg, cx + 65, scY - 34, 62, 62);
  if (homeImg.complete && homeImg.naturalWidth) ctx.drawImage(homeImg, cx + cardW - 127, scY - 34, 62, 62);

  ctx.textAlign = "left";
  ctx.fillStyle = "#F8FAFC"; ctx.font = "900 24px sans-serif"; ctx.fillText(AWAY.name.toUpperCase(), cx + 140, scY - 4);
  ctx.fillStyle = "#94A3B8"; ctx.font = "700 13px sans-serif"; ctx.fillText(AWAY.abbr, cx + 140, scY + 18);

  ctx.textAlign = "right";
  ctx.fillStyle = "#F8FAFC"; ctx.font = "900 24px sans-serif"; ctx.fillText(HOME.name.toUpperCase(), cx + cardW - 140, scY - 4);
  ctx.fillStyle = "#94A3B8"; ctx.font = "700 13px sans-serif"; ctx.fillText(HOME.abbr, cx + cardW - 140, scY + 18);

  ctx.textAlign = "center";
  ctx.fillStyle = pl.away_sc >= pl.home_sc ? "#00E676" : "#E2E8F0"; ctx.font = "900 46px sans-serif"; ctx.fillText(String(pl.away_sc), W / 2 - 58, scY + 12);
  ctx.fillStyle = "#64748B"; ctx.font = "900 26px sans-serif"; ctx.fillText("–", W / 2, scY + 6);
  ctx.fillStyle = pl.home_sc >= pl.away_sc ? "#00E676" : "#E2E8F0"; ctx.font = "900 46px sans-serif"; ctx.fillText(String(pl.home_sc), W / 2 + 58, scY + 12);

  const qY = cy + 150;
  const cols = FSUM.has_ot ? ["TEAM", "Q1", "Q2", "Q3", "Q4", "OT", "FINAL"] : ["TEAM", "Q1", "Q2", "Q3", "Q4", "FINAL"];
  const colW = 720 / cols.length;
  const tblX = W / 2 - 360;
  ctx.fillStyle = "#0B1220";
  drawRoundRect(tblX, qY, 720, 84, 10); ctx.fill();
  ctx.strokeStyle = "#1E293B"; ctx.lineWidth = 1.4; ctx.stroke();

  cols.forEach((cName, idx) => {
    ctx.fillStyle = "#94A3B8"; ctx.font = "800 12px sans-serif"; ctx.textAlign = "center";
    ctx.fillText(cName, tblX + colW * idx + colW / 2, qY + 21);
  });
  const aQ = [AWAY.abbr, ...(FSUM.away_q || [0,0,0,0]), pl.away_sc];
  const hQ = [HOME.abbr, ...(FSUM.home_q || [0,0,0,0]), pl.home_sc];
  aQ.forEach((v, idx) => {
    ctx.fillStyle = idx === aQ.length - 1 ? "#38BDF8" : "#F8FAFC";
    ctx.font = idx === 0 || idx === aQ.length - 1 ? "900 15px sans-serif" : "700 14px sans-serif";
    ctx.fillText(String(v), tblX + colW * idx + colW / 2, qY + 47);
  });
  hQ.forEach((v, idx) => {
    ctx.fillStyle = idx === hQ.length - 1 ? "#38BDF8" : "#F8FAFC";
    ctx.font = idx === 0 || idx === hQ.length - 1 ? "900 15px sans-serif" : "700 14px sans-serif";
    ctx.fillText(String(v), tblX + colW * idx + colW / 2, qY + 72);
  });

  const mvpY = cy + 250;
  ctx.fillStyle = "rgba(250,204,21,0.14)";
  drawRoundRect(tblX, mvpY, 720, 36, 999); ctx.fill();
  ctx.strokeStyle = "rgba(250,204,21,0.5)"; ctx.lineWidth = 1.4; ctx.stroke();
  ctx.fillStyle = "#FACC15"; ctx.font = "900 15px sans-serif"; ctx.textAlign = "center";
  ctx.fillText("⭐ SIM MVP:  " + (FSUM.mvp || "—"), W / 2, mvpY + 23);

  const lY = cy + 304;
  const drawLeaderCard = (x0, tm, ldr) => {
    ctx.fillStyle = "#0B1220";
    drawRoundRect(x0, lY, 350, 140, 12); ctx.fill();
    ctx.strokeStyle = tm.color1; ctx.lineWidth = 2; ctx.stroke();
    ctx.textAlign = "left";
    ctx.fillStyle = tm.color2 || "#38BDF8"; ctx.font = "900 15px sans-serif";
    ctx.fillText(`${tm.abbr} ${tm.name.toUpperCase()} LEADERS`, x0 + 16, lY + 28);
    ctx.fillStyle = "#E2E8F0"; ctx.font = "700 14px sans-serif";
    ctx.fillText("🏈 " + (ldr.pass || "—"), x0 + 16, lY + 60);
    ctx.fillText("🏃 " + (ldr.rush || "—"), x0 + 16, lY + 90);
    ctx.fillText("🎯 " + (ldr.rec  || "—"), x0 + 16, lY + 120);
  };
  drawLeaderCard(tblX, AWAY, FSUM.away_leaders || {});
  drawLeaderCard(tblX + 370, HOME, FSUM.home_leaders || {});
  ctx.restore();
}

function drawPlay(pl, t) {
  if (pl.type === "coin_toss") { drawCoinToss(pl, t); return; }
  if (pl.type === "final_box") { drawFinalBoxOverlay(pl, t); return; }

  const dir = (pl.poss === AWAY.abbr) ? 1 : -1;
  const offTm = (pl.poss === AWAY.abbr) ? AWAY : HOME;
  const defTm = (pl.poss === AWAY.abbr) ? HOME : AWAY;

  const sX = ydToX(pl.s_abs), eX = ydToX(pl.e_abs), fdX = ydToX(pl.fd_abs);
  const midY = PAD_Y + FH / 2;

  ctx.save();
  if (pl.type === "sack" && t > 0.45 && t < 0.72) {
    const mag = (1 - (t - 0.45) / 0.27) * 6;
    ctx.translate((Math.random() - 0.5) * mag, (Math.random() - 0.5) * mag);
  }

  drawField(pl, t);

  if (pl.type !== "kickoff") {
    ctx.strokeStyle = "#38BDF8"; ctx.lineWidth = 3.2;
    ctx.beginPath(); ctx.moveTo(sX, PAD_Y); ctx.lineTo(sX, PAD_Y + FH); ctx.stroke();
    if (pl.type !== "punt" && pl.type !== "fg_good" && pl.type !== "fg_miss") {
      ctx.strokeStyle = "#FACC15"; ctx.lineWidth = 3.4;
      ctx.beginPath(); ctx.moveTo(fdX, PAD_Y); ctx.lineTo(fdX, PAD_Y + FH); ctx.stroke();
    }
  }

  if (pl.type === "kickoff" || pl.type === "punt") {
    const kX = (pl.type === "kickoff") ? ydToX(pl.poss === AWAY.abbr ? 65 : 35) : sX - dir * 28;
    const landX = (pl.type === "kickoff") ? ydToX(pl.poss === AWAY.abbr ? 6 : 94) : eX;
    const flightT = clamp(t / 0.58, 0, 1);
    const retT = clamp((t - 0.58) / 0.38, 0, 1);

    ctx.save(); ctx.setLineDash([6, 5]); ctx.strokeStyle = "rgba(250,204,21,0.62)"; ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.moveTo(kX, midY); ctx.quadraticCurveTo((kX + landX)/2, midY - 96, landX, midY); ctx.stroke();
    ctx.restore();

    drawPlayerDot(kX, midY, defTm.color1, "#FFF", pl.p1, false, 9.5);
    const rx = (pl.type === "kickoff") ? lerp(landX, eX, easeOut(retT)) : eX;
    drawPlayerDot(rx, midY, offTm.color1, "#FFF", pl.p2 || pl.poss, true, 11);

    if (t < 0.58) {
      drawFootball(lerp(kX, landX, flightT), midY, Math.sin(flightT * Math.PI) * 68, flightT * 8);
    } else {
      drawFootball(rx + dir * 8, midY);
      if (t > 0.72) drawCallout(rx, midY - 42, pl.result, "#38BDF8", "#082F49");
    }
  }
  else if (pl.type === "fg_good" || pl.type === "fg_miss") {
    const kickX = sX - dir * 36;
    const goalX = (dir === 1) ? ydToX(110) : ydToX(-10);
    const endY = pl.type === "fg_good" ? midY : (midY + (pl.id % 2 === 0 ? -54 : 54));
    const kt = clamp((t - 0.15) / 0.65, 0, 1);
    drawPlayerDot(kickX - dir * 12, midY + 18, offTm.color1, "#FFF", pl.p1, true, 10.5);
    for (let i = -3; i <= 3; i++) drawPlayerDot(sX - dir * 8, midY + i * 20, offTm.color1, "#FFF", "", false, 7.8);
    drawFootball(lerp(kickX, goalX, kt), lerp(midY, endY, kt), Math.sin(kt * Math.PI) * 76, kt * 10);
    if (t > 0.78) drawCallout(goalX - dir * 75, midY - 40, pl.result, pl.type === "fg_good" ? "#00E676" : "#F87171", "#0B1220");
  }
  else {
    const qbBaseX = sX - dir * 32;
    const dropT = clamp(t / 0.25, 0, 1);
    const qbX = (pl.type === "run") ? (sX - dir * 28) : lerp(sX - dir * 22, qbBaseX - dir * 18, dropT);
    const qbY = midY;

    const trenchPush = Math.sin(t * 16) * 3;
    for (let i = -2; i <= 2; i++) drawPlayerDot(sX - dir * (9 - trenchPush), midY + i * 22, offTm.color1, "#E2E8F0", "", false, 8);
    for (let i = -1.5; i <= 1.5; i += 1) {
      const blitz = (pl.type === "sack" && i === 1.5);
      const dx = blitz ? lerp(sX + dir * 11, qbX, easeOut(clamp((t - 0.14) / 0.36, 0, 1))) : (sX + dir * (12 + trenchPush));
      const dy = blitz ? lerp(midY + i * 30, qbY, easeOut(clamp((t - 0.14) / 0.36, 0, 1))) : (midY + i * 28);
      drawPlayerDot(dx, dy, defTm.color1, "#E2E8F0", blitz ? pl.p2 : "", blitz, blitz ? 11 : 8);
    }

    const lbX = clamp(sX + dir * 42, PAD_X + 24, W - PAD_X - 24);
    const sfX = clamp(sX + dir * 108, PAD_X + 24, W - PAD_X - 24);
    [-82, 82].forEach(oy => drawPlayerDot(lbX, midY + oy, defTm.color1, "#CBD5E1", "", false, 8));
    [-122, 122].forEach(oy => drawPlayerDot(sfX, midY + oy, defTm.color1, "#CBD5E1", "", false, 8));

    if (pl.type === "pass" || pl.type === "inc" || pl.type === "int") {
      const laneSign = (pl.id % 2 === 0) ? -1 : 1;
      const startY = midY + laneSign * (pl.route === "screen" ? 68 : 138);
      const airDist = Math.max(4, pl.air_yds || Math.abs(pl.yards) || 10);
      const catchAbs = clamp(pl.s_abs + dir * airDist, 1, 99);
      const catchX = ydToX(catchAbs);
      const catchY = midY + laneSign * (pl.route === "slant" || pl.route === "post" ? 36 : 110);

      const decT = clamp(t / 0.75, 0, 1);
      drawPlayerDot(lerp(sX - dir * 6, clamp(sX + dir * 82, PAD_X+30, W-PAD_X-30), decT), midY - laneSign * 138, offTm.color1, "#FFF", "", false, 8.5);

      const routeT = clamp(t / 0.58, 0, 1);
      const yacT = clamp((t - 0.58) / 0.34, 0, 1);
      let wrX = lerp(sX - dir * 6, catchX, easeOut(routeT));
      let wrY = lerp(startY, catchY, easeOut(routeT));
      if (pl.type === "pass" && t > 0.58) {
        wrX = lerp(catchX, eX, easeOut(yacT));
        wrY = lerp(catchY, midY + laneSign * 52, easeOut(yacT));
      }

      ctx.save(); ctx.setLineDash([6, 5]); ctx.strokeStyle = "rgba(56,189,248,0.75)"; ctx.lineWidth = 3;
      ctx.beginPath(); ctx.moveTo(sX - dir * 6, startY); ctx.lineTo(catchX, catchY);
      if (pl.type === "pass") ctx.lineTo(eX, midY + laneSign * 52);
      ctx.stroke(); ctx.restore();

      let dbX = wrX + dir * 20, dbY = wrY - laneSign * 16;
      if (pl.type === "int") {
        if (t <= 0.58) {
          dbX = lerp(catchX + dir * 38, catchX, easeOut(routeT));
          dbY = lerp(catchY - laneSign * 26, catchY, easeOut(routeT));
        } else {
          dbX = lerp(catchX, eX, easeOut(yacT));
          dbY = lerp(catchY, midY, easeOut(yacT));
          ctx.save(); ctx.strokeStyle = "#F87171"; ctx.lineWidth = 3.8;
          ctx.beginPath(); ctx.moveTo(catchX, catchY); ctx.lineTo(dbX, dbY); ctx.stroke(); ctx.restore();
        }
      }

      drawPlayerDot(qbX, qbY, offTm.color1, "#FFF", pl.p1, t < 0.40, 11.5);
      drawPlayerDot(wrX, wrY, offTm.color1, "#FFF", pl.p2, pl.type === "pass" && t >= 0.55, 11.5);
      drawPlayerDot(dbX, dbY, defTm.color1, "#FFF", pl.type === "int" ? pl.p2 : "", pl.type === "int" && t >= 0.55, 10);

      if (t < 0.14) {
        drawFootball(lerp(sX - dir * 8, qbX, t / 0.14), midY);
      } else if (t < 0.34) {
        drawFootball(qbX + dir * 8, qbY);
      } else if (t < 0.58) {
        const ft = (t - 0.34) / 0.24;
        const bx = lerp(qbX, catchX, ft), by = lerp(qbY, catchY, ft);
        const lift = Math.sin(ft * Math.PI) * Math.min(58, 20 + airDist * 1.2);
        ctx.save(); ctx.strokeStyle = "rgba(250,204,21,0.6)"; ctx.lineWidth = 2.6;
        ctx.beginPath(); ctx.moveTo(qbX, qbY); ctx.lineTo(bx, by - lift * 0.4); ctx.stroke(); ctx.restore();
        drawFootball(bx, by, lift, Math.atan2(catchY - qbY, catchX - qbX));
      } else {
        if (pl.type === "pass") {
          drawFootball(wrX + dir * 9, wrY);
          if (t < 0.72) {
            const rt = (t - 0.58) / 0.14;
            ctx.beginPath(); ctx.arc(catchX, catchY, 12 + rt * 28, 0, Math.PI * 2);
            ctx.strokeStyle = `rgba(0,230,118,${1 - rt})`; ctx.lineWidth = 3.5; ctx.stroke();
          }
          if (t > 0.76) drawCallout(wrX, wrY - 40, pl.result, pl.td ? "#00E676" : "#38BDF8", "#052E16");
        } else if (pl.type === "inc") {
          drawFootball(catchX + dir * 12, catchY + 14);
          drawCallout(catchX, catchY - 36, "INCOMPLETE", "#64748B", "#F8FAFC");
        } else if (pl.type === "int") {
          drawFootball(dbX - dir * 9, dbY);
          if (t < 0.76) {
            const rt = (t - 0.58) / 0.18;
            ctx.beginPath(); ctx.arc(catchX, catchY, 14 + rt * 38, 0, Math.PI * 2);
            ctx.strokeStyle = `rgba(248,113,113,${1 - rt})`; ctx.lineWidth = 4.5; ctx.stroke();
          }
          drawCallout(dbX, dbY - 40, "🚨 INTERCEPTED!", "#F87171", "#FFFFFF");
        }
      }
    }
    else if (pl.type === "run" || pl.type === "fumble") {
      const laneOff = pl.route === "left" ? -86 : (pl.route === "right" ? 86 : (pl.route === "scramble" ? -52 : 16));
      const rbStartX = pl.route === "scramble" ? qbX : (sX - dir * 48);
      const rbStartY = pl.route === "scramble" ? midY : (midY + 22);
      const runT = clamp((t - 0.18) / 0.68, 0, 1);
      const rx = lerp(rbStartX, eX, easeOut(runT));
      const ry = lerp(rbStartY, midY + laneOff * Math.sin(runT * Math.PI * 0.75), easeOut(runT));

      ctx.save(); ctx.strokeStyle = pl.type === "fumble" ? "#F59E0B" : "#00E676"; ctx.lineWidth = 4;
      ctx.beginPath(); ctx.moveTo(rbStartX, rbStartY);
      ctx.quadraticCurveTo((rbStartX + rx)/2, midY + laneOff, rx, ry); ctx.stroke(); ctx.restore();

      if (pl.route !== "scramble") drawPlayerDot(qbX, qbY, offTm.color1, "#FFF", pl.p1, t < 0.22, 10);
      drawPlayerDot(rx, ry, offTm.color1, "#FFF", pl.p2, true, 12);
      drawFootball(rx + dir * 9, ry);
      if (t > 0.76) drawCallout(rx, ry - 40, pl.result, pl.td ? "#00E676" : (pl.type === "fumble" ? "#F87171" : "#38BDF8"), "#052E16");
    }
    else if (pl.type === "sack") {
      const skX = t < 0.50 ? qbX : lerp(qbX, eX, easeOut(clamp((t - 0.50) / 0.30, 0, 1)));
      drawPlayerDot(skX, qbY, offTm.color1, "#FFF", pl.p1, true, 11.5);
      drawFootball(skX + dir * 7, qbY);
      if (t >= 0.48) {
        const rt = clamp((t - 0.48) / 0.28, 0, 1);
        ctx.beginPath(); ctx.arc(skX, qbY, 14 + rt * 40, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(248,113,113,${1 - rt})`; ctx.lineWidth = 4.5; ctx.stroke();
        drawCallout(skX, qbY - 42, "💥 " + pl.result, "#F87171", "#FFFFFF");
      }
    }
  }

  if (pl.td && t > 0.70) {
    const ct = (t - 0.70) / 0.30;
    const ezCenter = (pl.poss === AWAY.abbr) ? ydToX(105) : ydToX(-5);
    for (let i = 0; i < 28; i++) {
      const ang = (i / 28) * Math.PI * 2 + ct * 2;
      const rad = 22 + ct * 105 * (0.5 + (i % 3) * 0.25);
      ctx.fillStyle = i % 2 === 0 ? "#00E676" : (i % 3 === 0 ? "#FACC15" : "#FFFFFF");
      ctx.globalAlpha = Math.max(0, 1 - ct * 0.85);
      ctx.beginPath();
      ctx.arc(ezCenter + Math.cos(ang) * rad * 0.5, midY + Math.sin(ang) * rad, 4, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = "rgba(11,18,32,0.90)";
    drawRoundRect(W/2 - 175, PAD_Y + 18, 350, 48, 12); ctx.fill();
    ctx.strokeStyle = "#00E676"; ctx.lineWidth = 2.6; ctx.stroke();
    ctx.fillStyle = "#00E676"; ctx.font = "900 22px sans-serif"; ctx.textAlign = "center";
    ctx.fillText(`🎉 TOUCHDOWN ${offTm.name.toUpperCase()}!`, W/2, PAD_Y + 49);
  }

  drawWeather();
  ctx.restore();
}

function tick(now) {
  const dt = Math.min(0.08, (now - lastTs) / 1000);
  lastTs = now;

  if (PLAYS.length) {
    const curPl = PLAYS[curIdx];
    if (isPlaying) {
      const dur = curPl.type === "coin_toss" ? 3.2 : (curPl.type === "final_box" ? 2.5 : ((curPl.td || curPl.to) ? 2.45 : 1.75));
      playT += (dt * speedMult) / dur;
      if (playT >= 1.0) {
        if (curIdx < PLAYS.length - 1) {
          curIdx += 1;
          playT = 0.0;
          syncUI(curIdx);
        } else {
          playT = 1.0;
          isPlaying = false;
          btnPlay.textContent = "↺ Replay";
          syncUI(curIdx);
        }
      }
    } else if (playT < 0.96) {
      playT = Math.min(0.98, playT + dt * 0.95);
    }

    ctx.setTransform(canvas.width / W, 0, 0, canvas.height / H, 0, 0);
    ctx.clearRect(0, 0, W, H);
    drawPlay(curPl, clamp(playT, 0, 1));
  }
  requestAnimationFrame(tick);
}

if (PLAYS.length) {
  btnPlay.textContent = "⏸ Pause";
  syncUI(0);
  requestAnimationFrame(tick);
}
</script>
</body>
</html>
"""


def _render_html_box(html_str: str, height: int = 960):
    if hasattr(st, "iframe"):
        st.iframe(html_str, height=height)
    else:
        components.html(html_str, height=height, scrolling=False)


# ==============================================================================
# 6. HELPER: RENDER ONE TIER OF THE 3-STYLE SIM PARLAY STUDIO
# ==============================================================================
def _render_sim_parlay_tier(
    title: str,
    subtitle: str,
    accent: str,
    tier_data: dict,
    n_legs: int,
    n_sims: int,
    ctx: dict,
    tier_key: str,
    on_load_slip,
):
    pool = tier_data.get("pool") or []
    joint_map = tier_data.get("joint") or {}
    if len(pool) < 3:
        st.info("Not enough strictly-hit legs (>= -1500 Fair Odds) for this tier in this matchup.")
        return

    actual_n = min(n_legs, len(pool))
    chosen = pool[:actual_n]
    joint_p = float(joint_map.get(actual_n, 0.01))
    fair_parlay_odds = _fmt_american(_prob_to_american(max(0.002, joint_p)))

    st.markdown(
        f"""
        <div class="sb-card" style="padding:13px 15px; border:1px solid {accent}; background:linear-gradient(135deg, #0F172A 0%, #111C2F 100%); margin-bottom:10px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                <div>
                    <div style="font-size:1.00rem; font-weight:900; color:#F8FAFC;">{title} ({actual_n} Legs)</div>
                    <div style="font-size:0.76rem; color:#CBD5E1;">{subtitle} • Strictly hit in True Sim • Min -1500 Leg Odds</div>
                </div>
                <div style="text-align:right;">
                    <div style="font-size:1.22rem; font-weight:900; color:{accent};">Fair SGP: {fair_parlay_odds}</div>
                    <div style="font-size:0.75rem; color:#94A3B8; font-weight:800;">{joint_p*100:.1f}% Hit Rate ({n_sims:,} sims)</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for idx, lg in enumerate(chosen, start=1):
        hr_pct = lg["sim_hit_rate"] * 100.0
        leg_odds_str = _fmt_american(lg["fair_odds"])
        sim_note = (
            f"Sim Result: {lg['true_sim_val']:+d} margin" if lg["stat_key"] == "spread"
            else (f"Sim Result: {lg['true_sim_val']} total pts" if lg["stat_key"] == "total"
            else (f"Sim Result: {lg['true_sim_val']} TD" if lg["stat_key"] == "anytime_td"
            else f"Sim Result: {lg['true_sim_val']} {lg['market'].replace(' (Alt)', '')}"))
        )
        st.markdown(
            f"""
            <div class="sb-card" style="padding:9px 12px; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center; gap:8px; border-left:3px solid {accent};">
                <div>
                    <div style="font-weight:800; color:#F8FAFC; font-size:0.87rem;">
                        {idx}. {html.escape(lg['label'])}
                        <span style="color:#94A3B8; font-weight:700; font-size:0.75rem;">({lg['team']})</span>
                    </div>
                    <div style="font-size:0.75rem; color:#94A3B8;">
                        ✅ {html.escape(sim_note)} &nbsp;•&nbsp; Fair Odds: <b style="color:#FACC15;">{leg_odds_str}</b>
                    </div>
                </div>
                <span style="background:rgba(15,23,42,0.9); border:1px solid {accent}; color:{accent}; border-radius:999px; padding:3px 9px; font-size:0.73rem; font-weight:900; white-space:nowrap;">
                    {hr_pct:.1f}% Sims
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if on_load_slip is not None:
        slip_ready = []
        for lg in chosen:
            slip_ready.append({
                "id": lg["id"],
                "conflict_key": lg["conflict_key"],
                "label": lg["label"],
                "market": lg["market"],
                "game": ctx["matchup"],
                "team": lg["team"],
                "type_group": "game" if lg["is_game"] else "prop",
                "model_prob": float(lg["sim_hit_rate"]),
                "odds": int(lg["fair_odds"]),
                "ev": 0.03,
                "player_ids": [] if lg["is_game"] else [lg["pid"]],
                "prop_meta": None if lg["is_game"] else {
                    "player": lg["player"],
                    "pid": lg["pid"],
                    "team": lg["team"],
                    "pos": lg["pos"],
                    "prop_label": lg["market"],
                    "proj": float(lg["true_sim_val"]),
                    "est_line": float(lg["alt_line"]),
                },
            })
        st.button(
            f"🎫 Load {actual_n}-Leg {title} into Bet Slip",
            key=f"sim_load_{tier_key}_{ctx['matchup']}_{actual_n}",
            type="primary",
            use_container_width=True,
            on_click=on_load_slip,
            args=(slip_ready,),
        )


# ==============================================================================
# 7. MAIN STREAMLIT VIEW: 🎮 STANDALONE COLTEN SIM STUDIO
# ==============================================================================
def render_game_sim_view(
    bundle: dict,
    games_list: list[dict],
    team_meta: dict,
    hidden_players: dict,
    custom_lines: dict,
    on_back_to_games,
    on_load_slip=None,
):
    if not games_list:
        st.warning("No games available for this week.")
        return

    matchups = [g["matchup"] for g in games_list]
    if "sim_matchup" not in st.session_state or st.session_state.sim_matchup not in matchups:
        st.session_state.sim_matchup = matchups[0]

    def _set_sim_matchup(m_str: str):
        st.session_state.sim_matchup = m_str

    cur_idx = matchups.index(st.session_state.sim_matchup)
    game_obj = games_list[cur_idx]
    ctx = _extract_game_context(game_obj)
    away_info = _team_info(ctx["away"], team_meta)
    home_info = _team_info(ctx["home"], team_meta)

    # ---- STANDALONE BROADCAST SIM STUDIO HEADER (ZERO KEYBOARD POPUP) ----
    q_sim = ctx.get("quant_sim") or {}
    q_badge = (
        f"🧠 QUANT RIDGE + PROE ACTIVE • Model Proj: {ctx['away']} {ctx['proj_away']:.1f} – {ctx['home']} {ctx['proj_home']:.1f}"
        if q_sim.get("enabled")
        else f"⚙️ BASE MODEL (QUANT OFF) • Model Proj: {ctx['away']} {ctx['proj_away']:.1f} – {ctx['home']} {ctx['proj_home']:.1f}"
    )
    sp_txt = f"{ctx['home']} {ctx['vegas_spread']:+.1f}" if ctx["vegas_spread"] != 0 else "PK"
    st.markdown(
        f"""
        <div style="
            background: linear-gradient(125deg, {away_info['color1']}CC 0%, #0F172A 48%, {home_info['color1']}CC 100%);
            border: 1px solid #334155;
            border-radius: 16px;
            padding: 14px 16px;
            margin-bottom: 10px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.4);
        ">
            <div style="text-align:center; font-size:0.72rem; font-weight:900; letter-spacing:0.08em; color:#00E676; text-transform:uppercase;">
                🎮 COLTEN SIM STUDIO • 1,000-RUN TRUE CONSENSUS ENGINE
            </div>
            <div style="text-align:center; font-size:0.70rem; font-weight:800; color:#38BDF8; margin-top:2px;">
                {html.escape(q_badge)}
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; margin-top:8px;">
                <div style="display:flex; align-items:center; gap:10px;">
                    <img src="{away_info['logo']}" style="width:44px; height:44px; object-fit:contain; filter:drop-shadow(0 2px 6px rgba(0,0,0,0.7));" />
                    <div>
                        <div style="font-size:1.10rem; font-weight:900; color:#FFFFFF;">{away_info['abbr']}</div>
                        <div style="font-size:0.74rem; color:#CBD5E1; font-weight:700;">{away_info['name']}</div>
                    </div>
                </div>
                <div style="text-align:center;">
                    <div style="font-size:0.82rem; font-weight:900; color:#FACC15;">AT</div>
                    <div style="font-size:0.72rem; color:#E2E8F0; font-weight:700; margin-top:2px;">{sp_txt} • O/U {ctx['vegas_total']:.1f}</div>
                    <div style="font-size:0.68rem; color:#94A3B8;">{html.escape(ctx['wx_label'])}</div>
                </div>
                <div style="display:flex; align-items:center; gap:10px; text-align:right;">
                    <div>
                        <div style="font-size:1.10rem; font-weight:900; color:#FFFFFF;">{home_info['abbr']}</div>
                        <div style="font-size:0.74rem; color:#CBD5E1; font-weight:700;">{home_info['name']}</div>
                    </div>
                    <img src="{home_info['logo']}" style="width:44px; height:44px; object-fit:contain; filter:drop-shadow(0 2px 6px rgba(0,0,0,0.7));" />
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Quick Tap Navigation Row (Prev / Next / Back to Games — never opens mobile keyboard)
    prev_m = matchups[(cur_idx - 1) % len(matchups)]
    next_m = matchups[(cur_idx + 1) % len(matchups)]
    nc1, nc2, nc3 = st.columns([1.3, 1.3, 1.0])
    with nc1:
        st.button(f"◀ {prev_m}", key="sim_prev_gm", use_container_width=True, on_click=_set_sim_matchup, args=(prev_m,))
    with nc2:
        st.button(f"{next_m} ▶", key="sim_next_gm", use_container_width=True, on_click=_set_sim_matchup, args=(next_m,))
    with nc3:
        st.button("🏈 Games", key="sim_back_btn", use_container_width=True, on_click=on_back_to_games)

    # Tap-Only Visual Matchup Switcher Grid (Zero keyboard popup!)
    with st.expander(f"🏟️ Switch Matchup Slate ({len(games_list)} Games — Tap to Launch Sim)", expanded=False):
        st.caption("Tap any matchup below to load its 1,000-run True Consensus Simulation.")
        cols_per_row = 2
        for r_i in range(0, len(games_list), cols_per_row):
            row_cols = st.columns(cols_per_row)
            for c_i in range(cols_per_row):
                g_idx = r_i + c_i
                if g_idx >= len(games_list):
                    continue
                g_item = games_list[g_idx]
                g_m = g_item["matchup"]
                g_ctx = _extract_game_context(g_item)
                is_cur = (g_m == st.session_state.sim_matchup)
                g_sp = f"{g_ctx['home']} {g_ctx['vegas_spread']:+.1f}" if g_ctx["vegas_spread"] != 0 else "PK"
                btn_lbl = f"{'✓ ' if is_cur else '🎮 '}{g_m}\n{g_sp} • O/U {g_ctx['vegas_total']:.1f}"
                with row_cols[c_i]:
                    st.button(
                        btn_lbl,
                        key=f"sim_tile_{g_idx}_{g_m}",
                        type="primary" if is_cur else "secondary",
                        use_container_width=True,
                        on_click=_set_sim_matchup,
                        args=(g_m,),
                    )

    # ---- RUN 1,000-SIM CONSENSUS SUITE ----
    hidden_ids = set((hidden_players or {}).keys())
    game_legs = (bundle.get("legs_by_game") or {}).get(game_obj["matchup"], [])
    team_rosters = bundle.get("team_rosters") or {}

    away_unit, away_props = _extract_team_unit(ctx["away"], game_legs, team_rosters, hidden_ids, custom_lines or {})
    home_unit, home_props = _extract_team_unit(ctx["home"], game_legs, team_rosters, hidden_ids, custom_lines or {})
    all_props = away_props + home_props

    seed_key = (
        f"{game_obj['matchup']}|"
        f"{round(ctx['proj_away'], 1)}|"
        f"{round(ctx['proj_home'], 1)}|"
        f"{q_sim.get('enabled', False)}|"
        f"{q_sim.get('cfg_sig', 'base')}"
    )
    stable_seed = 2026 + (int(hashlib.md5(seed_key.encode("utf-8")).hexdigest()[:8], 16) % 90000)
    suite = run_consensus_sim_suite(
        json.dumps(ctx, sort_keys=True),
        json.dumps(away_unit, sort_keys=True),
        json.dumps(home_unit, sort_keys=True),
        json.dumps(all_props, sort_keys=True),
        n_sims=1000,
        base_seed=stable_seed,
    )

    true_sim = suite["true_sim"]
    player_meta = {
        pid: {"team": v["team"], "name": v["name"], "abbr": v["abbr"], "pos": v["pos"]}
        for pid, v in true_sim["stats"].items()
    }

    payload = {
        "away": away_info,
        "home": home_info,
        "wx_type": ctx["wx_type"],
        "wx_label": ctx["wx_label"],
        "sim_label": (
            f"Quant Ridge+PROE Sim ({suite['n_sims']:,} Runs)"
            if q_sim.get("enabled")
            else f"Base Consensus Sim ({suite['n_sims']:,} Runs)"
        ),
        "plays": true_sim["plays"],
        "player_meta": player_meta,
        "final_summary": suite["final_summary"],
    }
    safe_json = json.dumps(payload).replace("</", "<\\/")
    rendered_html = _SIM_HTML_TEMPLATE.replace("__SIM_DATA__", safe_json)

    # Render Interactive Animated Field (Coin Toss -> Plays -> Final Box Score)
    _render_html_box(rendered_html, height=960)

    # 1,000-Sim Consensus Metrics
    st.markdown(f"#### 📊 {suite['n_sims']:,}-Sim Consensus ({ctx['matchup']})")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(f"{ctx['away']} Win %", f"{suite['away_win_pct']:.1f}%", f"Avg {suite['avg_away']:.1f} pts")
    m2.metric(f"{ctx['home']} Win %", f"{suite['home_win_pct']:.1f}%", f"Avg {suite['avg_home']:.1f} pts")
    sp_lbl = f"{ctx['home']} {ctx['vegas_spread']:+.1f}" if ctx["vegas_spread"] != 0 else f"{ctx['home']} PK"
    m3.metric(f"Cover ({sp_lbl})", f"{suite['home_cover_pct']:.1f}%", "Home ATS")
    m4.metric(f"Over {ctx['vegas_total']:.1f}", f"{suite['over_pct']:.1f}%", f"Under {100.0 - suite['over_pct']:.1f}%")

    st.divider()

    # ---- 3-STYLE SIM PARLAY STUDIO (STRICTLY HIT IN TRUE SIM, >= -1500 FAIR LEG ODDS) ----
    st.markdown(f"#### ⚡ Sim Parlay Studio ({ctx['matchup']})")
    st.caption(
        "Every leg **strictly hit in the True Consensus Sim**, stays **SGP-legal** (no Carries, Completions, Pass Att, or INTs), "
        "and enforces a **-1500 minimum Fair Leg Odds** floor so legs are bettable and profitable on FanDuel/DraftKings."
    )

    sp_data = suite.get("sim_parlays") or {}
    max_avail = max(
        len((sp_data.get("conservative") or {}).get("pool") or []),
        len((sp_data.get("middle") or {}).get("pool") or []),
        len((sp_data.get("juiced") or {}).get("pool") or []),
        3,
    )
    slider_max = min(16, max(3, max_avail))
    n_legs = st.slider(
        "Sim Parlay Legs (3 to 16)",
        min_value=3,
        max_value=slider_max,
        value=min(4, slider_max),
        step=1,
        key=f"sim_studio_legs_{ctx['matchup']}",
    )

    t_cons, t_mid, t_jui = st.tabs(["🛡️ Conservative", "⚖️ Middle Ground", "🚀 Super Juiced"])
    with t_cons:
        _render_sim_parlay_tier(
            "🛡️ Conservative Sim SGP",
            "Profitable floor alt-lines (target ~74% hit rate per leg)",
            "#00E676",
            sp_data.get("conservative") or {},
            n_legs, suite["n_sims"], ctx, "cons", on_load_slip,
        )
    with t_mid:
        _render_sim_parlay_tier(
            "⚖️ Middle Ground Sim SGP",
            "Balanced payout & strong sim alignment (target ~58% per leg)",
            "#38BDF8",
            sp_data.get("middle") or {},
            n_legs, suite["n_sims"], ctx, "mid", on_load_slip,
        )
    with t_jui:
        _render_sim_parlay_tier(
            "🚀 Super Juiced Sim SGP",
            "Upside alt-lines, TDs & game script straight from True Sim",
            "#F59E0B",
            sp_data.get("juiced") or {},
            n_legs, suite["n_sims"], ctx, "juiced", on_load_slip,
        )

    # Full 1,000-Sim Standard Prop Hit Rates
    if suite["prop_summary"]:
        with st.expander(f"🎯 Full 1,000-Sim Standard Prop Hit Rates ({len(suite['prop_summary'])} props)", expanded=False):
            st.caption("Uses your active DK/FD line sliders if adjusted. Sorted by strongest Over/Under lean.")
            for pr in suite["prop_summary"][:16]:
                lean_over = pr["over_pct"] >= 50.0
                best_pct = pr["over_pct"] if lean_over else pr["under_pct"]
                side_txt = "OVER" if lean_over else "UNDER"
                badge_c = "#00E676" if best_pct >= 60.0 else ("#38BDF8" if best_pct >= 54.0 else "#94A3B8")
                st.markdown(
                    f"""
                    <div class="sb-card" style="padding:8px 12px; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center; gap:8px;">
                        <div>
                            <div style="font-weight:800; color:#F8FAFC; font-size:0.86rem;">
                                {html.escape(pr['player'])} <span style="color:#94A3B8; font-weight:700;">({pr['team']} • {pr['pos']})</span>
                            </div>
                            <div style="font-size:0.76rem; color:#94A3B8;">
                                {html.escape(pr['market'])} • Line: <b style="color:#E2E8F0;">{pr['line']}</b> • Sim Avg: <b style="color:#FACC15;">{pr['sim_avg']}</b>
                            </div>
                        </div>
                        <span style="background:rgba(15,23,42,0.9); border:1px solid {badge_c}; color:{badge_c}; border-radius:999px; padding:3px 9px; font-size:0.75rem; font-weight:900;">
                            {side_txt} {best_pct:.1f}%
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )