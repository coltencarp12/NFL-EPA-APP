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


# ==============================================================================
# 2. EXTRACT COLTEN MODEL TEAM PROJECTIONS & ROSTER TARGET SHARES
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

    # Weather detection from game_obj / deep_dive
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
    }


def _extract_team_unit(
    team: str,
    game_legs: list[dict],
    team_rosters: dict,
    hidden_ids: set,
    custom_lines: dict,
) -> tuple[dict, list[dict]]:
    """
    Pulls active QB, RBs, WRs, and TEs with their Colten Model projections and prop lines
    from legs_by_game (automatically honoring swaps, hidden players, and DK/FD custom lines).
    """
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

        if not pos:
            if "pass" in plabel or "comp" in plabel or "int" in plabel:
                pos = "QB"
            elif "rush" in plabel or "carr" in plabel:
                pos = "RB"
            else:
                pos = "WR"

        p = players.setdefault(pid, {
            "pid": pid,
            "name": pname,
            "abbr": _abbr_name(pname),
            "pos": pos,
            "jersey": str(rp.get("jersey", "")),
            "pass_yds": 0.0, "pass_tds": 0.0, "comp": 0.0, "att": 0.0, "ints": 0.75,
            "rush_yds": 0.0, "carries": 0.0, "rec_yds": 0.0, "recs": 0.0, "td_proj": 0.25,
        })

        stat_key = None
        if "pass" in plabel and "yd" in plabel:
            p["pass_yds"] = max(p["pass_yds"], proj)
            p["pos"] = "QB"
            stat_key = "pass_yds"
        elif "pass" in plabel and "td" in plabel:
            p["pass_tds"] = max(p["pass_tds"], proj)
            p["pos"] = "QB"
            stat_key = "pass_tds"
        elif "comp" in plabel:
            p["comp"] = max(p["comp"], proj)
            p["pos"] = "QB"
            stat_key = "comp"
        elif "pass" in plabel and "att" in plabel:
            p["att"] = max(p["att"], proj)
            p["pos"] = "QB"
            stat_key = "att"
        elif "int" in plabel:
            p["ints"] = max(0.25, proj)
            p["pos"] = "QB"
            stat_key = "ints"
        elif "rush" in plabel and "yd" in plabel:
            p["rush_yds"] = max(p["rush_yds"], proj)
            stat_key = "rush_yds"
        elif "carr" in plabel or ("rush" in plabel and "att" in plabel):
            p["carries"] = max(p["carries"], proj)
            stat_key = "carries"
        elif "rec" in plabel and "yd" in plabel:
            p["rec_yds"] = max(p["rec_yds"], proj)
            stat_key = "rec_yds"
        elif "rec" in plabel or "catch" in plabel:
            p["recs"] = max(p["recs"], proj)
            stat_key = "recs"

        if stat_key and ckey not in seen_prop_keys and "1st drive" not in plabel and "first drive" not in plabel:
            seen_prop_keys.add(ckey)
            tracked_props.append({
                "team": team,
                "pid": pid,
                "player": pname,
                "pos": p["pos"],
                "market": str(meta.get("prop_label") or leg.get("market") or stat_key),
                "stat_key": stat_key,
                "line": round(active_line, 1),
                "model_proj": round(proj, 1),
            })

    # Also capture Anytime TD probs from non-prop_meta legs if present
    for leg in game_legs:
        if any(pid in hidden_ids for pid in leg.get("player_ids", [])):
            continue
        lbl = str(leg.get("label", "")).lower()
        if "anytime td" in lbl and str(leg.get("team", "")).upper() == team:
            pids = leg.get("player_ids") or []
            if pids and str(pids[0]) in players:
                p_td = _safe_float(leg.get("model_prob"), 0.25)
                players[str(pids[0])]["td_proj"] = max(players[str(pids[0])]["td_proj"], -math.log(max(0.05, 1.0 - min(0.92, p_td))))

    # Separate into QB, RBs, and Receivers (WR/TE)
    qbs = sorted([p for p in players.values() if p["pos"] == "QB"], key=lambda x: (x["pass_yds"], x["att"]), reverse=True)
    rbs = sorted([p for p in players.values() if p["pos"] == "RB"], key=lambda x: (x["rush_yds"], x["carries"], x["rec_yds"]), reverse=True)
    recs = sorted([p for p in players.values() if p["pos"] in ("WR", "TE")], key=lambda x: (x["rec_yds"], x["recs"]), reverse=True)

    # Roster fallbacks if a position is missing from candidate legs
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
            "rec_yds": 48.0 if rpos == "WR" else (34.0 if rpos == "TE" else 16.0),
            "recs": 3.8 if rpos == "WR" else (3.0 if rpos == "TE" else 2.0),
            "td_proj": 0.35,
        }
        if rpos == "QB" and not qbs:
            qbs.append(base_entry)
        elif rpos == "RB" and len(rbs) < 2:
            rbs.append(base_entry)
        elif rpos in ("WR", "TE") and len(recs) < 4:
            recs.append(base_entry)

    # Guarantee non-empty offensive depth chart
    if not qbs:
        qbs.append({"pid": f"{team}_QB1", "name": f"{team} QB1", "abbr": f"{team} QB1", "pos": "QB", "jersey": "1",
                    "pass_yds": 225.0, "pass_tds": 1.4, "comp": 21.0, "att": 33.0, "ints": 0.75, "rush_yds": 18.0, "carries": 3.5, "rec_yds": 0.0, "recs": 0.0, "td_proj": 0.15})
    while len(rbs) < 2:
        idx = len(rbs) + 1
        rbs.append({"pid": f"{team}_RB{idx}", "name": f"{team} RB{idx}", "abbr": f"{team} RB{idx}", "pos": "RB", "jersey": str(20 + idx),
                    "pass_yds": 0.0, "pass_tds": 0.0, "comp": 0.0, "att": 0.0, "ints": 0.0, "rush_yds": 58.0 if idx == 1 else 24.0,
                    "carries": 14.0 if idx == 1 else 6.0, "rec_yds": 18.0 if idx == 1 else 9.0, "recs": 2.4 if idx == 1 else 1.2, "td_proj": 0.45 if idx == 1 else 0.18})
    while len(recs) < 4:
        idx = len(recs) + 1
        pos_f = "TE" if idx == 4 else "WR"
        recs.append({"pid": f"{team}_{pos_f}{idx}", "name": f"{team} {pos_f}{idx}", "abbr": f"{team} {pos_f}{idx}", "pos": pos_f, "jersey": str(80 + idx),
                     "pass_yds": 0.0, "pass_tds": 0.0, "comp": 0.0, "att": 0.0, "ints": 0.0, "rush_yds": 0.0, "carries": 0.0,
                     "rec_yds": max(20.0, 68.0 - idx * 12.0), "recs": max(2.0, 5.2 - idx * 0.8), "td_proj": max(0.15, 0.45 - idx * 0.07)})

    qb = qbs[0]
    if qb["pass_yds"] < 80:
        qb["pass_yds"] = 220.0
    if qb["att"] < 15:
        qb["att"] = max(24.0, qb["pass_yds"] / 7.1)
    if qb["comp"] < 10:
        qb["comp"] = qb["att"] * 0.65

    # Build target weights (WRs/TEs + top 2 RBs) and carry weights (top 2 RBs + QB)
    pass_catchers = recs[:4] + rbs[:2]
    rec_weights = [max(8.0, p["rec_yds"] * 0.7 + p["recs"] * 8.5) for p in pass_catchers]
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
# 3. FULL PLAY-BY-PLAY NFL GAME SIMULATOR (CALIBRATED TO COLTEN MODEL)
# ==============================================================================
def _live_win_prob(score_diff_home: int, seconds_rem: int, base_home_spread: float) -> float:
    """Smooth in-game home win probability (0.02..0.98) blending live margin + pregame Colten edge."""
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
    if y < 50:
        return f"{away} {y}"
    return f"{home} {100 - y}"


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

    # Offensive efficiency multipliers anchored directly to Colten Model projected points
    eff = {
        away: float(np.clip(ctx["proj_away"] / 22.0, 0.68, 1.42)),
        home: float(np.clip(ctx["proj_home"] / 22.0, 0.68, 1.42)),
    }
    wx_pass_pen = 0.045 if ctx["wx_type"] in ("rain", "snow") else (0.025 if ctx["wx_type"] == "wind" else 0.0)
    wx_yd_mult = 0.92 if ctx["wx_type"] in ("rain", "snow") else (0.96 if ctx["wx_type"] == "wind" else 1.0)

    scores = {away: 0, home: 0}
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

    # Pre-seed starters into box score so 0-stat starters still appear cleanly
    for tm_ab, u in units.items():
        get_st(tm_ab, u["qb"])
        for p in u["rbs"]:
            get_st(tm_ab, p)
        for p in u["recs"]:
            get_st(tm_ab, p)

    plays: list[dict] = []
    play_id = 0

    # Away drives Left->Right (0 -> 100); Home drives Right->Left (100 -> 0)
    def to_abs(poss_tm: str, own_yd: int) -> int:
        y = int(max(0, min(100, own_yd)))
        return y if poss_tm == away else (100 - y)

    def log_play(
        qtr: int, sec_left: int, poss_tm: str, down: int, togo: int,
        start_own: int, end_own: int, ptype: str, result: str, yards: int,
        desc: str, primary: str = "", secondary: str = "",
        route: str = "", air_yds: int = 0, is_td: bool = False,
        is_turnover: bool = False, is_score: bool = False,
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
        # Snapshot lightweight stat deltas for instant JS live box score scrubbing
        plays.append({
            "id": play_id,
            "qtr": qtr,
            "clock": _fmt_clock(sec_left),
            "poss": poss_tm,
            "down": down,
            "togo": togo,
            "spot": _fmt_spot(s_abs, away, home),
            "s_abs": s_abs,
            "e_abs": e_abs,
            "fd_abs": fd_abs,
            "type": ptype,        # kickoff, pass, inc, run, sack, int, fumble, punt, fg_good, fg_miss
            "result": result,
            "yards": int(yards),
            "desc": desc,
            "p1": primary,
            "p2": secondary,
            "route": route,
            "air_yds": int(air_yds),
            "td": bool(is_td),
            "to": bool(is_turnover),
            "score": bool(is_score),
            "away_sc": scores[away],
            "home_sc": scores[home],
            "home_wp": round(home_wp * 100.0, 1),
            "box": {
                pid: [
                    v["comp"], v["att"], v["pass_yds"], v["pass_tds"], v["ints"],
                    v["carries"], v["rush_yds"], v["rush_tds"],
                    v["recs"], v["rec_yds"], v["rec_tds"],
                ]
                for pid, v in stats.items()
            },
        })

    first_rec = home if rng.random() < 0.5 else away
    second_rec = opp_of[first_rec]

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

        # End of Quarter / Half / Regulation transitions
        if sec_left <= 0:
            if qtr == 1:
                qtr = 2
                sec_left = 900
            elif qtr == 2:
                qtr = 3
                sec_left = 900
                if not second_half_started:
                    second_half_started = True
                    poss = second_rec
                    own_yd, sec_left = do_kickoff(opp_of[poss], poss, qtr, sec_left)
                    down, togo = 1, 10
            elif qtr == 3:
                qtr = 4
                sec_left = 900
            elif qtr == 4:
                if scores[away] != scores[home]:
                    break
                qtr = 5
                sec_left = 600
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
        o_eff = eff[poss]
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
                    # Field Goal Attempt
                    make_p = float(np.clip(0.985 - max(0, fg_dist - 25) * 0.011 - (0.04 if ctx["wx_type"] != "clear" else 0.0), 0.45, 0.99))
                    if rng.random() < make_p:
                        scores[poss] += 3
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
                    # Punt
                    punt_yds = int(max(30, min(62, rng.gauss(46, 6))))
                    land = own_yd + punt_yds
                    if land >= 100:
                        opp_own = 20
                        end_own = 100
                        desc = f"{poss} punts {100 - own_yd} yards into the end zone — touchback."
                    else:
                        ret = int(max(0, rng.gauss(6, 5)))
                        opp_own = max(5, min(95, (100 - land) + ret))
                        end_own = 100 - opp_own
                        desc = f"{poss} punts {punt_yds} yards, fair catch / returned to the {_fmt_spot(to_abs(opp_of[poss], opp_own), away, home)}."
                    log_play(qtr, sec_left, poss, 4, togo, own_yd, end_own, "punt", f"{punt_yds} yd punt", punt_yds,
                             desc, primary=u["punter"])
                    sec_left = max(0, sec_left - 8)
                    poss = opp_of[poss]
                    own_yd = opp_own
                    down, togo = 1, 10
                    continue

        # ---- PLAY CALLING (PASS vs RUN) ----
        base_pass_rate = 0.585 + (0.04 if o_eff > 1.05 else -0.02) - wx_pass_pen
        if down == 3 and togo >= 4:
            base_pass_rate += 0.24
        elif down == 2 and togo >= 8:
            base_pass_rate += 0.12
        elif down == 1 and togo == 10:
            base_pass_rate -= 0.06
        if score_diff <= -7 and qtr >= 3:
            base_pass_rate += 0.12
        elif score_diff >= 10 and qtr == 4:
            base_pass_rate -= 0.18
        if hurry_up:
            base_pass_rate = max(base_pass_rate, 0.84)
        if own_yd >= 95:
            base_pass_rate -= 0.08
        is_pass = rng.random() < float(np.clip(base_pass_rate, 0.25, 0.92))

        max_gain = 100 - own_yd
        runoff = rng.randint(13, 21) if hurry_up else rng.randint(28, 39)

        if is_pass:
            # 1. Check Sack (~6.3% adjusted)
            sack_p = float(np.clip(0.068 / math.sqrt(o_eff), 0.038, 0.105))
            if rng.random() < sack_p:
                loss = rng.randint(4, 10)
                new_own = max(1, own_yd - loss)
                qb_st["sacks"] += 1
                log_play(qtr, sec_left, poss, down, togo, own_yd, new_own, "sack", f"SACK -{loss} yds", -loss,
                         f"💥 {qb['abbr']} SACKED by {opp_of[poss]} pass rush for a loss of {loss} yards!",
                         primary=qb["abbr"], secondary=f"{opp_of[poss]} DL")
                own_yd = new_own
                down += 1
                togo += loss
                sec_left = max(0, sec_left - (18 if hurry_up else rng.randint(28, 36)))
                if down > 4:
                    poss = opp_of[poss]
                    own_yd = 100 - own_yd
                    down, togo = 1, 10
                continue

            # 2. Target selection weighted by Colten Model receiving projections
            qb_st["att"] += 1
            tgt = rng.choices(u["pass_catchers"], weights=u["rec_weights"], k=1)[0]
            tgt_st = get_st(poss, tgt)
            tgt_st["targets"] += 1
            route = rng.choice(["slant", "post", "out", "curl", "corner", "go", "screen"])

            # 3. Check Interception (~2.1% calibrated to QB INT projection)
            int_p = float(np.clip((qb["ints"] / max(24.0, qb["att"])) * (1.05 / o_eff), 0.010, 0.042))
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
                poss = opp_of[poss]
                own_yd = opp_own
                down, togo = 1, 10
                continue

            # 4. Completion Check
            base_comp = float(np.clip((qb["comp"] / max(18.0, qb["att"])) * (0.94 + 0.08 * o_eff) - wx_pass_pen, 0.50, 0.76))
            if own_yd >= 90:
                base_comp -= 0.09
            if rng.random() < base_comp:
                # Completed pass
                base_ypc = (qb["pass_yds"] / max(12.0, qb["comp"])) * (0.92 + 0.08 * o_eff) * wx_yd_mult
                # Right-skewed explosive pass distribution
                raw_yds = rng.expovariate(1.0 / max(5.5, base_ypc - 1.5)) + rng.uniform(-1.0, 3.0)
                if rng.random() < 0.06 * o_eff:
                    raw_yds += rng.uniform(12.0, 30.0)
                gain = int(max(1, min(max_gain, round(raw_yds))))
                air = int(max(1, min(gain, round(gain * rng.uniform(0.45, 0.85)))))

                qb_st["comp"] += 1
                qb_st["pass_yds"] += gain
                tgt_st["recs"] += 1
                tgt_st["rec_yds"] += gain
                new_own = own_yd + gain

                if new_own >= 100:
                    qb_st["pass_tds"] += 1
                    tgt_st["rec_tds"] += 1
                    xp_good = rng.random() < 0.945
                    scores[poss] += 7 if xp_good else 6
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
                        down += 1
                        togo -= gain
                    sec_left = max(0, sec_left - runoff)
            else:
                # Incomplete pass
                air = min(max_gain, rng.randint(4, 22))
                log_play(qtr, sec_left, poss, down, togo, own_yd, own_yd, "inc", "Incomplete", 0,
                         f"{qb['abbr']} pass incomplete intended for {tgt['abbr']}.",
                         primary=qb["abbr"], secondary=tgt["abbr"], route=route, air_yds=air)
                down += 1
                sec_left = max(0, sec_left - rng.randint(5, 8))
        else:
            # ---- RUN PLAY ----
            runner = rng.choices(u["rushers"], weights=u["rush_weights"], k=1)[0]
            r_st = get_st(poss, runner)
            r_st["carries"] += 1

            # Fumble check (~0.9%)
            if rng.random() < 0.009:
                f_gain = rng.randint(0, min(5, max_gain))
                f_own = min(98, own_yd + f_gain)
                log_play(qtr, sec_left, poss, down, togo, own_yd, f_own, "fumble", "FUMBLE LOST!", f_gain,
                         f"🔥 FUMBLE! {runner['abbr']} loses the football and {opp_of[poss]} recovers!",
                         primary=qb["abbr"], secondary=runner["abbr"], is_turnover=True)
                sec_left = max(0, sec_left - 10)
                poss = opp_of[poss]
                own_yd = 100 - f_own
                down, togo = 1, 10
                continue

            base_ypc = (runner["rush_yds"] / max(3.0, runner["carries"])) if runner["carries"] >= 2 else 4.3
            base_ypc = float(np.clip(base_ypc, 3.2, 6.2)) * (0.93 + 0.07 * o_eff)
            raw_r = rng.expovariate(1.0 / max(2.8, base_ypc)) + rng.uniform(-1.5, 1.2)
            if rng.random() < 0.05 * o_eff:
                raw_r += rng.uniform(10.0, 26.0)
            gain = int(max(-3, min(max_gain, round(raw_r))))
            r_st["rush_yds"] += gain
            new_own = max(1, own_yd + gain)
            lane = "scramble" if runner["pos"] == "QB" else rng.choice(["left", "middle", "right"])

            if new_own >= 100:
                r_st["rush_tds"] += 1
                xp_good = rng.random() < 0.945
                scores[poss] += 7 if xp_good else 6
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
                    down += 1
                    togo -= gain
                sec_left = max(0, sec_left - (runoff + 4))

        # Turnover on downs after failed 4th down attempt
        if down > 4:
            poss = opp_of[poss]
            own_yd = max(1, min(99, 100 - own_yd))
            down, togo = 1, 10

    return {
        "seed": seed,
        "away_score": scores[away],
        "home_score": scores[home],
        "plays": plays,
        "stats": stats,
    }


@st.cache_data(ttl=1800, max_entries=16, show_spinner=False)
def run_monte_carlo_suite(
    ctx_json: str,
    away_unit_json: str,
    home_unit_json: str,
    props_json: str,
    n_sims: int = 500,
    base_seed: int = 2026,
) -> dict:
    """Runs 500 Colten-calibrated NFL sims and caches aggregate win/spread/total/prop rates."""
    ctx = json.loads(ctx_json)
    away_unit = json.loads(away_unit_json)
    home_unit = json.loads(home_unit_json)
    tracked_props = json.loads(props_json)

    away_scores = []
    home_scores = []
    away_wins = 0
    home_wins = 0
    home_covers = 0
    overs = 0
    prop_hits = [0] * len(tracked_props)
    prop_sums = [0.0] * len(tracked_props)
    seeds_by_filter = {"any": [], "away": [], "home": [], "over": [], "under": []}

    v_spread = ctx["vegas_spread"]
    v_total = ctx["vegas_total"]

    for i in range(n_sims):
        sd = base_seed + i * 17
        res = _simulate_single_game(ctx, away_unit, home_unit, seed=sd, record_plays=False)
        a_sc = res["away_score"]
        h_sc = res["home_score"]
        away_scores.append(a_sc)
        home_scores.append(h_sc)
        if a_sc > h_sc:
            away_wins += 1
            if len(seeds_by_filter["away"]) < 25:
                seeds_by_filter["away"].append(sd)
        elif h_sc > a_sc:
            home_wins += 1
            if len(seeds_by_filter["home"]) < 25:
                seeds_by_filter["home"].append(sd)
        if len(seeds_by_filter["any"]) < 25:
            seeds_by_filter["any"].append(sd)
        if (h_sc - a_sc) > v_spread:
            home_covers += 1
        if (a_sc + h_sc) > v_total:
            overs += 1
            if len(seeds_by_filter["over"]) < 25:
                seeds_by_filter["over"].append(sd)
        elif (a_sc + h_sc) < v_total:
            if len(seeds_by_filter["under"]) < 25:
                seeds_by_filter["under"].append(sd)

        st_map = res["stats"]
        for idx, tp in enumerate(tracked_props):
            val = float((st_map.get(tp["pid"]) or {}).get(tp["stat_key"], 0.0))
            prop_sums[idx] += val
            if val > tp["line"]:
                prop_hits[idx] += 1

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
        "avg_away": round(float(np.mean(away_scores)), 1),
        "avg_home": round(float(np.mean(home_scores)), 1),
        "home_cover_pct": round(100.0 * home_covers / max(1, n_sims), 1),
        "over_pct": round(100.0 * overs / max(1, n_sims), 1),
        "seeds_by_filter": seeds_by_filter,
        "prop_summary": prop_summary,
    }


# ==============================================================================
# 4. ROTOBOT-STYLE INTERACTIVE DIGITAL FIELD & SCRUBBER COMPONENT
# ==============================================================================
_SIM_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
  body { background: #0B1220; color: #F8FAFC; overflow-x: hidden; padding: 4px 2px 10px 2px; }

  .sim-shell {
    background: linear-gradient(180deg, #0F172A 0%, #0B1220 100%);
    border: 1px solid #1E293B;
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 10px 30px rgba(0,0,0,0.45);
  }

  /* Broadcast Scorebug */
  .scorebug {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 8px;
    padding: 12px 14px 8px 14px;
    background: linear-gradient(135deg, #111827 0%, #0F172A 100%);
    border-bottom: 1px solid #1E293B;
  }
  .tm-side { display: flex; align-items: center; gap: 9px; }
  .tm-side.home { justify-content: flex-end; text-align: right; }
  .tm-logo { width: 36px; height: 36px; object-fit: contain; filter: drop-shadow(0 2px 6px rgba(0,0,0,0.6)); }
  .tm-abbr { font-size: 0.96rem; font-weight: 900; letter-spacing: 0.03em; display: flex; align-items: center; gap: 5px; }
  .tm-side.home .tm-abbr { justify-content: flex-end; }
  .tm-name { font-size: 0.72rem; color: #94A3B8; font-weight: 600; }
  .tm-score { font-size: 1.75rem; font-weight: 900; font-variant-numeric: tabular-nums; line-height: 1; padding: 0 4px; }
  .poss-dot { width: 8px; height: 8px; border-radius: 50%; background: #FACC15; box-shadow: 0 0 8px #FACC15; display: none; }
  .poss-dot.active { display: inline-block; }

  .bug-center { text-align: center; min-width: 112px; }
  .bug-clock {
    display: inline-block;
    background: #1E293B;
    border: 1px solid #334155;
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 0.76rem;
    font-weight: 800;
    color: #38BDF8;
    font-variant-numeric: tabular-nums;
  }
  .bug-down { font-size: 0.74rem; color: #E2E8F0; font-weight: 700; margin-top: 4px; }
  .bug-wx { font-size: 0.68rem; color: #94A3B8; margin-top: 2px; }

  /* Live Win Prob Bar */
  .wp-wrap { padding: 6px 14px 8px 14px; background: #0D1526; border-bottom: 1px solid #1E293B; }
  .wp-labels { display: flex; justify-content: space-between; font-size: 0.71rem; font-weight: 800; color: #CBD5E1; margin-bottom: 4px; }
  .wp-track { height: 7px; border-radius: 999px; overflow: hidden; display: flex; background: #1E293B; }
  .wp-away { height: 100%; transition: width 0.35s ease; }
  .wp-home { height: 100%; transition: width 0.35s ease; }

  /* Field Canvas Container */
  .field-wrap { position: relative; width: 100%; background: #071A12; padding: 6px 8px; }
  canvas#fieldCanvas {
    display: block;
    width: 100%;
    aspect-ratio: 900 / 440;
    border-radius: 10px;
    background: #0B3B24;
    border: 1px solid #1F4E37;
  }

  /* Current Play Banner */
  .play-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 14px;
    background: #111C2F;
    border-top: 1px solid #1E293B;
    border-bottom: 1px solid #1E293B;
    min-height: 50px;
  }
  .play-desc { font-size: 0.85rem; font-weight: 700; color: #F8FAFC; line-height: 1.35; }
  .play-pill {
    flex-shrink: 0;
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 0.72rem;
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

  /* Draggable Timeline Scrubber & Controls */
  .controls { padding: 10px 14px 12px 14px; background: #0D1526; border-bottom: 1px solid #1E293B; }
  .scrub-wrap { position: relative; padding: 6px 0 10px 0; }
  .scrub-markers { position: relative; height: 8px; margin-bottom: 2px; }
  .mk-dot {
    position: absolute;
    top: 1px;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    transform: translateX(-50%);
    pointer-events: none;
  }
  input[type="range"]#scrubber {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 7px;
    border-radius: 999px;
    background: #1E293B;
    outline: none;
    cursor: pointer;
  }
  input[type="range"]#scrubber::-webkit-slider-thumb {
    -webkit-appearance: none;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #00E676;
    border: 2px solid #0B1220;
    box-shadow: 0 0 10px rgba(0,230,118,0.7);
    cursor: grab;
  }
  .ctrl-row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; margin-top: 6px; }
  .btn-grp { display: flex; align-items: center; gap: 6px; }
  .cbtn {
    background: #1E293B;
    color: #F8FAFC;
    border: 1px solid #334155;
    border-radius: 9px;
    padding: 6px 11px;
    font-size: 0.78rem;
    font-weight: 800;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .cbtn:hover { background: #334155; }
  .cbtn.primary { background: #00E676; color: #052E16; border-color: #00E676; }
  .cbtn.active { background: #38BDF8; color: #082F49; border-color: #38BDF8; }
  .play-counter { font-size: 0.74rem; color: #94A3B8; font-weight: 700; font-variant-numeric: tabular-nums; }

  /* Tabs: Play-by-Play & Live Box Score */
  .sub-tabs { display: flex; border-bottom: 1px solid #1E293B; background: #0F172A; }
  .stab {
    flex: 1;
    padding: 9px;
    text-align: center;
    font-size: 0.80rem;
    font-weight: 800;
    color: #94A3B8;
    cursor: pointer;
    border-bottom: 2px solid transparent;
  }
  .stab.active { color: #00E676; border-bottom-color: #00E676; background: rgba(0,230,118,0.06); }

  .panel { display: none; max-height: 295px; overflow-y: auto; padding: 8px 10px; background: #0B1220; }
  .panel.active { display: block; }

  /* Play-by-Play List */
  .pbp-item {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    padding: 7px 8px;
    border-radius: 8px;
    border-bottom: 1px solid rgba(30,41,59,0.6);
    cursor: pointer;
    font-size: 0.79rem;
  }
  .pbp-item:hover { background: rgba(56,189,248,0.08); }
  .pbp-item.curr { background: rgba(0,230,118,0.13); border: 1px solid rgba(0,230,118,0.4); }
  .pbp-time { flex-shrink: 0; width: 62px; font-size: 0.71rem; font-weight: 800; color: #38BDF8; font-variant-numeric: tabular-nums; }
  .pbp-txt { color: #E2E8F0; line-height: 1.35; flex: 1; }
  .pbp-sc { flex-shrink: 0; font-size: 0.71rem; font-weight: 800; color: #94A3B8; font-variant-numeric: tabular-nums; }

  /* Box Score Tables */
  .box-grid { display: grid; grid-template-columns: 1fr; gap: 10px; }
  @media (min-width: 680px) { .box-grid { grid-template-columns: 1fr 1fr; } }
  .box-card { background: #0F172A; border: 1px solid #1E293B; border-radius: 10px; padding: 8px 10px; }
  .box-hdr { font-size: 0.80rem; font-weight: 900; margin-bottom: 6px; display: flex; justify-content: space-between; }
  .box-sec { font-size: 0.68rem; font-weight: 800; color: #94A3B8; text-transform: uppercase; margin: 6px 0 3px 0; }
  table.btbl { width: 100%; border-collapse: collapse; font-size: 0.74rem; }
  table.btbl th { text-align: right; color: #64748B; font-weight: 700; padding: 2px 4px; border-bottom: 1px solid #1E293B; }
  table.btbl th:first-child, table.btbl td:first-child { text-align: left; }
  table.btbl td { text-align: right; padding: 3px 4px; color: #E2E8F0; font-variant-numeric: tabular-nums; }
</style>
</head>
<body>
<div class="sim-shell">
  <!-- SCOREBUG -->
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
      <div id="bugClock" class="bug-clock">Q1 • 15:00</div>
      <div id="bugDown" class="bug-down">KICKOFF</div>
      <div id="bugWx" class="bug-wx">Sim #1 of 500</div>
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

  <!-- LIVE WIN PROBABILITY -->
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

  <!-- ANIMATED DIGITAL FIELD -->
  <div class="field-wrap">
    <canvas id="fieldCanvas"></canvas>
  </div>

  <!-- CURRENT PLAY CALLOUT -->
  <div class="play-banner">
    <div id="playDesc" class="play-desc">Press Play or drag the timeline below to watch every snap.</div>
    <div id="playPill" class="play-pill">READY</div>
  </div>

  <!-- DRAGGABLE TIMELINE & PLAYBACK CONTROLS -->
  <div class="controls">
    <div class="scrub-wrap">
      <div id="scrubMarkers" class="scrub-markers"></div>
      <input type="range" id="scrubber" min="0" max="1" value="0" step="1" />
    </div>
    <div class="ctrl-row">
      <div class="btn-grp">
        <button class="cbtn" id="btnPrev" title="Previous Play">⏮</button>
        <button class="cbtn primary" id="btnPlay">▶ Play</button>
        <button class="cbtn" id="btnNext" title="Next Play">⏭</button>
        <button class="cbtn" id="btnEnd" title="Jump to Final">⚡ Final</button>
      </div>
      <div class="btn-grp">
        <button class="cbtn active" data-spd="1">1x</button>
        <button class="cbtn" data-spd="2">2x</button>
        <button class="cbtn" data-spd="4">4x</button>
      </div>
      <div id="playCounter" class="play-counter">Play 1 / 1</div>
    </div>
  </div>

  <!-- LIVE PLAY-BY-PLAY & BOX SCORE -->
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

// DOM refs
const canvas = document.getElementById("fieldCanvas");
const ctx = canvas.getContext("2d");
const scrubber = document.getElementById("scrubber");
const btnPlay = document.getElementById("btnPlay");
const btnPrev = document.getElementById("btnPrev");
const btnNext = document.getElementById("btnNext");
const btnEnd = document.getElementById("btnEnd");
const pbpPanel = document.getElementById("panel-pbp");
const boxPanel = document.getElementById("panel-box");

// Populate static team UI
document.getElementById("awayLogo").src = AWAY.logo;
document.getElementById("homeLogo").src = HOME.logo;
document.getElementById("awayAbbr").textContent = AWAY.abbr;
document.getElementById("homeAbbr").textContent = HOME.abbr;
document.getElementById("awayName").textContent = AWAY.name;
document.getElementById("homeName").textContent = HOME.name;
document.getElementById("wpAwayBar").style.background = AWAY.color1;
document.getElementById("wpHomeBar").style.background = HOME.color1;
document.getElementById("bugWx").textContent = SIM.sim_label + " • " + SIM.wx_label;

// Preload logos for endzone watermarks
const awayImg = new Image(); awayImg.crossOrigin = "anonymous"; awayImg.src = AWAY.logo;
const homeImg = new Image(); homeImg.crossOrigin = "anonymous"; homeImg.src = HOME.logo;

// Scrubber setup + TD/FG/TO markers
scrubber.max = Math.max(0, PLAYS.length - 1);
const mkHost = document.getElementById("scrubMarkers");
PLAYS.forEach((pl, idx) => {
  if (pl.td || pl.to || pl.type === "fg_good") {
    const dot = document.createElement("div");
    dot.className = "mk-dot";
    dot.style.left = (PLAYS.length > 1 ? (idx / (PLAYS.length - 1)) * 100 : 0) + "%";
    dot.style.background = pl.td ? "#00E676" : (pl.to ? "#F87171" : "#FACC15");
    mkHost.appendChild(dot);
  }
});

// Build Play-by-Play DOM once
const pbpNodes = [];
PLAYS.forEach((pl, idx) => {
  const row = document.createElement("div");
  row.className = "pbp-item";
  const qStr = pl.qtr <= 4 ? ("Q" + pl.qtr) : "OT";
  row.innerHTML = `<div class="pbp-time">${qStr} ${pl.clock}</div><div class="pbp-txt">${pl.desc}</div><div class="pbp-sc">${AWAY.abbr} ${pl.away_sc}-${pl.home_sc} ${HOME.abbr}</div>`;
  row.onclick = () => { jumpToPlay(idx, false); };
  pbpPanel.appendChild(row);
  pbpNodes.push(row);
});

// Tabs
document.querySelectorAll(".stab").forEach(tab => {
  tab.onclick = () => {
    document.querySelectorAll(".stab").forEach(t => t.classList.remove("active"));
    document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
    tab.classList.add("active");
    document.getElementById("panel-" + tab.dataset.tab).classList.add("active");
  };
});

// Weather particles (rain / snow / wind)
const wxParts = Array.from({length: 55}, () => ({
  x: Math.random() * 900,
  y: Math.random() * 440,
  spd: 2.5 + Math.random() * 4.5,
  sz: 1.5 + Math.random() * 2.5
}));

// Playback state
let curIdx = 0;
let playT = 0.0;       // 0..1 progress inside current play
let isPlaying = true;
let speedMult = 1;
let lastTs = performance.now();

// Field geometry (logical 900 x 440)
const W = 900, H = 440;
const PAD_X = 24, PAD_Y = 22;
const FW = W - PAD_X * 2;   // 852 -> 120 yards => 7.1 px/yd
const FH = H - PAD_Y * 2;   // 396
function ydToX(absYd) { return PAD_X + ((absYd + 10) / 120) * FW; }
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function lerp(a, b, t) { return a + (b - a) * t; }
function easeOut(t) { return 1 - Math.pow(1 - clamp(t, 0, 1), 3); }

function resizeCanvas() {
  const rect = canvas.getBoundingClientRect();
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.max(300, Math.round(rect.width * dpr));
  canvas.height = Math.max(146, Math.round(rect.height * dpr));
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
  const isFinal = (idx === PLAYS.length - 1 && playT >= 0.95);
  document.getElementById("awayScore").textContent = pl.away_sc;
  document.getElementById("homeScore").textContent = pl.home_sc;
  const qStr = pl.qtr <= 4 ? ("Q" + pl.qtr) : "OT";
  document.getElementById("bugClock").textContent = isFinal ? "FINAL" : `${qStr} • ${pl.clock}`;
  document.getElementById("bugDown").textContent = pl.type === "kickoff"
    ? "KICKOFF"
    : `${ordDown(pl.down)} & ${pl.togo} • ${pl.spot}`;
  document.getElementById("awayPoss").classList.toggle("active", pl.poss === AWAY.abbr);
  document.getElementById("homePoss").classList.toggle("active", pl.poss === HOME.abbr);

  const hWp = clamp(pl.home_wp, 1, 99);
  const aWp = (100 - hWp).toFixed(1);
  document.getElementById("wpAwayTxt").textContent = `${AWAY.abbr} ${aWp}%`;
  document.getElementById("wpHomeTxt").textContent = `${HOME.abbr} ${hWp.toFixed(1)}%`;
  document.getElementById("wpAwayBar").style.width = `${aWp}%`;
  document.getElementById("wpHomeBar").style.width = `${hWp}%`;

  document.getElementById("playDesc").textContent = pl.desc;
  const pill = document.getElementById("playPill");
  pill.textContent = pl.result;
  pill.className = "play-pill" + (pl.td ? " td" : (pl.to || pl.type === "sack" ? " to" : (pl.type === "fg_good" ? " fg" : "")));

  scrubber.value = idx;
  document.getElementById("playCounter").textContent = `Play ${idx + 1} / ${PLAYS.length}`;

  pbpNodes.forEach((n, i) => n.classList.toggle("curr", i === idx));
  if (pbpNodes[idx]) {
    pbpNodes[idx].scrollIntoView({ block: "nearest", behavior: "smooth" });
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

scrubber.addEventListener("input", () => {
  jumpToPlay(parseInt(scrubber.value, 10), false);
});
btnPlay.onclick = () => {
  if (curIdx >= PLAYS.length - 1 && playT >= 0.99) { curIdx = 0; playT = 0; }
  isPlaying = !isPlaying;
  btnPlay.textContent = isPlaying ? "⏸ Pause" : "▶ Play";
};
btnPrev.onclick = () => jumpToPlay(curIdx - 1, false);
btnNext.onclick = () => jumpToPlay(curIdx + 1, false);
btnEnd.onclick = () => { curIdx = Math.max(0, PLAYS.length - 1); playT = 0.99; isPlaying = false; btnPlay.textContent = "▶ Play"; syncUI(curIdx); };

document.querySelectorAll("[data-spd]").forEach(b => {
  b.onclick = () => {
    speedMult = parseFloat(b.dataset.spd);
    document.querySelectorAll("[data-spd]").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
  };
});

// ---- CANVAS DRAWING HELPERS ----
function drawField(pl, t) {
  // Grass stripes
  for (let y = 0; y < 100; y += 5) {
    const x1 = ydToX(y), x2 = ydToX(y + 5);
    ctx.fillStyle = (y / 5) % 2 === 0 ? "#0D472A" : "#0B3D24";
    ctx.fillRect(x1, PAD_Y, x2 - x1, FH);
  }

  // Left Endzone (Away) & Right Endzone (Home)
  const ezW = ydToX(0) - ydToX(-10);
  ctx.fillStyle = AWAY.color1;
  ctx.globalAlpha = (pl && pl.td && pl.poss === HOME.abbr) ? (0.75 + 0.25 * Math.sin(t * 25)) : 0.85;
  ctx.fillRect(ydToX(-10), PAD_Y, ezW, FH);

  ctx.fillStyle = HOME.color1;
  ctx.globalAlpha = (pl && pl.td && pl.poss === AWAY.abbr) ? (0.75 + 0.25 * Math.sin(t * 25)) : 0.85;
  ctx.fillRect(ydToX(100), PAD_Y, ezW, FH);
  ctx.globalAlpha = 1;

  // Watermark endzone logos
  if (awayImg.complete && awayImg.naturalWidth) {
    ctx.save(); ctx.globalAlpha = 0.28;
    ctx.drawImage(awayImg, ydToX(-10) + ezW/2 - 26, PAD_Y + FH/2 - 26, 52, 52);
    ctx.restore();
  }
  if (homeImg.complete && homeImg.naturalWidth) {
    ctx.save(); ctx.globalAlpha = 0.28;
    ctx.drawImage(homeImg, ydToX(100) + ezW/2 - 26, PAD_Y + FH/2 - 26, 52, 52);
    ctx.restore();
  }

  // Endzone rotated team names
  ctx.save();
  ctx.fillStyle = "rgba(255,255,255,0.82)";
  ctx.font = "900 18px sans-serif";
  ctx.textAlign = "center";
  ctx.translate(ydToX(-5), PAD_Y + FH / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText(AWAY.name.toUpperCase(), 0, 6);
  ctx.restore();

  ctx.save();
  ctx.fillStyle = "rgba(255,255,255,0.82)";
  ctx.font = "900 18px sans-serif";
  ctx.textAlign = "center";
  ctx.translate(ydToX(105), PAD_Y + FH / 2);
  ctx.rotate(Math.PI / 2);
  ctx.fillText(HOME.name.toUpperCase(), 0, 6);
  ctx.restore();

  // Outer field border
  ctx.strokeStyle = "rgba(255,255,255,0.65)";
  ctx.lineWidth = 2;
  ctx.strokeRect(ydToX(-10), PAD_Y, ydToX(110) - ydToX(-10), FH);

  // Yard lines & hash marks
  for (let y = 0; y <= 100; y += 5) {
    const x = ydToX(y);
    ctx.strokeStyle = (y === 0 || y === 100) ? "#FFFFFF" : "rgba(255,255,255,0.28)";
    ctx.lineWidth = (y === 0 || y === 100 || y === 50) ? 2.2 : 1;
    ctx.beginPath(); ctx.moveTo(x, PAD_Y); ctx.lineTo(x, PAD_Y + FH); ctx.stroke();

    if (y > 0 && y < 100 && y % 10 === 0) {
      const disp = y <= 50 ? y : 100 - y;
      ctx.fillStyle = "rgba(255,255,255,0.34)";
      ctx.font = "800 16px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText(String(disp), x, PAD_Y + 34);
      ctx.fillText(String(disp), x, PAD_Y + FH - 20);
    }
  }
  // Hash marks
  ctx.strokeStyle = "rgba(255,255,255,0.22)";
  ctx.lineWidth = 1;
  for (let y = 1; y < 100; y++) {
    const x = ydToX(y);
    ctx.beginPath();
    ctx.moveTo(x, PAD_Y + FH * 0.36); ctx.lineTo(x, PAD_Y + FH * 0.36 + 5);
    ctx.moveTo(x, PAD_Y + FH * 0.64 - 5); ctx.lineTo(x, PAD_Y + FH * 0.64);
    ctx.stroke();
  }

  // Midfield Colten Shield watermark
  ctx.save();
  ctx.beginPath();
  ctx.arc(ydToX(50), PAD_Y + FH / 2, 28, 0, Math.PI * 2);
  ctx.fillStyle = "rgba(15,23,42,0.52)";
  ctx.fill();
  ctx.strokeStyle = "rgba(0,230,118,0.45)";
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.fillStyle = "rgba(255,255,255,0.72)";
  ctx.font = "900 10px sans-serif";
  ctx.textAlign = "center";
  ctx.fillText("COLTEN", ydToX(50), PAD_Y + FH / 2 - 1);
  ctx.fillStyle = "#00E676";
  ctx.fillText("SIM", ydToX(50), PAD_Y + FH / 2 + 11);
  ctx.restore();

  // Yellow Goalposts
  ctx.strokeStyle = "#FACC15";
  ctx.lineWidth = 3;
  [ydToX(-10) + 3, ydToX(110) - 3].forEach(gx => {
    ctx.beginPath();
    ctx.moveTo(gx, PAD_Y + FH/2 - 22);
    ctx.lineTo(gx, PAD_Y + FH/2 + 22);
    ctx.stroke();
  });
}

function drawPlayerDot(x, y, fill, stroke, label = "", highlight = false, radius = 8) {
  if (highlight) {
    ctx.save();
    ctx.beginPath();
    ctx.arc(x, y, radius + 5, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(250,204,21,0.85)";
    ctx.lineWidth = 2.2;
    ctx.stroke();
    ctx.restore();
  }
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, Math.PI * 2);
  ctx.fillStyle = fill;
  ctx.fill();
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 2;
  ctx.stroke();

  if (label) {
    ctx.font = "800 10.5px sans-serif";
    const tw = ctx.measureText(label).width;
    const bx = x - tw / 2 - 5;
    const by = y - radius - 20;
    ctx.fillStyle = "rgba(11,18,32,0.86)";
    ctx.beginPath();
    ctx.roundRect(bx, by, tw + 10, 15, 5);
    ctx.fill();
    ctx.strokeStyle = highlight ? "#FACC15" : "rgba(148,163,184,0.4)";
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.fillStyle = "#F8FAFC";
    ctx.textAlign = "center";
    ctx.fillText(label, x, by + 11);
  }
}

function drawFootball(x, y, lift = 0, angle = 0) {
  // Ground shadow
  if (lift > 1) {
    ctx.save();
    ctx.fillStyle = "rgba(0,0,0,0.35)";
    ctx.beginPath();
    ctx.ellipse(x, y + 6, 7, 3.5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }
  const sc = 1 + lift * 0.015;
  ctx.save();
  ctx.translate(x, y - lift);
  ctx.rotate(angle);
  ctx.scale(sc, sc);
  ctx.fillStyle = "#9A4A1C";
  ctx.strokeStyle = "#FDE68A";
  ctx.lineWidth = 1.3;
  ctx.beginPath();
  ctx.ellipse(0, 0, 8, 4.8, 0, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  // Laces
  ctx.strokeStyle = "#FFFFFF";
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  ctx.moveTo(-3, 0); ctx.lineTo(3, 0);
  ctx.moveTo(-1.5, -1.8); ctx.lineTo(-1.5, 1.8);
  ctx.moveTo(1.5, -1.8); ctx.lineTo(1.5, 1.8);
  ctx.stroke();
  ctx.restore();
}

function drawCallout(x, y, text, bg = "#00E676", fg = "#052E16") {
  ctx.save();
  ctx.font = "900 13px sans-serif";
  const tw = ctx.measureText(text).width;
  const cx = clamp(x, PAD_X + tw/2 + 20, W - PAD_X - tw/2 - 20);
  const cy = clamp(y, PAD_Y + 34, H - PAD_Y - 24);
  ctx.fillStyle = bg;
  ctx.beginPath();
  ctx.roundRect(cx - tw/2 - 10, cy - 13, tw + 20, 24, 999);
  ctx.fill();
  ctx.fillStyle = fg;
  ctx.textAlign = "center";
  ctx.fillText(text, cx, cy + 4);
  ctx.restore();
}

function drawWeather() {
  if (SIM.wx_type === "clear") return;
  ctx.save();
  wxParts.forEach(p => {
    if (SIM.wx_type === "rain") {
      p.x += 2.2; p.y += p.spd * 2.1;
      if (p.y > H) { p.y = 0; p.x = Math.random() * W; }
      if (p.x > W) p.x = 0;
      ctx.strokeStyle = "rgba(125,211,252,0.42)";
      ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + 5, p.y + 11); ctx.stroke();
    } else if (SIM.wx_type === "snow") {
      p.x += Math.sin(p.y * 0.03) * 0.9 + 0.6; p.y += p.spd * 0.55;
      if (p.y > H) { p.y = 0; p.x = Math.random() * W; }
      ctx.fillStyle = "rgba(255,255,255,0.68)";
      ctx.beginPath(); ctx.arc(p.x, p.y, p.sz, 0, Math.PI * 2); ctx.fill();
    } else if (SIM.wx_type === "wind") {
      p.x += p.spd * 2.0;
      if (p.x > W) { p.x = 0; p.y = Math.random() * H; }
      ctx.strokeStyle = "rgba(203,213,225,0.18)";
      ctx.lineWidth = 1.2;
      ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(p.x + 28, p.y); ctx.stroke();
    }
  });
  ctx.restore();
}

function drawPlay(pl, t) {
  const dir = (pl.poss === AWAY.abbr) ? 1 : -1;
  const offTm = (pl.poss === AWAY.abbr) ? AWAY : HOME;
  const defTm = (pl.poss === AWAY.abbr) ? HOME : AWAY;

  const sX = ydToX(pl.s_abs);
  const eX = ydToX(pl.e_abs);
  const fdX = ydToX(pl.fd_abs);
  const midY = PAD_Y + FH / 2;

  // Screen shake on sacks
  ctx.save();
  if (pl.type === "sack" && t > 0.45 && t < 0.72) {
    const mag = (1 - (t - 0.45) / 0.27) * 5;
    ctx.translate((Math.random() - 0.5) * mag, (Math.random() - 0.5) * mag);
  }

  drawField(pl, t);

  // Scrimmage (blue) & 1st Down (gold) lines for scrimmage plays
  if (pl.type !== "kickoff") {
    ctx.strokeStyle = "#38BDF8";
    ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.moveTo(sX, PAD_Y); ctx.lineTo(sX, PAD_Y + FH); ctx.stroke();

    if (pl.type !== "punt" && pl.type !== "fg_good" && pl.type !== "fg_miss") {
      ctx.strokeStyle = "#FACC15";
      ctx.lineWidth = 2.8;
      ctx.beginPath(); ctx.moveTo(fdX, PAD_Y); ctx.lineTo(fdX, PAD_Y + FH); ctx.stroke();
    }
  }

  // ---- KICKOFF / PUNT / FIELD GOAL ANIMATIONS ----
  if (pl.type === "kickoff" || pl.type === "punt") {
    const kX = (pl.type === "kickoff") ? ydToX(pl.poss === AWAY.abbr ? 65 : 35) : sX - dir * 24;
    const landX = (pl.type === "kickoff") ? ydToX(pl.poss === AWAY.abbr ? 6 : 94) : eX;
    const flightT = clamp(t / 0.58, 0, 1);
    const retT = clamp((t - 0.58) / 0.38, 0, 1);

    // Dotted kick trajectory
    ctx.save(); ctx.setLineDash([5, 5]); ctx.strokeStyle = "rgba(250,204,21,0.55)"; ctx.lineWidth = 2;
    ctx.beginPath(); ctx.moveTo(kX, midY); ctx.quadraticCurveTo((kX + landX)/2, midY - 80, landX, midY); ctx.stroke();
    ctx.restore();

    drawPlayerDot(kX, midY, defTm.color1, "#FFF", pl.p1, false, 7);
    const rx = (pl.type === "kickoff") ? lerp(landX, eX, easeOut(retT)) : eX;
    drawPlayerDot(rx, midY, offTm.color1, "#FFF", pl.p2 || pl.poss, true, 8);

    if (t < 0.58) {
      const bx = lerp(kX, landX, flightT);
      const lift = Math.sin(flightT * Math.PI) * 58;
      drawFootball(bx, midY, lift, flightT * 8);
    } else {
      drawFootball(rx + dir * 6, midY);
      if (t > 0.72) drawCallout(rx, midY - 34, pl.result, "#38BDF8", "#082F49");
    }
  }
  else if (pl.type === "fg_good" || pl.type === "fg_miss") {
    const kickX = sX - dir * 32;
    const goalX = (dir === 1) ? ydToX(110) : ydToX(-10);
    const endY = pl.type === "fg_good" ? midY : (midY + (pl.id % 2 === 0 ? -44 : 44));
    const kt = clamp((t - 0.15) / 0.65, 0, 1);
    drawPlayerDot(kickX - dir * 10, midY + 14, offTm.color1, "#FFF", pl.p1, true, 8);
    // Blocking line
    for (let i = -3; i <= 3; i++) drawPlayerDot(sX - dir * 6, midY + i * 16, offTm.color1, "#FFF", "", false, 6);
    const bx = lerp(kickX, goalX, kt);
    const by = lerp(midY, endY, kt);
    drawFootball(bx, by, Math.sin(kt * Math.PI) * 65, kt * 10);
    if (t > 0.78) {
      drawCallout(goalX - dir * 60, midY - 34, pl.result, pl.type === "fg_good" ? "#00E676" : "#F87171", "#0B1220");
    }
  }
  else {
    // ---- STANDARD SCRIMMAGE FORMATION (OL/DL + SKILL PLAYERS) ----
    const qbBaseX = sX - dir * 28;
    const dropT = clamp(t / 0.25, 0, 1);
    const qbX = (pl.type === "run") ? (sX - dir * 24) : lerp(sX - dir * 18, qbBaseX - dir * 16, dropT);
    const qbY = midY;

    // 5 Offensive Linemen & 4 Defensive Linemen battling at LOS
    const trenchPush = Math.sin(t * 16) * 2.5;
    for (let i = -2; i <= 2; i++) {
      drawPlayerDot(sX - dir * (7 - trenchPush), midY + i * 17, offTm.color1, "#E2E8F0", "", false, 6.2);
    }
    for (let i = -1.5; i <= 1.5; i += 1) {
      const blitz = (pl.type === "sack" && i === 1.5);
      const dx = blitz ? lerp(sX + dir * 9, qbX, easeOut(clamp((t - 0.14) / 0.36, 0, 1))) : (sX + dir * (10 + trenchPush));
      const dy = blitz ? lerp(midY + i * 24, qbY, easeOut(clamp((t - 0.14) / 0.36, 0, 1))) : (midY + i * 22);
      drawPlayerDot(dx, dy, defTm.color1, "#E2E8F0", blitz ? pl.p2 : "", blitz, blitz ? 8 : 6.2);
    }

    // Background defenders (LBs + Safeties)
    const lbX = clamp(sX + dir * 34, PAD_X + 20, W - PAD_X - 20);
    const sfX = clamp(sX + dir * 92, PAD_X + 20, W - PAD_X - 20);
    [-64, 64].forEach(oy => drawPlayerDot(lbX, midY + oy, defTm.color1, "#CBD5E1", "", false, 6));
    [-95, 95].forEach(oy => drawPlayerDot(sfX, midY + oy, defTm.color1, "#CBD5E1", "", false, 6));

    // ---- PASS / INCOMPLETE / INTERCEPTION ----
    if (pl.type === "pass" || pl.type === "inc" || pl.type === "int") {
      const laneSign = (pl.id % 2 === 0) ? -1 : 1;
      const startY = midY + laneSign * (pl.route === "screen" ? 55 : 108);
      const airDist = Math.max(4, pl.air_yds || Math.abs(pl.yards) || 10);
      const catchAbs = clamp(pl.s_abs + dir * airDist, 1, 99);
      const catchX = ydToX(catchAbs);
      const catchY = midY + laneSign * (pl.route === "slant" || pl.route === "post" ? 28 : 88);

      // Decoy receiver on opposite side
      const decT = clamp(t / 0.75, 0, 1);
      drawPlayerDot(lerp(sX - dir * 5, clamp(sX + dir * 70, PAD_X+30, W-PAD_X-30), decT), midY - laneSign * 110, offTm.color1, "#FFF", "", false, 6.5);

      // Primary receiver route & YAC path
      const routeT = clamp(t / 0.58, 0, 1);
      const yacT = clamp((t - 0.58) / 0.34, 0, 1);
      let wrX = lerp(sX - dir * 6, catchX, easeOut(routeT));
      let wrY = lerp(startY, catchY, easeOut(routeT));
      if (pl.type === "pass" && t > 0.58) {
        wrX = lerp(catchX, eX, easeOut(yacT));
        wrY = lerp(catchY, midY + laneSign * 42, easeOut(yacT));
      }

      // Dashed route trail
      ctx.save();
      ctx.setLineDash([5, 4]);
      ctx.strokeStyle = "rgba(56,189,248,0.65)";
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.moveTo(sX - dir * 6, startY);
      ctx.lineTo(catchX, catchY);
      if (pl.type === "pass") ctx.lineTo(eX, midY + laneSign * 42);
      ctx.stroke();
      ctx.restore();

      // Covering DB
      let dbX = wrX + dir * 16;
      let dbY = wrY - laneSign * 12;
      if (pl.type === "int") {
        if (t <= 0.58) {
          dbX = lerp(catchX + dir * 32, catchX, easeOut(routeT));
          dbY = lerp(catchY - laneSign * 22, catchY, easeOut(routeT));
        } else {
          dbX = lerp(catchX, eX, easeOut(yacT));
          dbY = lerp(catchY, midY, easeOut(yacT));
          // INT return line
          ctx.save(); ctx.strokeStyle = "#F87171"; ctx.lineWidth = 3;
          ctx.beginPath(); ctx.moveTo(catchX, catchY); ctx.lineTo(dbX, dbY); ctx.stroke();
          ctx.restore();
        }
      }

      drawPlayerDot(qbX, qbY, offTm.color1, "#FFF", pl.p1, t < 0.40, 8.5);
      drawPlayerDot(wrX, wrY, offTm.color1, "#FFF", pl.p2, pl.type === "pass" && t >= 0.55, 8.5);
      drawPlayerDot(dbX, dbY, defTm.color1, "#FFF", pl.type === "int" ? pl.p2 : "", pl.type === "int" && t >= 0.55, 7.5);

      // Football flight
      if (t < 0.14) {
        drawFootball(lerp(sX - dir * 6, qbX, t / 0.14), midY);
      } else if (t < 0.34) {
        drawFootball(qbX + dir * 6, qbY);
      } else if (t < 0.58) {
        const ft = (t - 0.34) / 0.24;
        const bx = lerp(qbX, catchX, ft);
        const by = lerp(qbY, catchY, ft);
        const lift = Math.sin(ft * Math.PI) * Math.min(48, 16 + airDist * 1.1);
        // Pass flight glow line
        ctx.save(); ctx.strokeStyle = "rgba(250,204,21,0.5)"; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.moveTo(qbX, qbY); ctx.lineTo(bx, by - lift * 0.4); ctx.stroke();
        ctx.restore();
        drawFootball(bx, by, lift, Math.atan2(catchY - qbY, catchX - qbX));
      } else {
        if (pl.type === "pass") {
          drawFootball(wrX + dir * 7, wrY);
          // Catch burst ring
          if (t < 0.72) {
            const rt = (t - 0.58) / 0.14;
            ctx.beginPath(); ctx.arc(catchX, catchY, 10 + rt * 22, 0, Math.PI * 2);
            ctx.strokeStyle = `rgba(0,230,118,${1 - rt})`; ctx.lineWidth = 3; ctx.stroke();
          }
          if (t > 0.78) drawCallout(wrX, wrY - 32, pl.result, pl.td ? "#00E676" : "#38BDF8", "#052E16");
        } else if (pl.type === "inc") {
          drawFootball(catchX + dir * 10, catchY + 12);
          drawCallout(catchX, catchY - 28, "INCOMPLETE", "#64748B", "#F8FAFC");
        } else if (pl.type === "int") {
          drawFootball(dbX - dir * 7, dbY);
          if (t < 0.76) {
            const rt = (t - 0.58) / 0.18;
            ctx.beginPath(); ctx.arc(catchX, catchY, 12 + rt * 32, 0, Math.PI * 2);
            ctx.strokeStyle = `rgba(248,113,113,${1 - rt})`; ctx.lineWidth = 4; ctx.stroke();
          }
          drawCallout(dbX, dbY - 32, "🚨 INTERCEPTED!", "#F87171", "#FFFFFF");
        }
      }
    }
    // ---- RUN / SCRAMBLE / FUMBLE ----
    else if (pl.type === "run" || pl.type === "fumble") {
      const laneOff = pl.route === "left" ? -68 : (pl.route === "right" ? 68 : (pl.route === "scramble" ? -42 : 12));
      const rbStartX = pl.route === "scramble" ? qbX : (sX - dir * 42);
      const rbStartY = pl.route === "scramble" ? midY : (midY + 18);
      const runT = clamp((t - 0.18) / 0.68, 0, 1);
      const rx = lerp(rbStartX, eX, easeOut(runT));
      const ry = lerp(rbStartY, midY + laneOff * Math.sin(runT * Math.PI * 0.75), easeOut(runT));

      // Animated rush trail
      ctx.save();
      ctx.strokeStyle = pl.type === "fumble" ? "#F59E0B" : "#00E676";
      ctx.lineWidth = 3.2;
      ctx.beginPath();
      ctx.moveTo(rbStartX, rbStartY);
      ctx.quadraticCurveTo((rbStartX + rx)/2, midY + laneOff, rx, ry);
      ctx.stroke();
      ctx.restore();

      if (pl.route !== "scramble") {
        drawPlayerDot(qbX, qbY, offTm.color1, "#FFF", pl.p1, t < 0.22, 7.5);
      }
      drawPlayerDot(rx, ry, offTm.color1, "#FFF", pl.p2, true, 8.8);
      drawFootball(rx + dir * 7, ry);

      if (t > 0.78) {
        drawCallout(rx, ry - 32, pl.result, pl.td ? "#00E676" : (pl.type === "fumble" ? "#F87171" : "#38BDF8"), "#052E16");
      }
    }
    // ---- SACK ----
    else if (pl.type === "sack") {
      const skX = t < 0.50 ? qbX : lerp(qbX, eX, easeOut(clamp((t - 0.50) / 0.30, 0, 1)));
      drawPlayerDot(skX, qbY, offTm.color1, "#FFF", pl.p1, true, 8.8);
      drawFootball(skX + dir * 5, qbY);
      if (t >= 0.48) {
        const rt = clamp((t - 0.48) / 0.28, 0, 1);
        ctx.beginPath(); ctx.arc(skX, qbY, 10 + rt * 34, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(248,113,113,${1 - rt})`; ctx.lineWidth = 4; ctx.stroke();
        drawCallout(skX, qbY - 34, "💥 " + pl.result, "#F87171", "#FFFFFF");
      }
    }
  }

  // ---- TOUCHDOWN CELEBRATION FIREWORKS ----
  if (pl.td && t > 0.70) {
    const ct = (t - 0.70) / 0.30;
    const ezCenter = (pl.poss === AWAY.abbr) ? ydToX(105) : ydToX(-5);
    for (let i = 0; i < 24; i++) {
      const ang = (i / 24) * Math.PI * 2 + ct * 2;
      const rad = 18 + ct * 88 * (0.5 + (i % 3) * 0.25);
      ctx.fillStyle = i % 2 === 0 ? "#00E676" : (i % 3 === 0 ? "#FACC15" : "#FFFFFF");
      ctx.globalAlpha = Math.max(0, 1 - ct * 0.85);
      ctx.beginPath();
      ctx.arc(ezCenter + Math.cos(ang) * rad * 0.5, midY + Math.sin(ang) * rad, 3.2, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    // Bold broadcast TD overlay banner
    ctx.fillStyle = "rgba(11,18,32,0.88)";
    ctx.beginPath(); ctx.roundRect(W/2 - 145, PAD_Y + 14, 290, 42, 12); ctx.fill();
    ctx.strokeStyle = "#00E676"; ctx.lineWidth = 2.2; ctx.stroke();
    ctx.fillStyle = "#00E676"; ctx.font = "900 18px sans-serif"; ctx.textAlign = "center";
    ctx.fillText(`🎉 TOUCHDOWN ${offTm.name.toUpperCase()}!`, W/2, PAD_Y + 41);
  }

  drawWeather();
  ctx.restore();
}

function tick(now) {
  const dt = Math.min(0.08, (now - lastTs) / 1000);
  lastTs = now;

  if (PLAYS.length) {
    if (isPlaying) {
      const dur = (PLAYS[curIdx].td || PLAYS[curIdx].to) ? 2.45 : 1.75;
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
    } else if (playT < 0.92) {
      // Smoothly finish the currently scrubbed play's animation even when paused
      playT = Math.min(0.95, playT + dt * 0.85);
    }

    ctx.setTransform(canvas.width / W, 0, 0, canvas.height / H, 0, 0);
    ctx.clearRect(0, 0, W, H);
    drawPlay(PLAYS[curIdx], clamp(playT, 0, 1));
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


def _render_html_box(html_str: str, height: int = 860):
    if hasattr(st, "iframe"):
        st.iframe(html_str, height=height)
    else:
        components.html(html_str, height=height, scrolling=False)


# ==============================================================================
# 5. MAIN STREAMLIT VIEW: 🎮 COLTEN MODEL GAME SIMULATOR
# ==============================================================================
def render_game_sim_view(
    bundle: dict,
    games_list: list[dict],
    team_meta: dict,
    hidden_players: dict,
    custom_lines: dict,
    on_back_to_games,
):
    st.markdown("### 🎮 Colten Model Game Sim Studio")
    st.caption(
        "Watch any Week matchup play out snap-by-snap on an animated field powered by **500 Colten Model simulations** "
        "(SOS EPA, live weather, trenches, active starter swaps, and your DK/FD line sliders)."
    )

    if not games_list:
        st.warning("No games available for this week.")
        return

    # Ensure sim session state defaults
    if "sim_matchup" not in st.session_state or st.session_state.sim_matchup not in [g["matchup"] for g in games_list]:
        st.session_state.sim_matchup = games_list[0]["matchup"]
    if "sim_roll_idx" not in st.session_state:
        st.session_state.sim_roll_idx = 0
    if "sim_script_filter" not in st.session_state:
        st.session_state.sim_script_filter = "🎲 Any Outcome"

    # Game Selector + Quick Back Button
    c_sel, c_back = st.columns([3.0, 1.2])
    matchups = [g["matchup"] for g in games_list]
    with c_sel:
        picked_m = st.selectbox(
            "Select Game to Simulate",
            options=matchups,
            index=matchups.index(st.session_state.sim_matchup),
            key="sim_game_select",
            label_visibility="collapsed",
        )
        if picked_m != st.session_state.sim_matchup:
            st.session_state.sim_matchup = picked_m
            st.session_state.sim_roll_idx = 0
    with c_back:
        st.button("◀ Games", key="sim_back_btn", use_container_width=True, on_click=on_back_to_games)

    game_obj = next((g for g in games_list if g["matchup"] == st.session_state.sim_matchup), games_list[0])
    ctx = _extract_game_context(game_obj)
    away_info = _team_info(ctx["away"], team_meta)
    home_info = _team_info(ctx["home"], team_meta)

    hidden_ids = set((hidden_players or {}).keys())
    game_legs = (bundle.get("legs_by_game") or {}).get(game_obj["matchup"], [])
    team_rosters = bundle.get("team_rosters") or {}

    away_unit, away_props = _extract_team_unit(ctx["away"], game_legs, team_rosters, hidden_ids, custom_lines or {})
    home_unit, home_props = _extract_team_unit(ctx["home"], game_legs, team_rosters, hidden_ids, custom_lines or {})
    all_props = away_props + home_props

    # Run 500-Sim Monte Carlo Suite (cached)
    suite = run_monte_carlo_suite(
        json.dumps(ctx, sort_keys=True),
        json.dumps(away_unit, sort_keys=True),
        json.dumps(home_unit, sort_keys=True),
        json.dumps(all_props, sort_keys=True),
        n_sims=500,
        base_seed=2026 + abs(hash(game_obj["matchup"])) % 9000,
    )

    # Filter & Re-Roll Sim Bar
    filter_opts = [
        "🎲 Any Outcome",
        f"✈️ {ctx['away']} Wins",
        f"🏟️ {ctx['home']} Wins",
        f"🔥 Over {ctx['vegas_total']:.1f}",
        f"🧊 Under {ctx['vegas_total']:.1f}",
    ]
    fc1, fc2 = st.columns([2.8, 1.4])
    with fc1:
        sel_filt = st.selectbox(
            "Filter Sim Script",
            options=filter_opts,
            index=filter_opts.index(st.session_state.sim_script_filter) if st.session_state.sim_script_filter in filter_opts else 0,
            key="sim_filter_box",
            label_visibility="collapsed",
        )
        if sel_filt != st.session_state.sim_script_filter:
            st.session_state.sim_script_filter = sel_filt
            st.session_state.sim_roll_idx = 0
    with fc2:
        if st.button("🎲 Next Sim", key="sim_reroll_btn", type="primary", use_container_width=True):
            st.session_state.sim_roll_idx = (st.session_state.sim_roll_idx + 1) % 25

    fkey = (
        "away" if sel_filt.startswith("✈️") else
        "home" if sel_filt.startswith("🏟️") else
        "over" if sel_filt.startswith("🔥") else
        "under" if sel_filt.startswith("🧊") else
        "any"
    )
    cand_seeds = suite["seeds_by_filter"].get(fkey) or suite["seeds_by_filter"]["any"] or [2026]
    chosen_seed = cand_seeds[st.session_state.sim_roll_idx % len(cand_seeds)]
    sim_num = (st.session_state.sim_roll_idx % len(cand_seeds)) + 1

    # Generate full play-by-play for the featured simulation
    featured = _simulate_single_game(ctx, away_unit, home_unit, seed=chosen_seed, record_plays=True)
    player_meta = {
        pid: {"team": v["team"], "name": v["name"], "abbr": v["abbr"], "pos": v["pos"]}
        for pid, v in featured["stats"].items()
    }

    payload = {
        "away": away_info,
        "home": home_info,
        "wx_type": ctx["wx_type"],
        "wx_label": ctx["wx_label"],
        "sim_label": f"Sim #{sim_num} of {suite['n_sims']}",
        "plays": featured["plays"],
        "player_meta": player_meta,
    }
    safe_json = json.dumps(payload).replace("</", "<\\/")
    rendered_html = _SIM_HTML_TEMPLATE.replace("__SIM_DATA__", safe_json)

    # Render Interactive Animated Field + Scrubber + Live Box Score
    _render_html_box(rendered_html, height=840)

    # 500-Sim Aggregate Summary Cards
    st.markdown(f"#### 📊 {suite['n_sims']}-Sim Monte Carlo Consensus ({ctx['matchup']})")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric(f"{ctx['away']} Win %", f"{suite['away_win_pct']:.1f}%", f"Avg {suite['avg_away']:.1f} pts")
    m2.metric(f"{ctx['home']} Win %", f"{suite['home_win_pct']:.1f}%", f"Avg {suite['avg_home']:.1f} pts")
    sp_lbl = f"{ctx['home']} {ctx['vegas_spread']:+.1f}" if ctx["vegas_spread"] != 0 else f"{ctx['home']} PK"
    m3.metric(f"Cover ({sp_lbl})", f"{suite['home_cover_pct']:.1f}%", "Home ATS")
    m4.metric(f"Over {ctx['vegas_total']:.1f}", f"{suite['over_pct']:.1f}%", f"Under {100.0 - suite['over_pct']:.1f}%")

    # Prop Hit Rates Across All 500 Sims
    if suite["prop_summary"]:
        with st.expander(f"🎯 Player Prop Hit Rates Across {suite['n_sims']} Sims ({len(suite['prop_summary'])} props)", expanded=True):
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
                        <div style="text-align:right; flex-shrink:0;">
                            <span style="background:rgba(15,23,42,0.9); border:1px solid {badge_c}; color:{badge_c}; border-radius:999px; padding:3px 9px; font-size:0.75rem; font-weight:900;">
                                {side_txt} {best_pct:.1f}%
                            </span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )