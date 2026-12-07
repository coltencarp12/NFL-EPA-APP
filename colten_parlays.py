import streamlit as st
import pandas as pd
import numpy as np

from colten_engine import (
    SPREAD_SD,
    TOTAL_SD,
    STADIUMS_2026,
    tuple_to_weights,
    american_to_decimal,
    decimal_to_american,
    prob_to_american,
    reprice_prop_leg,
    load_raw_nfl_data,
    build_colten_team_metrics,
    build_referee_tendencies,
    interpret_weather_impact,
    score_single_game,
)

# =========================================================
# 1. EXACT-LEG & MULTI-VARIATION PARLAY ENGINE
# =========================================================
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
    and respecting conflict keys, player caps, and Option 1/2/3 deduplication.
    """
    if not pool or target_legs <= 0:
        return []
    pen = penalize_ids or set()
    target_leg_dec = ((min_dec + min(max_dec, 14.0)) / 2.0) ** (1.0 / max(target_legs, 1))

    def score_leg(l: dict) -> float:
        dec = american_to_decimal(l["book_odds"])
        ev = l.get("ev", l["model_prob"] * dec - 1.0)
        prob = l["model_prob"]
        dup_pen = -0.38 if l["id"] in pen else 0.0

        if style == "safe":
            odds_fit = -abs(dec - min(target_leg_dec, 1.75)) * 0.25
            return prob * 1.45 + max(ev, -0.04) * 0.60 + odds_fit + dup_pen
        if style == "edge":
            odds_fit = -abs(dec - target_leg_dec) * 0.12
            return ev * 2.20 + prob * 0.65 + odds_fit + dup_pen
        if style == "props":
            prop_bonus = 0.55 if l["type_group"] != "game" else -0.30
            return ev * 1.50 + prob * 0.85 + prop_bonus + dup_pen
        if style == "td_upside":
            td_bonus = 0.52 if l["type_group"] in ("td", "td_combo", "first_drive") else 0.12
            return ev * 1.60 + prob * 0.60 + td_bonus + dup_pen
        if style == "game_anchor":
            g_bonus = 0.38 if l["type_group"] == "game" else 0.0
            return ev * 1.80 + prob * 0.70 + g_bonus + dup_pen
        # juiced
        return ev * 1.70 + prob * 0.55 + (0.10 if dec >= 1.85 else 0.0) + dup_pen

    if style == "safe":
        cands = [l for l in pool if l["model_prob"] >= 0.50]
    elif style == "juiced":
        cands = [l for l in pool if l["model_prob"] >= 0.26 and l["book_odds"] >= -200]
    else:
        cands = [l for l in pool if l["model_prob"] >= 0.34]

    if len(cands) < target_legs:
        cands = list(pool)

    ranked = sorted(cands, key=score_leg, reverse=True)

    selected: list[dict] = []
    used_games: set[str] = set()
    used_conflicts: set[str] = set()
    player_counts: dict[str, int] = {}
    cur_dec = 1.0

    # Pass 1: Fit exact target_legs inside the odds ceiling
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
        if max_dec < 50.0 and nxt_dec > max_dec * 1.18 and len(selected) >= 1:
            continue

        selected.append(leg)
        used_games.add(leg["game"])
        used_conflicts.add(leg["conflict_key"])
        for p in pids:
            player_counts[p] = player_counts.get(p, 0) + 1
        cur_dec = nxt_dec

    # Pass 2: If tight odds cap prevented reaching slider leg count, relax cap gently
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

def apply_custom_lines_to_pool(pool: list[dict], custom_lines: dict) -> list[dict]:
    """Reprices every prop leg in a parlay pool to match the user's DK/FD slider lines."""
    if not custom_lines:
        return pool
    updated = []
    for leg in pool:
        ckey = leg.get("conflict_key", "")
        if ckey in custom_lines and leg.get("prop_meta"):
            new_line = float(custom_lines[ckey])
            ov = dict(leg)
            ov["side"] = "over"
            ov["id"] = leg["id"].replace("_Under", "_Over").replace("_un", "_ov")
            ov = reprice_prop_leg(ov, new_line)

            un = dict(leg)
            un["side"] = "under"
            un["id"] = leg["id"].replace("_Over", "_Under").replace("_ov", "_un")
            un = reprice_prop_leg(un, new_line)

            best = ov if (ov["ev"], ov["model_prob"]) >= (un["ev"], un["model_prob"]) else un
            updated.append(best)
        else:
            updated.append(leg)
    return updated
import re as _re

_NON_SGP_KEYWORDS = (
    "carries",
    "rushing att",
    "rush att",
    "completions",
    "pass comp",
    "pass att",
    "passing att",
    "interception",
    "pass int",
)
_NON_SGP_INT_RE = _re.compile(r"\bints?\b", _re.IGNORECASE)


def is_non_sgp_leg(leg: dict) -> bool:
    """Returns True for markets restricted from Same Game Parlays (Carries, Completions, Pass Att, INTs)."""
    meta = leg.get("prop_meta") or {}
    blob = " ".join([
        str(leg.get("market", "")),
        str(leg.get("label", "")),
        str(meta.get("prop_label", "")),
    ]).lower()
    if any(kw in blob for kw in _NON_SGP_KEYWORDS):
        return True
    return bool(_NON_SGP_INT_RE.search(blob))


def filter_parlay_pool(
    pool: list[dict],
    scope: str,
    excluded_legs: dict | set | None = None,
    sgp_strict: bool = True,
) -> list[dict]:
    """Drops user-excluded legs and strips SGP-restricted markets on Single Game / Single Team scopes."""
    excl = set(excluded_legs.keys()) if isinstance(excluded_legs, dict) else set(excluded_legs or ())
    is_sgp_only = (scope != "🌐 Full Week")
    out = []
    for leg in pool:
        ckey = leg.get("conflict_key", leg.get("id", ""))
        if ckey in excl or leg.get("id", "") in excl:
            continue
        if sgp_strict and is_sgp_only and is_non_sgp_leg(leg):
            continue
        out.append(leg)
    return out


def _repair_parlay_sgp_rules(
    legs: list[dict],
    pool: list[dict],
    scope: str,
    prefer_safe: bool = False,
) -> list[dict]:
    """Ensures Carries, Completions, Pass Att & INTs are never paired with another leg from the same game."""
    if not legs:
        return legs
    target_len = len(legs)
    is_sgp_only = (scope != "🌐 Full Week")

    by_game: dict[str, list[int]] = {}
    for idx, leg in enumerate(legs):
        by_game.setdefault(str(leg.get("game", "")), []).append(idx)

    drop_idxs: set[int] = set()
    for g_key, idxs in by_game.items():
        restr = [i for i in idxs if is_non_sgp_leg(legs[i])]
        if not restr:
            continue
        if is_sgp_only:
            drop_idxs.update(restr)
        elif len(idxs) > 1:
            # Full Week: if the model's #1 leg for this game is restricted, keep ONLY it
            # and replace the other legs from this game; otherwise keep normal legs & swap out restricted.
            if idxs[0] in restr:
                drop_idxs.update(i for i in idxs if i != idxs[0])
            else:
                drop_idxs.update(restr)

    if not drop_idxs:
        return legs

    kept = [leg for i, leg in enumerate(legs) if i not in drop_idxs]
    used_ckeys = {l.get("conflict_key", l.get("id", "")) for l in kept}
    used_ids = {l.get("id", "") for l in kept}
    game_counts: dict[str, int] = {}
    game_has_restr: dict[str, bool] = {}
    for l in kept:
        g_key = str(l.get("game", ""))
        game_counts[g_key] = game_counts.get(g_key, 0) + 1
        if is_non_sgp_leg(l):
            game_has_restr[g_key] = True

    if prefer_safe:
        ranked = sorted(
            pool,
            key=lambda x: (float(x.get("model_prob", 0.0)), float(x.get("ev", 0.0))),
            reverse=True,
        )
    else:
        ranked = sorted(
            pool,
            key=lambda x: (float(x.get("ev", 0.0)), float(x.get("model_prob", 0.0))),
            reverse=True,
        )

    for cand in ranked:
        if len(kept) >= target_len:
            break
        cid = cand.get("id", "")
        cckey = cand.get("conflict_key", cid)
        if cid in used_ids or cckey in used_ckeys:
            continue
        c_game = str(cand.get("game", ""))
        c_restr = is_non_sgp_leg(cand)
        if c_restr:
            if is_sgp_only or game_counts.get(c_game, 0) > 0:
                continue
        else:
            if game_has_restr.get(c_game, False):
                continue

        kept.append(cand)
        used_ids.add(cid)
        used_ckeys.add(cckey)
        game_counts[c_game] = game_counts.get(c_game, 0) + 1
        if c_restr:
            game_has_restr[c_game] = True

    return kept


def enforce_sgp_rules_on_studio(
    studio: dict,
    pool: list[dict],
    scope: str,
    sgp_strict: bool = True,
) -> dict:
    """Applies sportsbook SGP isolation rules across all 7 generated parlays."""
    if not sgp_strict or not studio:
        return studio
    return {
        "conservative": [
            _repair_parlay_sgp_rules(p, pool, scope, prefer_safe=True)
            for p in studio.get("conservative", [])
        ],
        "middle": [
            _repair_parlay_sgp_rules(p, pool, scope, prefer_safe=False)
            for p in studio.get("middle", [])
        ],
        "juiced": _repair_parlay_sgp_rules(
            studio.get("juiced", []), pool, scope, prefer_safe=False
        ),
    }
def generate_studio_parlays(
    pool: list[dict],
    scope: str,
    c_legs: int,
    m_legs: int,
    j_legs: int,
) -> dict:
    """
    Returns all 3 Conservative builds, all 3 Middle Ground builds, and 1 Super Juiced build
    tailored to the active scope ('🌐 Full Week', '🏟️ Single Game', or '🛡️ Single Team').
    """
    allow_sg = scope != "🌐 Full Week"
    is_team_only = scope == "🛡️ Single Team"
    max_per_p = 1

    # Conservative (+100 to +300) — 3 distinct options
    c1 = build_parlay_variant(pool, c_legs, 2.00, 4.00, "safe", allow_same_game=allow_sg, max_per_player=max_per_p)
    used_c1 = {l["id"] for l in c1}
    c2 = build_parlay_variant(pool, c_legs, 2.00, 4.00, "edge", allow_same_game=allow_sg, penalize_ids=used_c1, max_per_player=max_per_p)
    used_c12 = used_c1 | {l["id"] for l in c2}
    c3 = build_parlay_variant(
        pool, c_legs, 2.00, 4.00, "td_upside" if is_team_only else "props",
        allow_same_game=allow_sg, penalize_ids=used_c12, max_per_player=max_per_p,
    )

    # Middle Ground (+301 to +1,000) — 3 distinct options
    m1 = build_parlay_variant(pool, m_legs, 4.01, 11.00, "edge", allow_same_game=allow_sg, max_per_player=max_per_p)
    used_m1 = {l["id"] for l in m1}
    m2 = build_parlay_variant(
        pool, m_legs, 4.01, 11.00, "props" if is_team_only else "game_anchor",
        allow_same_game=allow_sg, penalize_ids=used_m1, max_per_player=max_per_p,
    )
    used_m12 = used_m1 | {l["id"] for l in m2}
    m3 = build_parlay_variant(pool, m_legs, 4.01, 11.00, "td_upside", allow_same_game=allow_sg, penalize_ids=used_m12, max_per_player=max_per_p)

    # Super Juiced (+1,000+ up to Max Slate) — single customizable high-upside builder
    j1 = build_parlay_variant(
        pool, j_legs, 11.01, 99999.0, "juiced",
        allow_same_game=True, max_per_player=(2 if is_team_only else 1),
    )

    return {
        "conservative": [c1, c2, c3],
        "middle": [m1, m2, m3],
        "juiced": j1,
    }


# =========================================================
# 2. SGP CORRELATION DETECTOR (BET SLIP INTELLIGENCE)
# =========================================================
PASS_MARKETS = {"Pass Yds", "Pass TDs", "Pass + Rush", "Completions", "Pass Att", "1st Drive Pass Yds"}
REC_MARKETS = {"Rec Yds", "Receptions", "1st Drive Rec"}
RUSH_MARKETS = {"Rush Yds", "Carries"}
SCORE_MARKETS = {"Anytime TD", "2+ TDs", "Combined TDs", "Both Score TD", "1st Drive Score", "1st Drive TD"}


def analyze_slip_correlations(slip_legs: list[dict]) -> dict:
    """
    Inspects all Same-Game Parlay leg pairs and returns structured positive stack
    and conflicting script alerts.
    """
    by_game: dict[str, list[dict]] = {}
    for leg in slip_legs:
        by_game.setdefault(leg.get("game", ""), []).append(leg)

    alerts: list[dict] = []
    pos_count = 0
    warn_count = 0

    for game_key, legs in by_game.items():
        if len(legs) < 2:
            continue

        for i in range(len(legs)):
            for j in range(i + 1, len(legs)):
                a, b = legs[i], legs[j]
                ma, mb = a.get("market", ""), b.get("market", "")
                sa, sb = a.get("side", "over"), b.get("side", "over")
                ta, tb = a.get("team", ""), b.get("team", "")
                same_team = (ta != "" and ta == tb)

                # Helper to test symmetric pair conditions
                def check_pair(cond_fn):
                    if cond_fn(a, b, ma, mb, sa, sb, ta, tb):
                        return a, b
                    if cond_fn(b, a, mb, ma, sb, sa, tb, ta):
                        return b, a
                    return None

                # 1. QB Pass Over + Teammate Receiving / TD Over -> Positive Stack
                pair = check_pair(
                    lambda x, y, mx, my, sx, sy, tx, ty: (
                        tx == ty and mx in PASS_MARKETS and sx == "over"
                        and (my in REC_MARKETS or my in {"Anytime TD", "2+ TDs", "Combined TDs"}) and sy == "over"
                    )
                )
                if pair:
                    pos_count += 1
                    alerts.append({
                        "kind": "positive",
                        "title": f"🟢 Positive QB + Target Stack ({game_key})",
                        "detail": f"{pair[0]['label']} naturally boosts {pair[1]['label']} — when the passing game hits, both cash together.",
                    })
                    continue

                # 2. QB Pass Under + Teammate Rec Over (or vice versa) -> Conflict
                pair = check_pair(
                    lambda x, y, mx, my, sx, sy, tx, ty: (
                        tx == ty and mx in PASS_MARKETS and sx == "under"
                        and my in REC_MARKETS and sy == "over"
                    )
                )
                if pair:
                    warn_count += 1
                    alerts.append({
                        "kind": "warning",
                        "title": f"🟡 Conflicting Passing Script ({game_key})",
                        "detail": f"{pair[0]['label']} fights against {pair[1]['label']} — it's harder for a receiver to go Over if his QB goes Under.",
                    })
                    continue

                # 3. Game Total Over + Scoring / Pass Volume Overs -> Positive Stack
                pair = check_pair(
                    lambda x, y, mx, my, sx, sy, tx, ty: (
                        mx == "Total" and sx == "over"
                        and (my in SCORE_MARKETS or my in PASS_MARKETS or my in REC_MARKETS) and sy == "over"
                    )
                )
                if pair:
                    pos_count += 1
                    alerts.append({
                        "kind": "positive",
                        "title": f"🟢 High-Scoring Shootout Stack ({game_key})",
                        "detail": f"{pair[0]['label']} aligns directly with {pair[1]['label']}.",
                    })
                    continue

                # 4. Game Total Under + Touchdowns / Pass Overs -> Conflicting Script
                pair = check_pair(
                    lambda x, y, mx, my, sx, sy, tx, ty: (
                        mx == "Total" and sx == "under"
                        and (my in SCORE_MARKETS or my in {"Pass Yds", "Pass TDs", "Rec Yds"}) and sy == "over"
                    )
                )
                if pair:
                    warn_count += 1
                    alerts.append({
                        "kind": "warning",
                        "title": f"🟡 Conflicting Total Script ({game_key})",
                        "detail": f"{pair[0]['label']} works against {pair[1]['label']} — TDs and big passing yardage push games Over.",
                    })
                    continue

                # 5. Game Total Under + Passing/Scoring Unders or Rush Volume -> Positive Grind Stack
                pair = check_pair(
                    lambda x, y, mx, my, sx, sy, tx, ty: (
                        mx == "Total" and sx == "under"
                        and ((my in PASS_MARKETS or my in REC_MARKETS or my == "1st Drive Score") and sy == "under")
                    )
                )
                if pair:
                    pos_count += 1
                    alerts.append({
                        "kind": "positive",
                        "title": f"🟢 Low-Scoring Grind Stack ({game_key})",
                        "detail": f"{pair[0]['label']} pairs cleanly with {pair[1]['label']}.",
                    })
                    continue

                # 6. Team Spread / ML + Same-Team RB Rush Over or TD -> Winning Script Stack
                pair = check_pair(
                    lambda x, y, mx, my, sx, sy, tx, ty: (
                        tx == ty and mx in {"Spread", "Moneyline"}
                        and (my in RUSH_MARKETS or my in {"Anytime TD", "1st Drive Score", "1st Drive TD"}) and sy == "over"
                    )
                )
                if pair:
                    pos_count += 1
                    alerts.append({
                        "kind": "positive",
                        "title": f"🟢 Winning Game-Script Stack ({game_key})",
                        "detail": f"If {pair[0]['label']} cashes, {pair[1]['label']} benefits from a positive lead script.",
                    })
                    continue

                # 7. Opposing Spread + ML (Narrow Middle Window)
                if not same_team and {ma, mb} == {"Spread", "Moneyline"}:
                    alerts.append({
                        "kind": "info",
                        "title": f"ℹ️ Narrow Middle Window ({game_key})",
                        "detail": f"{a['label']} + {b['label']} requires the favorite to win straight up without covering the spread.",
                    })

    # Deduplicate to keep UI crisp (max 5 alerts shown)
    seen = set()
    clean_alerts = []
    for al in alerts:
        key = (al["title"], al["detail"])
        if key not in seen:
            seen.add(key)
            clean_alerts.append(al)

    if pos_count > 0 and warn_count == 0:
        summary = f"🟢 Strong SGP Synergy ({pos_count} positive stack{'s' if pos_count > 1 else ''})"
    elif warn_count > 0 and pos_count == 0:
        summary = f"🟡 Script Conflict Detected ({warn_count} fighting leg pair{'s' if warn_count > 1 else ''})"
    elif pos_count > 0 and warn_count > 0:
        summary = f"⚖️ Mixed SGP Script ({pos_count} stack, {warn_count} conflict)"
    else:
        summary = "Clean independent legs (no same-game script conflicts)"

    return {
        "summary": summary,
        "pos_count": pos_count,
        "warn_count": warn_count,
        "alerts": clean_alerts[:5],
    }


# =========================================================
# 3. QUARTER-KELLY BANKROLL SIZER
# =========================================================
def compute_kelly_sizing(
    model_prob: float,
    american_odds: int,
    bankroll: float,
    fraction: float = 0.25,
    max_pct: float = 0.05,
) -> dict:
    """
    Calculates disciplined Quarter-Kelly wager size (capped at 5% of bankroll)
    based on The Colten Model's probability vs. sportsbook American odds.
    """
    if american_odds == 0 or bankroll <= 0:
        return {
            "ev_pct": 0.0, "full_kelly_pct": 0.0, "rec_pct": 0.0,
            "rec_dollars": 0.0, "tier": "PASS", "note": "Enter valid odds and bankroll.",
        }

    dec = american_to_decimal(american_odds)
    b = max(dec - 1.0, 0.001)
    p = min(max(model_prob, 0.0001), 0.999)
    q = 1.0 - p

    ev_pct = (p * dec - 1.0) * 100.0
    full_kelly = max(0.0, (b * p - q) / b)
    q_kelly = min(full_kelly * fraction, max_pct)
    rec_dollars = round(bankroll * q_kelly, 2)

    if ev_pct <= 0.5 or rec_dollars < 1.0:
        tier = "PASS / FUN ONLY"
        note = "No mathematical +EV edge at these odds. Skip or keep to a small entertainment stake."
        rec_dollars = 0.0
        q_kelly = 0.0
    elif q_kelly >= 0.035:
        tier = "🔥 MAX DISCIPLINED PLAY"
        note = f"Strong +EV ({ev_pct:+.1f}%). Quarter-Kelly caps your exposure safely at {q_kelly*100:.1f}% of bankroll."
    elif q_kelly >= 0.015:
        tier = "✅ SOLID +EV PLAY"
        note = f"Clear edge ({ev_pct:+.1f}%). Recommended disciplined stake is ${rec_dollars:,.2f}."
    else:
        tier = "🔹 SMALL +EV SPRINKLE"
        note = f"Slight edge ({ev_pct:+.1f}%) or high-variance parlay — keep unit sizing light."

    return {
        "ev_pct": ev_pct,
        "full_kelly_pct": full_kelly * 100.0,
        "rec_pct": q_kelly * 100.0,
        "rec_dollars": rec_dollars,
        "tier": tier,
        "note": note,
    }


# =========================================================
# 4. WALK-FORWARD 2026 BACKTEST SCORECARD (ZERO LOOKAHEAD)
# =========================================================
@st.cache_data(ttl=3600, show_spinner=False)
def run_walkforward_backtest(season: int, weights_tuple: tuple) -> dict:
    """
    Strictly out-of-sample walk-forward test across every completed 2026 regular-season week.
    For each week W (starting Week 3), rates teams ONLY on play-by-play data from weeks < W,
    then grades predictions against actual closing Vegas spreads, totals, and final scores.
    """
    weights = tuple_to_weights(weights_tuple)
    raw = load_raw_nfl_data(season)
    pbp = raw["pbp"]
    sched = raw["sched"]
    officials = raw["officials"]

    if pbp.empty or sched.empty:
        return {"ready": False, "message": "No completed 2026 play-by-play data available yet."}

    if "season" in sched.columns:
        sched = sched[sched["season"] == season]
    reg = sched[sched["game_type"] == "REG"].copy()
    completed = reg.dropna(subset=["home_score", "away_score"]).copy()

    done_weeks = sorted(completed["week"].dropna().astype(int).unique().tolist())
    eval_weeks = [w for w in done_weeks if w >= 3]
    if not eval_weeks:
        eval_weeks = [w for w in done_weeks if w >= 2]
    if not eval_weeks:
        return {"ready": False, "message": "Need at least 2 completed weeks to run walk-forward grading."}

    empty_df = pd.DataFrame()
    ats_w = ats_l = ats_p = 0
    s_ats_w = s_ats_l = s_ats_p = 0
    ou_w = ou_l = ou_p = 0
    s_ou_w = s_ou_l = s_ou_p = 0
    su_w = su_l = 0

    weekly_rows = []
    cum_ats_units = 0.0
    cum_ou_units = 0.0
    ats_curve = []
    ou_curve = []

    for wk in eval_weeks:
        prior_pbp = pbp[pbp["week"] < wk]
        prior_done = completed[completed["week"] < wk]
        if prior_pbp.empty or prior_done.empty:
            continue

        team_epa, lg_epa, _, _, lg_rz, lg_plays = build_colten_team_metrics(
            prior_pbp, empty_df, empty_df, weights
        )
        if team_epa.empty:
            continue

        game_to_ref, ref_stats = build_referee_tendencies(officials, prior_pbp)
        lg_ppg = float((prior_done["home_score"].mean() + prior_done["away_score"].mean()) / 2.0)

        wk_games = completed[completed["week"] == wk]
        w_ats_w = w_ats_l = w_ats_p = 0
        w_ou_w = w_ou_l = w_ou_p = 0

        for _, g in wk_games.iterrows():
            home, away = str(g["home_team"]), str(g["away_team"])
            if home not in team_epa.index or away not in team_epa.index:
                continue

            roof_val = str(g.get("roof", "") or "").lower().strip()
            st_info = STADIUMS_2026.get(home, (39.5, -98.35, False, True))
            is_enclosed = (roof_val in ("dome", "closed")) or (roof_val == "" and st_info[2])
            wx = interpret_weather_impact(
                is_enclosed=is_enclosed,
                temp_f=g.get("temp", np.nan),
                wind_mph=g.get("wind", np.nan),
                precip_prob=0.0, precip_mm=0.0, snow_cm=0.0, wcode=0,
                source="Historical", weather_scale=weights["weather_scale"],
            )
            gid = str(g.get("game_id", ""))
            ref_info = ref_stats.get(game_to_ref.get(gid, ""))

            sc = score_single_game(g, team_epa, lg_epa, lg_rz, lg_ppg, lg_plays, wx, ref_info, weights)
            proj_margin, proj_total = sc["proj_margin"], sc["proj_total"]
            act_margin = float(g["home_score"]) - float(g["away_score"])
            act_total = float(g["home_score"]) + float(g["away_score"])

            # Straight-Up Accuracy
            if act_margin != 0:
                if (proj_margin >= 0 and act_margin > 0) or (proj_margin < 0 and act_margin < 0):
                    su_w += 1
                else:
                    su_l += 1

            # Against The Spread (ATS)
            if pd.notna(g.get("spread_line")):
                v_sp = float(g["spread_line"])  # positive = home favored
                edge = proj_margin - v_sp
                if abs(edge) >= 0.05:
                    pick_home = edge > 0
                    diff_actual = act_margin - v_sp
                    if abs(diff_actual) < 1e-6:
                        ats_p += 1
                        w_ats_p += 1
                        if abs(edge) >= 2.0:
                            s_ats_p += 1
                    elif (pick_home and diff_actual > 0) or ((not pick_home) and diff_actual < 0):
                        ats_w += 1
                        w_ats_w += 1
                        cum_ats_units += 100.0 / 110.0
                        if abs(edge) >= 2.0:
                            s_ats_w += 1
                    else:
                        ats_l += 1
                        w_ats_l += 1
                        cum_ats_units -= 1.0
                        if abs(edge) >= 2.0:
                            s_ats_l += 1

            # Over / Under (O/U)
            if pd.notna(g.get("total_line")):
                v_tot = float(g["total_line"])
                t_edge = proj_total - v_tot
                if abs(t_edge) >= 0.05:
                    pick_over = t_edge > 0
                    t_diff = act_total - v_tot
                    if abs(t_diff) < 1e-6:
                        ou_p += 1
                        w_ou_p += 1
                        if abs(t_edge) >= 2.0:
                            s_ou_p += 1
                    elif (pick_over and t_diff > 0) or ((not pick_over) and t_diff < 0):
                        ou_w += 1
                        w_ou_w += 1
                        cum_ou_units += 100.0 / 110.0
                        if abs(t_edge) >= 2.0:
                            s_ou_w += 1
                    else:
                        ou_l += 1
                        w_ou_l += 1
                        cum_ou_units -= 1.0
                        if abs(t_edge) >= 2.0:
                            s_ou_l += 1

        ats_curve.append(round(cum_ats_units, 2))
        ou_curve.append(round(cum_ou_units, 2))
        weekly_rows.append({
            "Week": f"W{wk}",
            "ATS": f"{w_ats_w}-{w_ats_l}" + (f"-{w_ats_p}" if w_ats_p else ""),
            "O/U": f"{w_ou_w}-{w_ou_l}" + (f"-{w_ou_p}" if w_ou_p else ""),
            "Cum ATS (u)": round(cum_ats_units, 2),
            "Cum O/U (u)": round(cum_ou_units, 2),
        })

    def calc_stats(w: int, l: int, p: int):
        decided = w + l
        pct = (w / decided * 100.0) if decided else 0.0
        units = w * (100.0 / 110.0) - l
        roi = (units / decided * 100.0) if decided else 0.0
        rec = f"{w}-{l}" + (f"-{p}" if p else "")
        return rec, pct, units, roi

    ats_rec, ats_pct, ats_u, ats_roi = calc_stats(ats_w, ats_l, ats_p)
    s_ats_rec, s_ats_pct, s_ats_u, s_ats_roi = calc_stats(s_ats_w, s_ats_l, s_ats_p)
    ou_rec, ou_pct, ou_u, ou_roi = calc_stats(ou_w, ou_l, ou_p)
    s_ou_rec, s_ou_pct, s_ou_u, s_ou_roi = calc_stats(s_ou_w, s_ou_l, s_ou_p)
    su_decided = su_w + su_l
    su_pct = (su_w / su_decided * 100.0) if su_decided else 0.0

    return {
        "ready": True,
        "weeks_tested": f"Weeks {eval_weeks[0]}–{eval_weeks[-1]} ({len(eval_weeks)} wks)",
        "ats_rec": ats_rec, "ats_pct": ats_pct, "ats_units": ats_u, "ats_roi": ats_roi,
        "strong_ats_rec": s_ats_rec, "strong_ats_pct": s_ats_pct, "strong_ats_roi": s_ats_roi,
        "ou_rec": ou_rec, "ou_pct": ou_pct, "ou_units": ou_u, "ou_roi": ou_roi,
        "strong_ou_rec": s_ou_rec, "strong_ou_pct": s_ou_pct, "strong_ou_roi": s_ou_roi,
        "su_rec": f"{su_w}-{su_l}", "su_pct": su_pct,
        "ats_curve": ats_curve,
        "ou_curve": ou_curve,
        "weekly_df": pd.DataFrame(weekly_rows),
    }
