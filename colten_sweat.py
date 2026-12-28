import html
import json
import re
import time
import urllib.request
import streamlit as st


# ==============================================================================
# 1. FREE ESPN LIVE SCOREBOARD & BOXSCORE FETCHERS (KEYLESS)
# ==============================================================================
_ESPN_TO_NFL = {
    "WSH": "WAS",
    "LAR": "LA",
    "JAC": "JAX",
    "OAK": "LV",
    "SD": "LAC",
    "STL": "LA",
}

_SWEAT_SB_CACHE: dict[str, tuple[float, list[dict]]] = {}
_SWEAT_BOX_CACHE: dict[str, tuple[float, dict]] = {}


def _http_json(url: str, timeout: float = 6.5) -> dict | None:
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (ColtenModelSweat/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="ignore"))
    except Exception:
        return None


def _norm_abbr(ab: str) -> str:
    s = str(ab or "").upper().strip()
    return _ESPN_TO_NFL.get(s, s)


def _norm_name(name: str) -> str:
    s = re.sub(r"[^a-z0-9\s]", "", str(name or "").lower())
    parts = [p for p in s.split() if p not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(parts)


def clear_sweat_caches():
    _SWEAT_SB_CACHE.clear()
    _SWEAT_BOX_CACHE.clear()


def fetch_espn_scoreboard(week: int, force: bool = False) -> list[dict]:
    """Pulls live NFL scoreboard for the given week from ESPN's free Site API."""
    key = str(week)
    now = time.time()
    if not force and key in _SWEAT_SB_CACHE and (now - _SWEAT_SB_CACHE[key][0]) < 25:
        return _SWEAT_SB_CACHE[key][1]

    if week <= 18:
        url = f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=2&week={week}"
    else:
        url = f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?seasontype=3&week={week - 18}"

    data = _http_json(url)
    if not data or not data.get("events"):
        data = _http_json("https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard")
    if not isinstance(data, dict):
        return []

    events_out = []
    for ev in data.get("events", []):
        eid = str(ev.get("id", ""))
        comps = ev.get("competitions") or []
        if not comps:
            continue
        comp = comps[0]
        status_obj = comp.get("status") or ev.get("status") or {}
        st_type = status_obj.get("type") or {}
        state = str(st_type.get("state", "pre")).lower()  # pre, in, post
        detail = str(st_type.get("shortDetail") or st_type.get("detail") or "Scheduled")
        period = int(status_obj.get("period") or 0)
        clock_str = str(status_obj.get("displayClock") or "15:00")

        away_c, home_c = None, None
        for c in comp.get("competitors", []):
            if c.get("homeAway") == "home":
                home_c = c
            else:
                away_c = c
        if not away_c or not home_c:
            continue

        away_ab = _norm_abbr((away_c.get("team") or {}).get("abbreviation", ""))
        home_ab = _norm_abbr((home_c.get("team") or {}).get("abbreviation", ""))
        away_sc = int(away_c.get("score") or 0) if str(away_c.get("score") or "").isdigit() else 0
        home_sc = int(home_c.get("score") or 0) if str(home_c.get("score") or "").isdigit() else 0

        sit = comp.get("situation") or {}
        poss_id = str(sit.get("possession") or "")
        poss_ab = ""
        if poss_id == str(away_c.get("id", "")):
            poss_ab = away_ab
        elif poss_id == str(home_c.get("id", "")):
            poss_ab = home_ab
        down_dist = str(sit.get("shortDownDistanceText") or "")
        is_rz = bool(sit.get("isRedZone", False))

        # Compute elapsed fraction of regulation (0.0 to 1.0) for pace projections
        elapsed_sec = 0.0
        if state == "post":
            elapsed_sec = 3600.0
        elif state == "in":
            try:
                mm, ss = clock_str.split(":")
                rem_q = int(mm) * 60 + int(ss)
            except Exception:
                rem_q = 450
            if period <= 4:
                elapsed_sec = max(1.0, (max(1, period) - 1) * 900 + (900 - rem_q))
            else:
                elapsed_sec = 3600.0
        frac_elapsed = min(1.0, elapsed_sec / 3600.0)

        events_out.append({
            "event_id": eid,
            "away": away_ab,
            "home": home_ab,
            "matchup": f"{away_ab} @ {home_ab}",
            "away_score": away_sc,
            "home_score": home_sc,
            "state": state,
            "detail": detail,
            "period": period,
            "clock": clock_str,
            "frac_elapsed": frac_elapsed,
            "poss": poss_ab,
            "down_dist": down_dist,
            "is_rz": is_rz,
        })

    _SWEAT_SB_CACHE[key] = (now, events_out)
    return events_out


def fetch_espn_boxscore_players(event_id: str, force: bool = False) -> dict:
    """Fetches live player stats from ESPN's summary endpoint keyed by normalized player name."""
    if not event_id:
        return {}
    now = time.time()
    if not force and event_id in _SWEAT_BOX_CACHE and (now - _SWEAT_BOX_CACHE[event_id][0]) < 25:
        return _SWEAT_BOX_CACHE[event_id][1]

    url = f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={event_id}"
    data = _http_json(url)
    if not isinstance(data, dict):
        return {}

    players_map: dict[str, dict] = {}
    box = data.get("boxscore") or {}

    def _to_float(val) -> float:
        try:
            return float(str(val).strip())
        except Exception:
            return 0.0

    for tm_grp in box.get("players", []):
        tm_ab = _norm_abbr((tm_grp.get("team") or {}).get("abbreviation", ""))
        for cat in tm_grp.get("statistics", []):
            cname = str(cat.get("name", "")).lower()
            if cname not in ("passing", "rushing", "receiving"):
                continue
            labels = [str(x).upper() for x in (cat.get("labels") or cat.get("keys") or [])]

            for ath_entry in cat.get("athletes", []):
                ath = ath_entry.get("athlete") or {}
                disp = str(ath.get("displayName") or ath.get("shortName") or "").strip()
                short_nm = str(ath.get("shortName") or "").strip()
                norm = _norm_name(disp)
                if not norm:
                    continue

                rec = players_map.setdefault(norm, {
                    "name": disp,
                    "short": short_nm,
                    "team": tm_ab,
                    "pass_yds": 0.0, "pass_tds": 0.0, "comp": 0.0, "att": 0.0, "ints": 0.0,
                    "rush_yds": 0.0, "carries": 0.0, "rush_tds": 0.0,
                    "rec_yds": 0.0, "recs": 0.0, "rec_tds": 0.0,
                })
                vals = ath_entry.get("stats") or []
                row = {labels[i]: vals[i] for i in range(min(len(labels), len(vals)))}

                if cname == "passing":
                    c_att = str(row.get("C/ATT", ""))
                    if "/" in c_att:
                        p1, p2 = c_att.split("/", 1)
                        rec["comp"] = _to_float(p1)
                        rec["att"] = _to_float(p2)
                    rec["pass_yds"] = _to_float(row.get("YDS", 0))
                    rec["pass_tds"] = _to_float(row.get("TD", 0))
                    rec["ints"] = _to_float(row.get("INT", 0))
                elif cname == "rushing":
                    rec["carries"] = _to_float(row.get("CAR", 0))
                    rec["rush_yds"] = _to_float(row.get("YDS", 0))
                    rec["rush_tds"] = _to_float(row.get("TD", 0))
                elif cname == "receiving":
                    rec["recs"] = _to_float(row.get("REC", 0))
                    rec["rec_yds"] = _to_float(row.get("YDS", 0))
                    rec["rec_tds"] = _to_float(row.get("TD", 0))

    _SWEAT_BOX_CACHE[event_id] = (now, players_map)
    return players_map


def _find_player_live_stats(player_name: str, team_ab: str, box_players: dict) -> dict | None:
    if not player_name or not box_players:
        return None
    norm = _norm_name(player_name)
    if norm in box_players:
        return box_players[norm]

    parts = norm.split()
    if len(parts) >= 2:
        first_init = parts[0][0]
        last = parts[-1]
        for k, v in box_players.items():
            kparts = k.split()
            if len(kparts) >= 2 and kparts[-1] == last and kparts[0].startswith(first_init):
                if not team_ab or v["team"] == team_ab:
                    return v
        # Fallback: match last name on same team
        for k, v in box_players.items():
            kparts = k.split()
            if kparts and kparts[-1] == last and team_ab and v["team"] == team_ab:
                return v
    return None


# ==============================================================================
# 2. LEG PARSER & LIVE EVALUATION ENGINE
# ==============================================================================
def _detect_stat_field(blob: str) -> tuple[str | None, str]:
    b = blob.lower()
    if "anytime td" in b or "1+ td" in b or "2+ td" in b:
        return "anytime_td", "TDs"
    if "rush" in b and "rec" in b and "yd" in b:
        return "rush_rec_yds", "Rush+Rec Yds"
    if "pass" in b and "yd" in b:
        return "pass_yds", "Pass Yds"
    if "pass" in b and "td" in b:
        return "pass_tds", "Pass TDs"
    if "comp" in b:
        return "comp", "Completions"
    if "pass" in b and "att" in b:
        return "att", "Pass Att"
    if "interception" in b or re.search(r"\bints?\b", b):
        return "ints", "INTs"
    if "rush" in b and "yd" in b:
        return "rush_yds", "Rush Yds"
    if "carr" in b or ("rush" in b and "att" in b):
        return "carries", "Carries"
    if "rec" in b and "yd" in b:
        return "rec_yds", "Rec Yds"
    if "rec" in b or "catch" in b:
        return "recs", "Receptions"
    return None, ""


def _evaluate_leg_live(leg: dict, sb_by_matchup: dict, box_by_event: dict) -> dict:
    label = str(leg.get("label", ""))
    market = str(leg.get("market", ""))
    game_str = str(leg.get("game", ""))
    team_ab = _norm_abbr(leg.get("team", ""))
    meta = leg.get("prop_meta") or {}

    # Match ESPN event
    ev = sb_by_matchup.get(game_str)
    if not ev and "@" in game_str:
        a_s, h_s = [x.strip() for x in game_str.split("@", 1)]
        ev = sb_by_matchup.get(f"{_norm_abbr(a_s)} @ {_norm_abbr(h_s)}")
    if not ev and team_ab:
        for cand in sb_by_matchup.values():
            if team_ab in (cand["away"], cand["home"]):
                ev = cand
                break

    if not ev:
        return {
            "label": label, "game": game_str, "state": "pre", "status": "NO LIVE FEED",
            "color": "#94A3B8", "cur_txt": "—", "target_txt": "Matchup not found on ESPN week feed",
            "pct": 0.0, "pace_txt": "", "game_detail": "Scheduled", "cashed": False, "dead": False,
        }

    state = ev["state"]
    frac = ev["frac_elapsed"]
    away, home = ev["away"], ev["home"]
    a_sc, h_sc = ev["away_score"], ev["home_score"]
    score_tag = f"{away} {a_sc} – {home} {h_sc} • {ev['detail']}"

    blob = f"{label} {market} {meta.get('prop_label', '')}"
    stat_field, stat_unit = _detect_stat_field(blob)
    is_prop = bool(meta or stat_field)

    # ---- PLAYER PROP EVALUATION ----
    if is_prop and stat_field:
        pname = str(meta.get("player") or "").strip()
        if not pname:
            # Extract player name before Over/Under/number/Anytime
            m_nm = re.split(r"\b(over|under|anytime|\d+\+?)\b", label, maxsplit=1, flags=re.IGNORECASE)
            pname = m_nm[0].strip(" -•:")

        p_team = _norm_abbr(meta.get("team") or team_ab)
        box_players = box_by_event.get(ev["event_id"], {})
        p_st = _find_player_live_stats(pname, p_team, box_players) or {}

        if stat_field == "anytime_td":
            cur_val = float(p_st.get("rush_tds", 0) + p_st.get("rec_tds", 0))
            is_under = False
            is_plus = True
            line_val = 2.0 if "2+" in blob.lower() else 1.0
        else:
            if stat_field == "rush_rec_yds":
                cur_val = float(p_st.get("rush_yds", 0) + p_st.get("rec_yds", 0))
            else:
                cur_val = float(p_st.get(stat_field, 0.0))

            is_under = "under" in label.lower()
            m_plus = re.search(r"(\d+(?:\.\d+)?)\+", label)
            m_num = re.search(r"(?:over|under)\s+(\d+(?:\.\d+)?)", label, re.IGNORECASE)
            if m_plus:
                line_val = float(m_plus.group(1))
                is_plus = True
            elif m_num:
                line_val = float(m_num.group(1))
                is_plus = False
            else:
                line_val = float(meta.get("est_line", 0.5))
                is_plus = False

        if state == "pre":
            return {
                "label": label, "game": ev["matchup"], "state": "pre", "status": "🕒 PREGAME",
                "color": "#94A3B8", "cur_txt": f"0 / {line_val:g} {stat_unit}",
                "target_txt": f"Kickoff: {ev['detail']}", "pct": 0.0, "pace_txt": "",
                "game_detail": score_tag, "cashed": False, "dead": False,
            }

        hit_now = (cur_val >= line_val) if is_plus else ((cur_val < line_val) if is_under else (cur_val > line_val))
        pace_val = (cur_val / frac) if (state == "in" and frac >= 0.05) else cur_val
        pct = min(100.0, max(0.0, (cur_val / max(0.5, line_val)) * 100.0))

        if is_under:
            # For Under legs, going over the line immediately kills it; staying under through Final cashes it
            if cur_val > line_val:
                status, color, cashed, dead = "❌ MISSED", "#F87171", False, True
            elif state == "post":
                status, color, cashed, dead = "✅ CASHED", "#00E676", True, False
            elif pace_val <= line_val:
                status, color, cashed, dead = "🔥 ON PACE", "#38BDF8", False, False
            else:
                status, color, cashed, dead = "⏳ SWEATING", "#FACC15", False, False
            pace_txt = f"Pace: {pace_val:.1f} vs Under {line_val:g}" if state == "in" else f"Final: {cur_val:g} vs Under {line_val:g}"
        else:
            if hit_now:
                status, color, cashed, dead = "✅ CASHED", "#00E676", True, False
                pct = 100.0
            elif state == "post":
                status, color, cashed, dead = "❌ MISSED", "#F87171", False, True
            elif pace_val >= line_val:
                status, color, cashed, dead = "🔥 ON PACE", "#38BDF8", False, False
            else:
                status, color, cashed, dead = "⏳ SWEATING", "#FACC15", False, False
            need = max(0.0, (line_val - cur_val) if is_plus else (int(line_val) + 1 - cur_val))
            pace_txt = (
                f"Needs {need:g} more • Pace: {pace_val:.1f}"
                if (state == "in" and not hit_now)
                else f"Final: {cur_val:g} {stat_unit}"
            )

        return {
            "label": label, "game": ev["matchup"], "state": state, "status": status,
            "color": color, "cur_txt": f"{cur_val:g} / {line_val:g} {stat_unit}",
            "target_txt": pace_txt, "pct": pct, "pace_txt": pace_txt,
            "game_detail": score_tag, "cashed": cashed, "dead": dead,
        }

    # ---- GAME LEG EVALUATION (SPREAD / ML / TOTAL) ----
    if state == "pre":
        return {
            "label": label, "game": ev["matchup"], "state": "pre", "status": "🕒 PREGAME",
            "color": "#94A3B8", "cur_txt": "0 – 0", "target_txt": f"Kickoff: {ev['detail']}",
            "pct": 0.0, "pace_txt": "", "game_detail": score_tag, "cashed": False, "dead": False,
        }

    low = label.lower()
    # 1. Total Over / Under
    m_tot = re.search(r"\b(over|under)\s+(\d+(?:\.\d+)?)", low)
    if m_tot:
        is_over = (m_tot.group(1) == "over")
        t_line = float(m_tot.group(2))
        tot_pts = float(a_sc + h_sc)
        pace_pts = (tot_pts / frac) if (state == "in" and frac >= 0.05) else tot_pts
        pct = min(100.0, max(0.0, (tot_pts / max(1.0, t_line)) * 100.0))

        if is_over:
            if tot_pts > t_line:
                status, color, cashed, dead = "✅ CASHED", "#00E676", True, False
                pct = 100.0
            elif state == "post":
                status, color, cashed, dead = ("⚖️ PUSH", "#94A3B8", False, False) if tot_pts == t_line else ("❌ MISSED", "#F87171", False, True)
            elif pace_pts >= t_line:
                status, color, cashed, dead = "🔥 ON PACE", "#38BDF8", False, False
            else:
                status, color, cashed, dead = "⏳ SWEATING", "#FACC15", False, False
        else:
            if tot_pts > t_line:
                status, color, cashed, dead = "❌ MISSED", "#F87171", False, True
            elif state == "post":
                status, color, cashed, dead = ("⚖️ PUSH", "#94A3B8", False, False) if tot_pts == t_line else ("✅ CASHED", "#00E676", True, False)
            elif pace_pts <= t_line:
                status, color, cashed, dead = "🔥 ON PACE", "#38BDF8", False, False
            else:
                status, color, cashed, dead = "⏳ SWEATING", "#FACC15", False, False

        return {
            "label": label, "game": ev["matchup"], "state": state, "status": status,
            "color": color, "cur_txt": f"{int(tot_pts)} / {t_line:g} pts",
            "target_txt": f"Pace: {pace_pts:.1f} total pts" if state == "in" else f"Final Total: {int(tot_pts)} pts",
            "pct": pct, "pace_txt": "", "game_detail": score_tag, "cashed": cashed, "dead": dead,
        }

    # 2. Spread or Moneyline
    pick_tm = team_ab
    if not pick_tm:
        for cand_ab in (away, home):
            if re.search(rf"\b{re.escape(cand_ab)}\b", label.upper()):
                pick_tm = cand_ab
                break
    my_sc = a_sc if pick_tm == away else h_sc
    opp_sc = h_sc if pick_tm == away else a_sc
    margin = my_sc - opp_sc

    m_sp = re.search(r"([+-]\d+(?:\.\d+)?)", label)
    is_ml = "ml" in low or not m_sp
    sp_val = 0.0 if is_ml else float(m_sp.group(1))
    adj_margin = margin + sp_val

    if state == "post":
        if adj_margin > 0:
            status, color, cashed, dead = "✅ CASHED", "#00E676", True, False
        elif adj_margin == 0:
            status, color, cashed, dead = "⚖️ PUSH", "#94A3B8", False, False
        else:
            status, color, cashed, dead = "❌ MISSED", "#F87171", False, True
    else:
        if adj_margin > 0:
            status, color, cashed, dead = "🔥 COVERING" if not is_ml else "🔥 LEADING", "#00E676", False, False
        elif adj_margin == 0:
            status, color, cashed, dead = "⚖️ TIED", "#38BDF8", False, False
        else:
            status, color, cashed, dead = "⏳ TRAILING", "#FACC15", False, False

    pct = min(100.0, max(5.0, 50.0 + adj_margin * 5.0))
    cushion = f"{adj_margin:+.1f} pts vs line" if not is_ml else f"{margin:+d} pts"
    return {
        "label": label, "game": ev["matchup"], "state": state, "status": status,
        "color": color, "cur_txt": f"{away} {a_sc} – {home} {h_sc}",
        "target_txt": f"{pick_tm or 'Pick'}: {cushion}", "pct": pct, "pace_txt": "",
        "game_detail": score_tag, "cashed": cashed, "dead": dead,
    }


# ==============================================================================
# 3. MAIN STREAMLIT VIEW: 🔥 LIVE PARLAY SWEAT TRACKER
# ==============================================================================
def render_sweat_tracker_view(
    selected_week: int,
    slip: dict,
    team_meta: dict,
    on_back_to_games,
):
    st.markdown("### 🔥 Live Parlay Sweat Tracker")
    st.caption(
        "Live ESPN box-score sync for every leg sitting in your **🎫 Bet Slip** — "
        "shows progress bars, live on-pace projections, and instant cash alerts."
    )

    c1, c2 = st.columns([2.4, 1.4])
    with c1:
        force_ref = st.button("🔄 Refresh Live ESPN Stats", key="sweat_refresh_btn", type="primary", use_container_width=True)
    with c2:
        st.button("◀ Back to Games", key="sweat_back_btn", use_container_width=True, on_click=on_back_to_games)

    if force_ref:
        clear_sweat_caches()

    with st.spinner("Syncing live NFL scores & player box scores from ESPN..."):
        sb_events = fetch_espn_scoreboard(selected_week, force=force_ref)
        sb_by_matchup = {e["matchup"]: e for e in sb_events}

        legs = list((slip or {}).values())
        needed_eids = set()
        for lg in legs:
            g_str = str(lg.get("game", ""))
            ev = sb_by_matchup.get(g_str)
            if not ev and "@" in g_str:
                a_s, h_s = [x.strip() for x in g_str.split("@", 1)]
                ev = sb_by_matchup.get(f"{_norm_abbr(a_s)} @ {_norm_abbr(h_s)}")
            if ev and ev["state"] in ("in", "post"):
                needed_eids.add(ev["event_id"])

        box_by_event = {eid: fetch_espn_boxscore_players(eid, force=force_ref) for eid in needed_eids}

    # --- SECTION 1: ACTIVE BET SLIP SWEAT ---
    if not legs:
        st.info(
            "Your **🎫 Bet Slip** is empty right now. Add legs from **🏈 Games**, **🎯 Props**, **⚡ Parlays**, "
            "or **🎮 Game Sim** and come back here to sweat them live!"
        )
    else:
        evals = [_evaluate_leg_live(lg, sb_by_matchup, box_by_event) for lg in legs]
        n_total = len(evals)
        n_cashed = sum(1 for e in evals if e["cashed"])
        n_dead = sum(1 for e in evals if e["dead"])
        n_alive = n_total - n_cashed - n_dead

        banner_bg = (
            "linear-gradient(135deg, #064E3B 0%, #0F172A 100%)" if (n_cashed == n_total and n_total > 0)
            else ("linear-gradient(135deg, #450A0A 0%, #0F172A 100%)" if n_dead > 0 else "linear-gradient(135deg, #0F172A 0%, #1E293B 100%)")
        )
        banner_border = "#00E676" if (n_cashed == n_total and n_total > 0) else ("#F87171" if n_dead > 0 else "#38BDF8")
        ticket_headline = (
            "🎉 PARLAY CASHED!" if (n_cashed == n_total and n_total > 0)
            else (f"💀 {n_dead} Leg{'s' if n_dead > 1 else ''} Missed" if n_dead > 0 else "🔥 TICKET ALIVE — SWEAT ON!")
        )

        st.markdown(
            f"""
            <div class="sb-card" style="padding:14px 16px; border:1px solid {banner_border}; background:{banner_bg}; margin-bottom:12px;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                    <div style="font-size:1.08rem; font-weight:900; color:#F8FAFC;">{ticket_headline}</div>
                    <div style="font-size:0.84rem; font-weight:800; color:#CBD5E1;">
                        ✅ {n_cashed}/{n_total} Cashed &nbsp;•&nbsp; ⏳ {n_alive} Active &nbsp;•&nbsp; ❌ {n_dead} Missed
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        for ev_row in evals:
            pct_w = max(0.0, min(100.0, float(ev_row["pct"])))
            st.markdown(
                f"""
                <div class="sb-card" style="padding:12px 14px; margin-bottom:9px; border-left:4px solid {ev_row['color']};">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
                        <div style="font-weight:800; color:#F8FAFC; font-size:0.92rem;">{html.escape(ev_row['label'])}</div>
                        <span style="background:rgba(15,23,42,0.9); border:1px solid {ev_row['color']}; color:{ev_row['color']}; border-radius:999px; padding:2px 9px; font-size:0.72rem; font-weight:900; white-space:nowrap;">
                            {ev_row['status']}
                        </span>
                    </div>
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-top:5px; font-size:0.80rem; color:#CBD5E1;">
                        <span><b>{html.escape(ev_row['cur_txt'])}</b> &nbsp;•&nbsp; {html.escape(ev_row['target_txt'])}</span>
                        <span style="color:#94A3B8; font-size:0.74rem;">{html.escape(ev_row['game_detail'])}</span>
                    </div>
                    <div style="height:7px; background:#1E293B; border-radius:999px; overflow:hidden; margin-top:7px;">
                        <div style="width:{pct_w:.1f}%; height:100%; background:{ev_row['color']}; border-radius:999px;"></div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.divider()

    # --- SECTION 2: LIVE NFL SCOREBOARD ---
    with st.expander(f"📺 Live Week {selected_week} NFL Scoreboard ({len(sb_events)} games)", expanded=(len(legs) == 0)):
        if not sb_events:
            st.caption("No ESPN scoreboard games found for this week.")
        else:
            for e in sb_events:
                st_col = "#00E676" if e["state"] == "in" else ("#94A3B8" if e["state"] == "pre" else "#38BDF8")
                rz_badge = " <span style='color:#F87171; font-weight:900;'>• 🔴 RED ZONE</span>" if e["is_rz"] else ""
                poss_a = " 🏈" if e["poss"] == e["away"] else ""
                poss_h = " 🏈" if e["poss"] == e["home"] else ""
                st.markdown(
                    f"""
                    <div class="sb-card" style="padding:9px 12px; margin-bottom:6px; display:flex; justify-content:space-between; align-items:center; gap:8px;">
                        <div style="font-size:0.86rem; font-weight:800; color:#F8FAFC;">
                            {e['away']}{poss_a} <span style="color:#38BDF8;">{e['away_score']}</span>
                            &nbsp;@&nbsp;
                            {e['home']}{poss_h} <span style="color:#38BDF8;">{e['home_score']}</span>
                            <span style="color:#94A3B8; font-weight:600; font-size:0.76rem;"> {html.escape(e['down_dist'])}</span>{rz_badge}
                        </div>
                        <span style="color:{st_col}; font-size:0.75rem; font-weight:800; white-space:nowrap;">
                            {html.escape(e['detail'])}
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )