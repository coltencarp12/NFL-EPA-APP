import html
import streamlit as st
import numpy as np

from colten_engine import (
    SEASON,
    DEFAULT_WEIGHTS,
    WEIGHT_KEYS,
    ALL_PROP_CATEGORIES,
    weights_to_tuple,
    norm_cdf,
    poisson_ge_1,
    poisson_ge_2,
    prob_to_american,
    format_odds,
    american_to_decimal,
    decimal_to_american,
    american_to_implied_prob,
    get_season_weeks,
    compute_week_bundle,
    prop_slider_bounds,
    reprice_prop_leg,
)
from colten_parlays import (
    generate_studio_parlays,
    analyze_slip_correlations,
    compute_kelly_sizing,
    run_walkforward_backtest,
    apply_custom_lines_to_pool,
    filter_parlay_pool,
    enforce_sgp_rules_on_studio,
)
from colten_ui import (
    inject_sportsbook_css,
    render_sticky_brand_header,
    clean_ui_text,
    team_logo_html,
    player_visual_html,
    last5_chart_html,
    render_sticky_bottom_nav,
    render_game_card_html,
    render_factor_popovers,
    render_hidden_players_bar,
    render_game_logo_picker,
    render_team_logo_picker,
    render_parlay_card,
    open_game_center_dialog,
)
from colten_guide import (
    render_welcome_home,
    render_field_guide,
    render_view_tip,
)
from colten_sim import render_game_sim_view
from colten_sweat import render_sweat_tracker_view
from colten_quant import DEFAULT_QUANT_CFG, enhance_bundle_with_quant
from colten_quant_ui import render_quant_pro_panel


def _clean_html(raw: str) -> str:
    """Strips blank lines and leading indentation so Streamlit never renders HTML as a code block."""
    return "\n".join(line.strip() for line in str(raw).splitlines() if line.strip())


def _sort_games_chronologically(games: list[dict]) -> list[dict]:
    """Orders games by actual kickoff date and time so the next game up is always first."""
    def _ko_key(g: dict):
        gday = str(g.get("gameday") or "9999-99-99").strip()[:10]
        raw_t = str(g.get("gametime") or "99:99").strip()
        if ":" in raw_t:
            parts = raw_t.split(":")
            try:
                t_norm = f"{int(parts[0]):02d}:{int(parts[1][:2]):02d}"
            except Exception:
                t_norm = "99:99"
        else:
            t_norm = "99:99"
        return (gday, t_norm, str(g.get("matchup") or ""))

    return sorted(games or [], key=_ko_key)


def inject_app_polish_css():
    st.markdown(
        _clean_html(
            """
            <style>
            .tier-pill-grid {
                display: grid;
                grid-template-columns: repeat(3, 1fr);
                gap: 8px;
                margin: 8px 0 12px 0;
            }
            @media (max-width: 640px) {
                .tier-pill-grid { grid-template-columns: 1fr; }
            }
            .tier-pill-card {
                background: rgba(15, 23, 42, 0.85);
                border: 1px solid rgba(148, 163, 184, 0.22);
                border-radius: 10px;
                padding: 9px 11px;
                font-size: 0.79rem;
                color: #CBD5E1;
                line-height: 1.35;
            }
            .tier-pill-card strong {
                display: block;
                font-size: 0.85rem;
                margin-bottom: 2px;
            }
            .week-pill {
                text-align: center;
                padding: 6px 10px;
                border-radius: 10px;
                background: linear-gradient(180deg, #111C2F 0%, #0B1220 100%);
                border: 1px solid rgba(0, 230, 118, 0.30);
                font-family: 'Barlow Condensed', 'Inter', sans-serif;
                font-size: 1.12rem;
                font-weight: 900;
                letter-spacing: 0.06em;
                color: #F8FAFC;
            }
            .opt-notice-card {
                background: linear-gradient(135deg, rgba(14, 34, 58, 0.90) 0%, rgba(15, 23, 42, 0.96) 100%);
                border: 1px solid rgba(56, 189, 248, 0.45);
                border-left: 4px solid #38BDF8;
                border-radius: 12px;
                padding: 11px 14px;
                margin-bottom: 8px;
            }
            </style>
            """
        ),
        unsafe_allow_html=True,
    )


# =========================================================
# 1. PAGE CONFIG & THEME
# =========================================================
st.set_page_config(
    page_title="4th & Edge • NFL",
    page_icon=":material/sports_football:",
    layout="wide",
    initial_sidebar_state="collapsed",
)
inject_sportsbook_css()
inject_app_polish_css()

# =========================================================
# 2. SESSION STATE & INSTANT CALLBACKS
# =========================================================
for k, default_val in [
    ("slip", {}),
    ("hidden_players", {}),
    ("active_nav", "🏈 Games"),
    ("parlay_scope", "Full Week"),
    ("parlay_mix", "All Markets"),
    ("bankroll", 250.0),
    ("custom_lines", {}),
    ("line_reset_ver", 0),
    ("show_welcome", True),
    ("tour_step", 0),
    ("player_swaps", {}),
    ("excluded_legs", {}),
    ("fd_sgp_rules", True),
    ("whole_scores", False),
    ("dismiss_opt_banner", False),
    ("quant_cfg", dict(DEFAULT_QUANT_CFG)),
]:
    if k not in st.session_state:
        st.session_state[k] = default_val

for wk in WEIGHT_KEYS:
    sk = f"w_{wk}"
    if sk not in st.session_state:
        st.session_state[sk] = DEFAULT_WEIGHTS[wk]


def get_active_weights() -> dict:
    return {k: float(st.session_state.get(f"w_{k}", DEFAULT_WEIGHTS[k])) for k in WEIGHT_KEYS}


def weights_are_custom(w: dict) -> bool:
    return any(abs(float(w[k]) - float(DEFAULT_WEIGHTS[k])) > 1e-4 for k in WEIGHT_KEYS)


def reset_weights_to_canonical():
    for k in WEIGHT_KEYS:
        st.session_state[f"w_{k}"] = DEFAULT_WEIGHTS[k]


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


def enter_main_app():
    st.session_state.show_welcome = False
    st.session_state.active_nav = "🏈 Games"


def open_guide_page():
    st.session_state.show_welcome = False
    st.session_state.active_nav = "📖 Guide"


def open_lab_page():
    st.session_state.show_welcome = False
    st.session_state.active_nav = "🧪 Lab"


def open_welcome_tour():
    st.session_state.show_welcome = True
    st.session_state.tour_step = 0


def open_sim_page(matchup: str | None = None):
    st.session_state.show_welcome = False
    if matchup:
        st.session_state.sim_matchup = matchup
        st.session_state.sim_roll_idx = 0
    st.session_state.active_nav = "🎮 Sim"


def open_sweat_page():
    st.session_state.show_welcome = False
    st.session_state.active_nav = "🔥 Sweat"


def dismiss_opt_banner():
    st.session_state.dismiss_opt_banner = True


def on_line_slider_change(ckey: str, wkey: str):
    new_val = float(st.session_state[wkey])
    st.session_state.custom_lines[ckey] = new_val
    for lid, sleg in list(st.session_state.slip.items()):
        if sleg.get("conflict_key") == ckey and sleg.get("prop_meta"):
            st.session_state.slip[lid] = reprice_prop_leg(sleg, new_val)


def reset_custom_lines():
    st.session_state.custom_lines = {}
    st.session_state.line_reset_ver += 1
    for lid, sleg in list(st.session_state.slip.items()):
        if sleg.get("prop_meta"):
            st.session_state.slip[lid] = reprice_prop_leg(sleg, sleg["prop_meta"]["est_line"])


def apply_player_swap(team: str, pos: str, out_pid: str, out_name: str, in_pid: str, in_name: str, scale: float):
    skey = f"{team}_{pos}_{out_pid or in_pid}"
    st.session_state.player_swaps[skey] = {
        "team": team,
        "pos": pos,
        "out_pid": out_pid,
        "out_name": out_name,
        "in_pid": in_pid,
        "in_name": in_name,
        "scale": float(scale),
    }


def remove_player_swap(skey: str):
    st.session_state.player_swaps.pop(skey, None)


def clear_all_swaps():
    st.session_state.player_swaps = {}


def render_swap_control_panel(bundle: dict, default_teams: list[str], prefix: str):
    swap_notes = bundle.get("swap_notes", [])
    team_rosters = bundle.get("team_rosters", {})

    if swap_notes:
        parts = []
        for sn in swap_notes:
            tag = "Auto Injury" if sn["source"] == "Auto ESPN Injury" else "Manual"
            est = f" • {int(round(sn['scale']*100))}% role" if sn["synthesized"] else ""
            parts.append(f"**{sn['team']} ({sn['pos']}):** {sn['out_name']} -> **{sn['in_name']}** ({tag}{est})")
        st.info("**Active Starter Swaps:** " + "  |  ".join(parts))

    if not team_rosters:
        return

    with st.expander("Swap Injured Starter / Backup", icon=":material/swap_horiz:", expanded=False):
        st.caption(
            "Injured starters listed as Out or IR are removed automatically. "
            "Use this panel anytime for late scratches at QB, RB, WR, or TE."
        )
        all_tms = sorted(team_rosters.keys())
        prioritized = [t for t in default_teams if t in team_rosters] + [t for t in all_tms if t not in default_teams]

        sc1, sc2 = st.columns([1.2, 1.0])
        with sc1:
            sel_tm = st.selectbox("Team", options=prioritized, key=f"sw_tm_{prefix}")
        with sc2:
            sel_pos = st.selectbox("Position", options=["QB", "RB", "WR", "TE"], key=f"sw_pos_{prefix}")

        pos_players = [p for p in team_rosters.get(sel_tm, []) if p["pos"] == sel_pos]
        if len(pos_players) < 2:
            st.caption(f"Only {len(pos_players)} active {sel_pos} found on {sel_tm}'s roster.")
        else:
            p_labels = {p["pid"]: f"{p['player']} (#{p['jersey']})" if p["jersey"] else p["player"] for p in pos_players}
            pids = [p["pid"] for p in pos_players]

            sc3, sc4 = st.columns(2)
            with sc3:
                out_pid = st.selectbox("Player Going Out", options=pids, format_func=lambda x: p_labels[x], key=f"sw_out_{prefix}_{sel_tm}_{sel_pos}")
            with sc4:
                in_opts = [p for p in pids if p != out_pid]
                in_pid = st.selectbox("Replacement Coming In", options=in_opts, format_func=lambda x: p_labels[x], key=f"sw_in_{prefix}_{sel_tm}_{sel_pos}")

            scale_pct = st.slider(
                "Backup Workload Share (if replacement has under 2 games)",
                min_value=65,
                max_value=110,
                value=88,
                step=1,
                format="%d%%",
                key=f"sw_sc_{prefix}_{sel_tm}_{sel_pos}",
            )

            out_nm = next((p["player"] for p in pos_players if p["pid"] == out_pid), out_pid)
            in_nm = next((p["player"] for p in pos_players if p["pid"] == in_pid), in_pid)
            st.button(
                f"Swap {out_nm} -> {in_nm}",
                icon=":material/swap_horiz:",
                key=f"sw_go_{prefix}_{sel_tm}_{sel_pos}",
                type="primary",
                use_container_width=True,
                on_click=apply_player_swap,
                args=(sel_tm, sel_pos, out_pid, out_nm, in_pid, in_nm, scale_pct / 100.0),
            )

        if st.session_state.player_swaps:
            st.markdown("**Your Manual Swaps:**")
            for skey, sv in list(st.session_state.player_swaps.items()):
                rc1, rc2 = st.columns([3.5, 1.0])
                with rc1:
                    st.caption(f"**{sv['team']} {sv['pos']}:** {sv['out_name']} -> **{sv['in_name']}** ({int(round(sv['scale']*100))}% role)")
                with rc2:
                    st.button("Undo", icon=":material/undo:", key=f"sw_rm_{prefix}_{skey}", use_container_width=True, on_click=remove_player_swap, args=(skey,))
            st.button("Clear All Manual Swaps", icon=":material/replay:", key=f"sw_clr_{prefix}", use_container_width=True, on_click=clear_all_swaps)


def render_custom_lines_bar(prefix: str):
    n_cust = len(st.session_state.custom_lines)
    if n_cust == 0:
        return
    c1, c2 = st.columns([3.0, 1.4])
    with c1:
        st.info(f"**{n_cust} custom sportsbook line{'s' if n_cust > 1 else ''} active** — synced across Props, Parlays & Bet Slip.")
    with c2:
        st.button("Reset Lines", icon=":material/replay:", key=f"{prefix}_rst_lines", use_container_width=True, on_click=reset_custom_lines)


def exclude_parlay_leg(ckey: str, label: str):
    st.session_state.excluded_legs[ckey] = label


def restore_parlay_leg(ckey: str):
    st.session_state.excluded_legs.pop(ckey, None)


def restore_all_excluded_legs():
    st.session_state.excluded_legs = {}


def render_excluded_legs_bar(prefix: str):
    excl = st.session_state.excluded_legs
    if not excl:
        return
    c1, c2 = st.columns([3.0, 1.4])
    with c1:
        st.warning(f"**{len(excl)} pick{'s' if len(excl) > 1 else ''} swapped out** — parlays automatically grabbed the next-best pick.")
    with c2:
        st.button("Restore All", icon=":material/replay:", key=f"{prefix}_rst_excl", use_container_width=True, on_click=restore_all_excluded_legs)
    with st.expander(f"View / Restore Swapped-Out Picks ({len(excl)})", expanded=False):
        for idx, (ckey, lbl) in enumerate(list(excl.items())):
            rc1, rc2 = st.columns([3.4, 1.0])
            with rc1:
                st.caption(clean_ui_text(lbl))
            with rc2:
                st.button("Undo", icon=":material/undo:", key=f"{prefix}_unex_{idx}_{ckey}", use_container_width=True, on_click=restore_parlay_leg, args=(ckey,))


def render_parlay_line_tuner(legs: list[dict], prefix: str):
    if not legs:
        return
    allow_swap = (prefix != "slip")
    prop_legs = [l for l in legs if l.get("prop_meta")]
    if not allow_swap and not prop_legs:
        return

    ver = st.session_state.line_reset_ver
    exp_title = (
        f"Adjust Lines or Swap Out a Pick ({len(legs)} legs)"
        if allow_swap
        else f"Match Your Sportsbook's Lines ({len(prop_legs)} props)"
    )
    with st.expander(exp_title, icon=":material/tune:", expanded=False):
        if allow_swap:
            st.caption("Tap Swap on any pick to auto-replace it, or slide a line to match your sportsbook.")
        else:
            st.caption("Slide any line to match your sportsbook — Win Chance and Fair Odds update immediately.")

        seen_sl = set()
        items = legs if allow_swap else prop_legs
        for idx, leg in enumerate(items):
            ckey = leg.get("conflict_key", leg.get("id", f"leg_{idx}"))
            meta = leg.get("prop_meta")

            if allow_swap:
                lc1, lc2 = st.columns([3.3, 1.1])
                with lc1:
                    st.markdown(
                        _clean_html(
                            f"""
                            <div style="font-size:0.84rem; font-weight:700; color:#F8FAFC; line-height:1.25;">{html.escape(clean_ui_text(leg.get('label', '')))}</div>
                            <div style="font-size:0.74rem; color:#94A3B8;">{html.escape(str(leg.get('game', '')))} • {float(leg.get('model_prob', 0.0))*100:.0f}% win chance</div>
                            """
                        ),
                        unsafe_allow_html=True,
                    )
                with lc2:
                    st.button(
                        "Swap",
                        icon=":material/swap_horiz:",
                        key=f"swp_{prefix}_{idx}_{ckey}",
                        use_container_width=True,
                        on_click=exclude_parlay_leg,
                        args=(ckey, clean_ui_text(leg.get("label", ckey))),
                    )

            if meta and ckey not in seen_sl:
                seen_sl.add(ckey)
                cur_val = float(st.session_state.custom_lines.get(ckey, meta["est_line"]))
                lo, hi, step = prop_slider_bounds(meta, cur_val)
                wkey = f"tun_{prefix}_{ckey}_v{ver}"
                st.slider(
                    f"{meta['player']} • {clean_ui_text(meta['prop_label'])} (Proj: {meta['proj']:.1f})",
                    min_value=lo,
                    max_value=hi,
                    value=cur_val,
                    step=step,
                    key=wkey,
                    on_change=on_line_slider_change,
                    args=(ckey, wkey),
                )


def safe_metric(label: str, value: str, delta: str | None = None, spark: list | None = None):
    if spark and len(spark) >= 2:
        try:
            st.metric(label, value, delta=delta, chart_data=spark, chart_type="line")
            return
        except TypeError:
            pass
    st.metric(label, value, delta=delta)


# =========================================================
# 3. WELCOME SCREEN OR LOAD WEEKLY BUNDLE
# =========================================================
active_weights = get_active_weights()
w_tuple = weights_to_tuple(active_weights)
is_custom_w = weights_are_custom(active_weights)

if st.session_state.show_welcome:
    render_sticky_brand_header(week_num=None, is_custom_w=False)
    render_welcome_home(enter_main_app, open_guide_page, open_lab_page)
    st.stop()

with st.spinner("Loading 4th & Edge NFL Slate..."):
    all_weeks, default_week = get_season_weeks(SEASON)
    if "selected_week" not in st.session_state or st.session_state.selected_week not in all_weeks:
        st.session_state.selected_week = default_week
    if "weights" in st.session_state and isinstance(st.session_state.weights, dict):
        _w_dict = {k: st.session_state.weights.get(k, DEFAULT_WEIGHTS[k]) for k in WEIGHT_KEYS}
    else:
        _w_dict = {
            k: st.session_state.get(f"w_{k}", st.session_state.get(f"wt_{k}", DEFAULT_WEIGHTS[k]))
            for k in WEIGHT_KEYS
        }
    weights_tuple = weights_to_tuple(_w_dict)
    swaps_tuple = tuple(
        sorted(
            (v["team"], v["out_pid"], v["in_pid"], round(float(v["scale"]), 2))
            for v in st.session_state.player_swaps.values()
        )
    )
    bundle = compute_week_bundle(SEASON, st.session_state.selected_week, weights_tuple, swaps_tuple)
    bundle = enhance_bundle_with_quant(
        bundle,
        SEASON,
        st.session_state.selected_week,
        st.session_state.hidden_players,
        st.session_state.custom_lines,
        st.session_state.quant_cfg,
    )

team_meta = bundle["team_meta"]
games_list = _sort_games_chronologically(bundle["games_list"])
props_by_game = bundle["props_by_game"]
td_scorers_by_game = bundle["td_scorers_by_game"]
td_combos_by_game = bundle["td_combos_by_game"]
first_drive_by_game = bundle["first_drive_by_game"]
hidden_ids = set(st.session_state.hidden_players.keys())
active_view = st.session_state.active_nav or "🏈 Games"

# =========================================================
# 4. STICKY TOP LOGO BAR, TOP UTILITY ROW & WEEK SELECTOR
# =========================================================
render_sticky_brand_header(st.session_state.selected_week, is_custom_w=is_custom_w)

if is_custom_w:
    wb1, wb2 = st.columns([3.0, 1.6])
    with wb1:
        st.warning("**Custom Lab Weights Active** — projections currently differ from standard 4th & Edge.")
    with wb2:
        st.button(
            "Reset Model",
            icon=":material/replay:",
            key="top_reset_w",
            type="primary",
            use_container_width=True,
            on_click=reset_weights_to_canonical,
        )


def force_refresh_weather():
    import colten_engine
    if hasattr(colten_engine, "_ESPN_INJ_CACHE"):
        colten_engine._ESPN_INJ_CACHE = (0.0, {})
    if hasattr(colten_engine, "_WX_TTL_CACHE"):
        colten_engine._WX_TTL_CACHE.clear()
    if hasattr(colten_engine, "_REF_TTL_CACHE"):
        colten_engine._REF_TTL_CACHE.clear()
    if hasattr(colten_engine, "_ESPN_ODDS_CACHE"):
        colten_engine._ESPN_ODDS_CACHE.clear()
    st.cache_data.clear()
    st.cache_resource.clear()


# Top Utility Row (Game Sim lives exclusively in the bottom bar now)
tb1, tb2, tb3 = st.columns(3)
with tb1:
    is_sweat = (active_view == "🔥 Sweat")
    st.button(
        "Live Sweat",
        icon=":material/local_fire_department:",
        key="top_sweat_btn",
        type="primary" if is_sweat else "secondary",
        use_container_width=True,
        on_click=enter_main_app if is_sweat else open_sweat_page,
    )
with tb2:
    is_guide = (active_view == "📖 Guide")
    st.button(
        "Playbook",
        icon=":material/menu_book:",
        key="top_guide_btn",
        type="primary" if is_guide else "secondary",
        use_container_width=True,
        on_click=enter_main_app if is_guide else open_guide_page,
    )
with tb3:
    st.button(
        "Welcome",
        icon=":material/home:",
        key="top_tour_btn",
        use_container_width=True,
        on_click=open_welcome_tour,
    )

# Week Selector + Refresh
wk_idx = all_weeks.index(st.session_state.selected_week)
wc1, wc2, wc3, wc4 = st.columns([1.0, 1.8, 1.0, 0.7])
with wc1:
    st.button(
        "Prev",
        icon=":material/chevron_left:",
        key="wk_prev",
        use_container_width=True,
        disabled=(wk_idx == 0),
        on_click=shift_week,
        args=(all_weeks[max(0, wk_idx - 1)],),
    )
with wc2:
    st.markdown(
        f"<div class='week-pill'>2026 NFL • WEEK {st.session_state.selected_week}</div>",
        unsafe_allow_html=True,
    )
with wc3:
    st.button(
        "Next",
        icon=":material/chevron_right:",
        key="wk_next",
        use_container_width=True,
        disabled=(wk_idx == len(all_weeks) - 1),
        on_click=shift_week,
        args=(all_weeks[min(len(all_weeks) - 1, wk_idx + 1)],),
    )
with wc4:
    st.button(
        "",
        icon=":material/refresh:",
        key="wx_refresh_btn",
        help="Refresh live weather, injuries & weekly lines",
        use_container_width=True,
        on_click=force_refresh_weather,
    )

if "Live Weather" not in bundle["filter_note"]:
    import colten_engine
    wx_diag = getattr(colten_engine, "_LAST_WX_NOTE", "")
    if wx_diag:
        st.caption(f"Weather status: {clean_ui_text(wx_diag)}")

# Floating Active Bet Slip Strip
slip_count = len(st.session_state.slip)
if slip_count > 0 and active_view != "🎫 Bet Slip":
    slip_prob = float(np.prod([float(l.get("model_prob", 0.5)) for l in st.session_state.slip.values()]))
    slip_fair = prob_to_american(slip_prob)
    sc1, sc2 = st.columns([3, 1.3])
    with sc1:
        st.markdown(
            _clean_html(
                f"""
                <div class="slip-strip">
                    <span style="color:#00E676; font-weight:800;">{slip_count}-Leg Ticket Active</span><br/>
                    <span style="color:#CBD5E1; font-size:0.79rem;">4th &amp; Edge Win Chance: <b>{slip_prob*100:.1f}%</b> • Fair Odds: <b>{format_odds(slip_fair)}</b></span>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
    with sc2:
        st.button(
            "Open Slip",
            icon=":material/confirmation_number:",
            key="top_open_slip",
            type="primary",
            use_container_width=True,
            on_click=set_nav,
            args=("🎫 Bet Slip",),
        )

# =========================================================
# VIEW: PLAYBOOK / SIM / SWEAT
# =========================================================
if active_view == "📖 Guide":
    render_field_guide(enter_main_app, open_welcome_tour)

elif active_view == "🎮 Sim":
    render_view_tip("🎮 Sim")
    render_game_sim_view(
        bundle,
        games_list,
        team_meta,
        st.session_state.hidden_players,
        st.session_state.custom_lines,
        enter_main_app,
        load_parlay_to_slip,
    )

elif active_view == "🔥 Sweat":
    render_sweat_tracker_view(
        st.session_state.selected_week,
        st.session_state.slip,
        team_meta,
        enter_main_app,
    )

# =========================================================
# VIEW 1: GAMES (CHRONOLOGICAL + EXPANDABLE LINES/FACTORS + WHOLE SCORES)
# =========================================================
elif active_view == "🏈 Games":
    # Noticeable, optional Lab Optimizer recommendation banner for new/unoptimized sessions
    has_optimized = bool(st.session_state.get("quant_opt_result"))
    if not st.session_state.dismiss_opt_banner and not has_optimized:
        st.markdown(
            _clean_html(
                """
                <div class="opt-notice-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
                        <div style="font-weight:900; color:#F8FAFC; font-size:0.90rem;">
                            Sharpen Your Model in the Lab (Optional)
                        </div>
                        <span style="background:rgba(56,189,248,0.16); color:#38BDF8; border:1px solid rgba(56,189,248,0.45); border-radius:999px; padding:1px 8px; font-size:0.67rem; font-weight:800;">
                            AUTO-OPTIMIZE
                        </span>
                    </div>
                    <div style="color:#CBD5E1; font-size:0.79rem; margin-top:4px; line-height:1.42;">
                        4th &amp; Edge loads with baseline weights. Open the <b>Lab</b> and run the <b>Auto Log-Loss Optimizer</b> to calibrate probabilities against this season's completed games — it automatically updates Games, Props, and the Simulator.
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
        ob1, ob2 = st.columns([2.2, 1.0])
        with ob1:
            st.button(
                "Go to Lab & Auto-Optimize",
                icon=":material/science:",
                key="gm_goto_lab_opt",
                type="primary",
                use_container_width=True,
                on_click=open_lab_page,
            )
        with ob2:
            st.button(
                "Dismiss",
                icon=":material/close:",
                key="gm_dismiss_opt",
                use_container_width=True,
                on_click=dismiss_opt_banner,
            )

    # Compact Controls Bar: Tips popover + Whole-Number Score Toggle
    gc_tips, gc_fmt = st.columns([1.1, 2.3])
    with gc_tips:
        render_view_tip("🏈 Games")
    with gc_fmt:
        whole_nums = st.toggle(
            "Whole-Number Scores",
            key="whole_scores",
            help="Switch projected scores and totals between exact decimals and rounded whole numbers.",
        )

    with st.expander("How 4th & Edge Picks Winners", icon=":material/info:", expanded=False):
        st.markdown(
            """
            - **Real Team Strength:** Grades every offense and defense based on who they played, giving more weight to recent games and ignoring blowout garbage time.
            - **Game-Day Conditions:** Checks kickoff wind, rain, snow, cold weather, cross-country travel, and altitude.
            - **Matchup Details:** Compares pass-blockers vs. pass-rushers, red-zone scoring, referees, and rest days — blended with market lines so fluke stats don't skew picks.
            - **Expand any matchup** to tap lines onto your Bet Slip or click any factor badge (Trenches, ST, Pace) to see what it means.
            """
        )

    if not games_list:
        st.info("No games found for this week.")
    else:
        for g in games_list:
            st.markdown(
                render_game_card_html(g, team_meta, whole_numbers=bool(whole_nums)),
                unsafe_allow_html=True,
            )

            # Game Center & Watch Game Sim stay directly accessible outside the dropdown
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Game Center", icon=":material/analytics:", key=f"deep_{g['matchup']}", use_container_width=True):
                    open_game_center_dialog(g, team_meta, bundle["legs_by_game"].get(g["matchup"], []), hidden_ids, toggle_leg)
            with b2:
                st.button(
                    "Watch Game Sim",
                    icon=":material/sports_esports:",
                    key=f"sim_launch_{g['matchup']}",
                    use_container_width=True,
                    on_click=open_sim_page,
                    args=(g["matchup"],),
                )

            # Expandable Drawer for Factors & Spread / ML / O/U Picks
            with st.expander(f"Lines & Matchup Factors — {g['away']} @ {g['home']}", icon=":material/expand_more:", expanded=False):
                render_factor_popovers(g.get("factors", []), g["matchup"])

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
# VIEW 2: PROPS (JERSEYS ONLY + EMOJI-FREE CATEGORIES + L5 BARS)
# =========================================================
elif active_view == "🎯 Props":
    render_view_tip("🎯 Props")

    if not games_list:
        st.info("No games available for this week.")
    else:
        render_hidden_players_bar(st.session_state.hidden_players, "props", unhide_player, unhide_all_players)
        render_custom_lines_bar("props")
        render_swap_control_panel(bundle, [], "props")

        st.markdown("**1. Pick a Game**")
        cur_g = render_game_logo_picker(games_list, team_meta, "prop_game", "props", set_state_val)
        cur_game = cur_g["matchup"]

        if "prop_cat" not in st.session_state or st.session_state.prop_cat not in ALL_PROP_CATEGORIES:
            st.session_state.prop_cat = ALL_PROP_CATEGORIES[0]

        st.markdown("**2. Pick a Stat Category**")
        sel_cat = st.pills(
            "Category",
            options=ALL_PROP_CATEGORIES,
            default=st.session_state.prop_cat,
            format_func=clean_ui_text,
            selection_mode="single",
            label_visibility="collapsed",
        )
        if sel_cat is not None:
            st.session_state.prop_cat = sel_cat
        cur_cat = st.session_state.prop_cat
        clean_cat = clean_ui_text(cur_cat)

        # --- ANYTIME TD ---
        if cur_cat == "🔥 Anytime TD":
            td_rows = [t for t in td_scorers_by_game.get(cur_game, []) if t["player_id"] not in hidden_ids]
            if not td_rows:
                st.info("No active TD scorers found for this game.")
            else:
                st.caption("Green bars show recent games where the player scored at least 1 touchdown.")
                for tc in td_rows[:12]:
                    vis = player_visual_html(tc["headshot"], tc["jersey"], tc["team"], team_meta)
                    tlogo = team_logo_html(tc["team"], team_meta, "team-logo-sm")
                    adj_c = "#00E676" if tc["mult_pct"] >= 0 else "#F87171"
                    l5_html = last5_chart_html(tc.get("last5_vals", []), tc.get("last5_lbls", []), 0.5, is_td=True)

                    hc1, hc2 = st.columns([4.4, 1.0])
                    with hc1:
                        st.markdown(
                            _clean_html(
                                f"""
                                <div class="sb-card" style="padding:10px 12px; margin-bottom:4px;">
                                    <div style="display:flex; align-items:center; gap:11px;">
                                        {vis}
                                        <div style="flex:1; min-width:0;">
                                            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
                                                <div style="font-weight:800; color:#F8FAFC; font-size:0.96rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(tc['player'])}</div>
                                                <span style="color:{adj_c}; font-weight:700; font-size:0.75rem; white-space:nowrap;">Matchup {tc['mult_pct']:+.1f}%</span>
                                            </div>
                                            <div style="font-size:0.78rem; color:#94A3B8; margin-top:2px;">{tlogo} {tc['role_tag']} vs {tc['opp']} • {tc['total_tds']} TDs in {tc['games_played']} gms</div>
                                            <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">Expected TDs: <b style="color:#00E676;">{tc['lam']:.2f}</b> • Fair Odds: <b>{format_odds(prob_to_american(tc['p_atd']))}</b></div>
                                        </div>
                                    </div>
                                    {l5_html}
                                </div>
                                """
                            ),
                            unsafe_allow_html=True,
                        )
                    with hc2:
                        st.button("Hide", icon=":material/visibility_off:", key=f"hide_atd_{tc['player_id']}", use_container_width=True, on_click=hide_player, args=(tc["player_id"], tc["player"]))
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
                    v1 = player_visual_html(p1["headshot"], p1["jersey"], p1["team"], team_meta)
                    v2 = player_visual_html(p2["headshot"], p2["jersey"], p2["team"], team_meta)
                    l1 = team_logo_html(p1["team"], team_meta, "team-logo-sm")
                    l2 = team_logo_html(p2["team"], team_meta, "team-logo-sm")
                    st.markdown(
                        _clean_html(
                            f"""
                            <div class="sb-card" style="padding:11px 13px;">
                                <div style="display:flex; align-items:center; justify-content:space-between; gap:8px;">
                                    <div style="display:flex; align-items:center; gap:8px;">{v1}<span style="color:#00E676; font-weight:900; font-size:1.1rem;">+</span>{v2}</div>
                                    <span class="edge-badge-mild">{html.escape(clean_ui_text(cc['tag']))}</span>
                                </div>
                                <div style="font-weight:800; color:#F8FAFC; font-size:0.95rem; margin-top:7px;">{l1} {html.escape(p1['player'])} + {l2} {html.escape(p2['player'])}</div>
                                <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">Combined Expected TDs: <b style="color:#00E676;">{cc['lam_sum']:.2f}</b> • 2+ Fair: <b>{format_odds(prob_to_american(cc['p_comb_2']))}</b></div>
                            </div>
                            """
                        ),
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
            st.markdown("#### Team Opening Drive")
            for tc in fd_data["teams"]:
                tlogo = team_logo_html(tc["team"], team_meta, "team-logo-md")
                st.markdown(
                    _clean_html(
                        f"""
                        <div class="sb-card" style="padding:10px 12px;">
                            <div class="sb-teams-inline">{tlogo} <span>{tc['team']} Opening Drive (vs {tc['opp']})</span></div>
                            <div style="font-size:0.80rem; color:#CBD5E1; margin-top:4px;">
                                2026 Score Rate: <b>{tc['off_sc']*100:.0f}%</b> vs {tc['opp']} Allowed <b>{tc['def_sc']*100:.0f}%</b>
                                • Model Score: <b style="color:#00E676;">{tc['p_score']*100:.0f}%</b> • TD: <b style="color:#38BDF8;">{tc['p_td']*100:.0f}%</b>
                            </div>
                        </div>
                        """
                    ),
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
                st.markdown("#### QB 1st Drive Passing Yards")
                for qc in qbs_fd:
                    vis = player_visual_html(qc["headshot"], qc["jersey"], qc["team"], team_meta)
                    tlogo = team_logo_html(qc["team"], team_meta, "team-logo-sm")
                    hc1, hc2 = st.columns([4.4, 1.0])
                    with hc1:
                        st.markdown(
                            _clean_html(
                                f"""
                                <div class="sb-card" style="padding:10px 12px; display:flex; align-items:center; gap:11px; margin-bottom:4px;">
                                    {vis}
                                    <div style="flex:1;">
                                        <div style="font-weight:800; color:#F8FAFC; font-size:0.95rem;">{html.escape(qc['player'])}</div>
                                        <div style="font-size:0.78rem; color:#94A3B8; margin-top:2px;">{tlogo} QB1 vs {qc['opp']}</div>
                                        <div style="font-size:0.80rem; color:#CBD5E1; margin-top:2px;">1st Drive Proj: <b style="color:#00E676;">{qc['proj_fd_y']:.1f} yds</b> • 2026 Avg: <b>{qc['avg_fd_y']:.1f}</b></div>
                                    </div>
                                </div>
                                """
                            ),
                            unsafe_allow_html=True,
                        )
                    with hc2:
                        st.button("Hide", icon=":material/visibility_off:", key=f"hide_fdqb_{qc['player_id']}", use_container_width=True, on_click=hide_player, args=(qc["player_id"], qc["player"]))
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
                st.markdown("#### Player 1st Drive 1+ Reception")
                for rc in recs_fd:
                    vis = player_visual_html(rc["headshot"], rc["jersey"], rc["team"], team_meta)
                    tlogo = team_logo_html(rc["team"], team_meta, "team-logo-sm")
                    hc1, hc2 = st.columns([4.4, 1.0])
                    with hc1:
                        st.markdown(
                            _clean_html(
                                f"""
                                <div class="sb-card" style="padding:10px 12px; display:flex; align-items:center; gap:11px; margin-bottom:4px;">
                                    {vis}
                                    <div style="flex:1;">
                                        <div style="font-weight:800; color:#F8FAFC; font-size:0.95rem;">{html.escape(rc['player'])}</div>
                                        <div style="font-size:0.78rem; color:#94A3B8; margin-top:2px;">{tlogo} {rc['role_tag']} vs {rc['opp']}</div>
                                        <div style="font-size:0.80rem; color:#CBD5E1; margin-top:2px;">2026 1st-Drive Catch: <b>{rc['fd_hits']}/{rc['n_g']} gms</b> • Win Chance: <b style="color:#00E676;">{rc['p_yes']*100:.0f}%</b></div>
                                    </div>
                                </div>
                                """
                            ),
                            unsafe_allow_html=True,
                        )
                    with hc2:
                        st.button("Hide", icon=":material/visibility_off:", key=f"hide_fdrec_{rc['player_id']}", use_container_width=True, on_click=hide_player, args=(rc["player_id"], rc["player"]))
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
                    ckey = pr["conflict_key"]
                    ver = st.session_state.line_reset_ver
                    cur_line = float(st.session_state.custom_lines.get(ckey, pr["est_line"]))
                    ov_leg = reprice_prop_leg(pr["over_leg"], cur_line)
                    un_leg = reprice_prop_leg(pr["under_leg"], cur_line)
                    is_tuned = ckey in st.session_state.custom_lines

                    vis = player_visual_html(pr["headshot"], pr["jersey"], pr["team"], team_meta)
                    tlogo = team_logo_html(pr["team"], team_meta, "team-logo-sm")
                    adj_c = "#00E676" if pr["mult_pct"] >= 0 else "#F87171"
                    sig_html = (
                        "<div class='factor-strip'>"
                        + "".join(f"<span class='sig-tag'>{html.escape(clean_ui_text(t))}</span>" for t in pr.get("sig_tags", []))
                        + "</div>"
                        if pr.get("sig_tags")
                        else ""
                    )
                    l5_html = last5_chart_html(pr.get("last5_vals", []), pr.get("last5_lbls", []), cur_line, is_td=False)
                    line_tag = f"<b style='color:#FACC15;'>{cur_line} (Custom)</b>" if is_tuned else f"<b>{cur_line}</b>"

                    hc1, hc2 = st.columns([4.4, 1.0])
                    with hc1:
                        st.markdown(
                            _clean_html(
                                f"""
                                <div class="sb-card" style="padding:10px 12px; margin-bottom:4px;">
                                    <div style="display:flex; align-items:center; gap:11px;">
                                        {vis}
                                        <div style="flex:1; min-width:0;">
                                            <div style="display:flex; justify-content:space-between; align-items:center; gap:6px;">
                                                <div style="font-weight:800; color:#F8FAFC; font-size:0.96rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{html.escape(pr['player'])}</div>
                                                <span style="color:{adj_c}; font-weight:700; font-size:0.75rem; white-space:nowrap;">Matchup {pr['mult_pct']:+.1f}%</span>
                                            </div>
                                            <div style="font-size:0.78rem; color:#94A3B8; margin-top:2px;">{tlogo} {pr['role_tag']} vs {pr['opp']}</div>
                                            <div style="font-size:0.80rem; color:#CBD5E1; margin-top:3px;">Projected: <b style="color:#00E676;">{pr['proj']:.1f}</b> • Last 4 Avg: <b>{pr['last4_avg']:.1f}</b> • Line: {line_tag}</div>
                                        </div>
                                    </div>
                                    {sig_html}
                                    {l5_html}
                                </div>
                                """
                            ),
                            unsafe_allow_html=True,
                        )
                    with hc2:
                        st.button("Hide", icon=":material/visibility_off:", key=f"hide_{cur_cat}_{pr['player_id']}", use_container_width=True, on_click=hide_player, args=(pr["player_id"], pr["player"]))

                    lo, hi, step = prop_slider_bounds(ov_leg["prop_meta"], cur_line)
                    wkey = f"pr_sl_{ckey}_v{ver}"
                    st.slider(
                        f"Your Sportsbook's Line ({clean_cat})",
                        min_value=lo,
                        max_value=hi,
                        value=cur_line,
                        step=step,
                        key=wkey,
                        on_change=on_line_slider_change,
                        args=(ckey, wkey),
                    )

                    pc1, pc2 = st.columns(2)
                    with pc1:
                        sel = ov_leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Over {cur_line} {format_odds(ov_leg['book_odds'])} ({ov_leg['model_prob']*100:.0f}%)", key=f"btn_{ov_leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(ov_leg,))
                    with pc2:
                        sel = un_leg["id"] in st.session_state.slip
                        st.button(f"{'✓ ' if sel else ''}Under {cur_line} {format_odds(un_leg['book_odds'])} ({un_leg['model_prob']*100:.0f}%)", key=f"btn_{un_leg['id']}", type="primary" if sel else "secondary", use_container_width=True, on_click=toggle_leg, args=(un_leg,))

                st.divider()
                st.markdown("#### Check Any Sportsbook Line")
                p_names = [p["player"] for p in prop_rows[:8]]
                if "chk_player" not in st.session_state or st.session_state.chk_player not in p_names:
                    st.session_state.chk_player = p_names[0]
                picked_p = st.pills("Pick Player", options=p_names, default=st.session_state.chk_player, selection_mode="single", label_visibility="collapsed")
                if picked_p is not None:
                    st.session_state.chk_player = picked_p

                pr_sel = next(p for p in prop_rows if p["player"] == st.session_state.chk_player)
                custom_line = st.number_input(
                    f"Enter your sportsbook's line for {pr_sel['player']} ({clean_cat})",
                    min_value=0.5,
                    value=float(pr_sel["est_line"]),
                    step=0.5,
                    key=f"chk_line_{cur_game}_{cur_cat}_{pr_sel['player_id']}",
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
                cc1.metric("4th & Edge Proj", f"{pr_sel['proj']:.1f}")
                cc2.metric("Best Side", f"{best_side} ({best_prob*100:.0f}%)")
                cc3.metric("2026 Over Rate", f"{hit_cnt}/{tot_g}", f"{(hit_cnt/tot_g)*100:.0f}%")

                st.markdown(
                    _clean_html(last5_chart_html(pr_sel.get("last5_vals", []), pr_sel.get("last5_lbls", []), custom_line, is_td=False)),
                    unsafe_allow_html=True,
                )

                custom_leg = {
                    "id": f"custom_prop_{pr_sel['player_id']}_{cur_cat}_{custom_line}_{best_side}",
                    "conflict_key": pr_sel["conflict_key"],
                    "game": cur_game,
                    "team": pr_sel["team"],
                    "player_ids": [pr_sel["player_id"]],
                    "type_group": "prop",
                    "market": clean_cat,
                    "side": best_side.lower(),
                    "label": f"{pr_sel['player']} {best_side.title()} {custom_line} {clean_cat}",
                    "model_prob": best_prob,
                    "book_odds": -115,
                    "detail": f"4th & Edge proj {pr_sel['proj']:.1f} ({best_prob*100:.0f}%)",
                }
                st.button(
                    f"Add {custom_leg['label']} to Bet Slip",
                    icon=":material/add:",
                    key=f"add_cust_{custom_leg['id']}",
                    type="primary",
                    use_container_width=True,
                    on_click=add_leg_replace_conflict,
                    args=(custom_leg,),
                )

# =========================================================
# VIEW 3: PARLAY BUILDER (EMOJI-FREE + PLAIN-ENGLISH TIERS)
# =========================================================
elif active_view == "⚡ Parlays":
    render_view_tip("⚡ Parlays")

    st.markdown("### 4th & Edge Parlay Builder")
    st.markdown(
        _clean_html(
            """
            <div class="tier-pill-grid">
                <div class="tier-pill-card" style="border-top:3px solid #00E676;">
                    <strong style="color:#00E676;">Safe Picks (+100 to +300)</strong>
                    Fewer legs &amp; highest chance to win. Best for steady hits.
                </div>
                <div class="tier-pill-card" style="border-top:3px solid #38BDF8;">
                    <strong style="color:#38BDF8;">Balanced (+301 to +1,000)</strong>
                    Medium risk for a bigger payout. Best mix of safety &amp; upside.
                </div>
                <div class="tier-pill-card" style="border-top:3px solid #F59E0B;">
                    <strong style="color:#F59E0B;">Big Payout (+1,000+)</strong>
                    High-upside jackpot ticket. Harder to hit, big return if it cashes.
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    render_hidden_players_bar(st.session_state.hidden_players, "parlays", unhide_player, unhide_all_players)
    render_custom_lines_bar("parlays")
    render_swap_control_panel(bundle, [], "parlays")
    render_excluded_legs_bar("parlays")
    st.toggle(
        "Same-Game Safe Mode (Blocks stat combos sportsbooks won't let you combine in one game)",
        key="fd_sgp_rules",
    )

    scope_opts = ["Full Week", "Single Game", "Single Team"]
    if st.session_state.parlay_scope not in scope_opts:
        st.session_state.parlay_scope = "Full Week"
    st.segmented_control(
        "Parlay Scope",
        options=scope_opts,
        key="parlay_scope",
        selection_mode="single",
        label_visibility="collapsed",
    )
    scope_clean = st.session_state.parlay_scope or "Full Week"
    # Map clean UI label back to colten_parlays internal scope string
    scope_engine_map = {
        "Full Week": "🌐 Full Week",
        "Single Game": "🏟️ Single Game",
        "Single Team": "🛡️ Single Team",
    }
    scope_eng = scope_engine_map[scope_clean]

    if scope_clean == "Full Week":
        st.markdown("**What should be in the ticket?**")
        sel_mix = st.pills("Parlay Mix", options=["All Markets", "Props, TDs & 1st Drive", "Games Only"], default=st.session_state.parlay_mix, selection_mode="single", label_visibility="collapsed")
        if sel_mix is not None:
            st.session_state.parlay_mix = sel_mix

        pool = [l for l in bundle["candidate_legs"] if not any(pid in hidden_ids for pid in l.get("player_ids", []))]
        if st.session_state.parlay_mix == "Games Only":
            pool = [l for l in pool if l["type_group"] == "game"]
        elif st.session_state.parlay_mix == "Props, TDs & 1st Drive":
            pool = [l for l in pool if l["type_group"] != "game"]

        c_min, c_max, c_def = 2, 5, 2
        m_min, m_max, m_def = 3, 7, 4
        j_min, j_max, j_def = 6, 16, 8
        scope_tag = "week"

    elif scope_clean == "Single Game":
        sg_obj = render_game_logo_picker(games_list, team_meta, "parlay_sg_game", "parlay_sg", set_state_val)
        pool = [l for l in bundle["legs_by_game"].get(sg_obj["matchup"], []) if not any(pid in hidden_ids for pid in l.get("player_ids", []))]
        c_min, c_max, c_def = 2, 4, 2
        m_min, m_max, m_def = 3, 6, 4
        j_min, j_max, j_def = 5, 10, 6
        scope_tag = f"sg_{sg_obj['away']}_{sg_obj['home']}"

    else:
        picked_tm = render_team_logo_picker(games_list, team_meta, "parlay_tm_team", "parlay_tm", set_state_val)
        pool = [l for l in bundle["player_legs_by_team"].get(picked_tm, []) if not any(pid in hidden_ids for pid in l.get("player_ids", []))]
        c_min, c_max, c_def = 2, 4, 2
        m_min, m_max, m_def = 3, 6, 4
        j_min, j_max, j_def = 5, 10, 6
        scope_tag = f"tm_{picked_tm}"

    if not pool:
        st.warning("No active picks available for this selection.")
    else:
        with st.expander("Choose How Many Legs Per Ticket", icon=":material/tune:", expanded=False):
            c_legs = st.slider("Safe Picks Legs (+100 to +300)", min_value=c_min, max_value=c_max, value=c_def, key=f"sl_c_{scope_tag}")
            m_legs = st.slider("Balanced Legs (+301 to +1,000)", min_value=m_min, max_value=m_max, value=m_def, key=f"sl_m_{scope_tag}")
            j_legs = st.slider("Big Payout Legs (+1,000+)", min_value=j_min, max_value=j_max, value=j_def, key=f"sl_j_{scope_tag}")

        pool = filter_parlay_pool(pool, scope_eng, st.session_state.excluded_legs, st.session_state.fd_sgp_rules)
        pool = apply_custom_lines_to_pool(pool, st.session_state.custom_lines)
        studio = generate_studio_parlays(pool, scope_eng, c_legs, m_legs, j_legs)
        studio = enforce_sgp_rules_on_studio(studio, pool, scope_eng, st.session_state.fd_sgp_rules)

        st.markdown("#### Safe Picks (+100 to +300)")
        ct1, ct2, ct3 = st.tabs([
            ":material/verified: Most Likely to Hit",
            ":material/trending_up: Best Deal vs. Vegas",
            ":material/person: Players Only",
        ])
        with ct1:
            st.caption("Safest picks on the board with the highest raw win chance.")
            render_parlay_card("Safe #1 • Most Likely to Hit", "Highest win-chance anchors across games & players", "#00E676", studio["conservative"][0], team_meta, f"ld_{scope_tag}_c1", load_parlay_to_slip)
            render_parlay_line_tuner(studio["conservative"][0], f"{scope_tag}_c1")
        with ct2:
            st.caption("Safe picks where 4th & Edge sees the biggest mathematical discount vs. Vegas.")
            render_parlay_card("Safe #2 • Best Deal vs. Vegas", "Strong win chance + biggest edge over sportsbooks", "#00E676", studio["conservative"][1], team_meta, f"ld_{scope_tag}_c2", load_parlay_to_slip)
            render_parlay_line_tuner(studio["conservative"][1], f"{scope_tag}_c2")
        with ct3:
            st.caption("Skips game winners and builds a safe ticket using only player yards, catches, and TDs.")
            render_parlay_card("Safe #3 • Players Only", "Safest player props & touchdown picks", "#00E676", studio["conservative"][2], team_meta, f"ld_{scope_tag}_c3", load_parlay_to_slip)
            render_parlay_line_tuner(studio["conservative"][2], f"{scope_tag}_c3")

        st.divider()

        st.markdown("#### Balanced Payout (+301 to +1,000)")
        mt1, mt2, mt3 = st.tabs([
            ":material/balance: Best All-Around",
            ":material/air: Weather & Matchups",
            ":material/sports_score: Big Play & TDs",
        ])
        with mt1:
            st.caption("Mixes top game picks and player props into one well-rounded ticket.")
            render_parlay_card("Balanced #1 • Best All-Around", "Best overall mix of win chance and payout", "#38BDF8", studio["middle"][0], team_meta, f"ld_{scope_tag}_m1", load_parlay_to_slip)
            render_parlay_line_tuner(studio["middle"][0], f"{scope_tag}_m1")
        with mt2:
            st.caption("Built around games with wind, rain, cold weather, or big team mismatches.")
            render_parlay_card("Balanced #2 • Weather & Matchups", "Anchored by game-side and weather edges", "#38BDF8", studio["middle"][1], team_meta, f"ld_{scope_tag}_m2", load_parlay_to_slip)
            render_parlay_line_tuner(studio["middle"][1], f"{scope_tag}_m2")
        with mt3:
            st.caption("Built around star players scoring touchdowns and racking up yardage.")
            render_parlay_card("Balanced #3 • Big Play & TDs", "Touchdown scorers & player yardage mix", "#38BDF8", studio["middle"][2], team_meta, f"ld_{scope_tag}_m3", load_parlay_to_slip)
            render_parlay_line_tuner(studio["middle"][2], f"{scope_tag}_m3")

        st.divider()

        st.markdown("#### Big Payout Longshot (+1,000+)")
        st.caption("Stacks top high-value picks into one big-payout ticket.")
        render_parlay_card("Big Payout Longshot", "High-upside ticket built from positive-value picks", "#F59E0B", studio["juiced"], team_meta, f"ld_{scope_tag}_j", load_parlay_to_slip)
        render_parlay_line_tuner(studio["juiced"], f"{scope_tag}_j")

# =========================================================
# VIEW 4: SMART BET SLIP (EMOJI-FREE)
# =========================================================
elif active_view == "🎫 Bet Slip":
    render_view_tip("🎫 Bet Slip")

    st.markdown("### Smart Bet Slip")
    slip_legs = list(st.session_state.slip.values())

    if not slip_legs:
        st.markdown(
            _clean_html(
                """
                <div class="sb-card" style="text-align:center; padding:26px 14px;">
                    <div style="font-weight:800; font-size:1.05rem;">Your Bet Slip is Empty</div>
                    <div style="color:#94A3B8; font-size:0.85rem; margin-top:4px;">
                        Tap any pick from Games, Props, Parlays, or the Game Sim to check if your sportsbook is giving you a fair payout.
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )
        b1, b2 = st.columns(2)
        with b1:
            st.button("Browse Games", icon=":material/sports_football:", key="empty_games", type="primary", use_container_width=True, on_click=set_nav, args=("🏈 Games",))
        with b2:
            st.button("Parlay Builder", icon=":material/bolt:", key="empty_parlays", type="secondary", use_container_width=True, on_click=set_nav, args=("⚡ Parlays",))
    else:
        for leg in slip_legs:
            tlogo = team_logo_html(leg.get("team", ""), team_meta, "team-logo-sm")
            leg_label = clean_ui_text(leg.get("label", "Pick"))
            leg_game = str(leg.get("game", ""))
            leg_detail = clean_ui_text(leg.get("detail") or leg.get("market") or "")
            leg_prob = float(leg.get("model_prob", 0.5))

            lc1, lc2 = st.columns([4.5, 1])
            with lc1:
                st.markdown(
                    _clean_html(
                        f"""
                        <div class="sb-card" style="padding:9px 12px; margin-bottom:4px; display:flex; align-items:center; gap:9px;">
                            {tlogo}
                            <div>
                                <div style="font-weight:800; color:#F8FAFC; font-size:0.92rem;">{html.escape(leg_label)}</div>
                                <div style="font-size:0.76rem; color:#94A3B8;">{html.escape(leg_game)} • {html.escape(leg_detail)} • Win Chance: <b style="color:#00E676;">{leg_prob*100:.0f}%</b></div>
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )
            with lc2:
                st.button("", icon=":material/close:", key=f"rm_{leg['id']}", use_container_width=True, on_click=remove_leg, args=(leg["id"],))

        render_parlay_line_tuner(slip_legs, "slip")
        st.button("Clear All Picks", icon=":material/delete:", key="clear_all_slip", use_container_width=True, on_click=clear_slip)

        corr = analyze_slip_correlations(slip_legs)
        st.markdown(f"#### Do These Picks Help Each Other? — {clean_ui_text(corr['summary'])}")
        for al in corr["alerts"]:
            cls = "corr-pos" if al["kind"] == "positive" else ("corr-warn" if al["kind"] == "warning" else "corr-info")
            st.markdown(
                f"<div class='{cls}'><b>{html.escape(clean_ui_text(al['title']))}</b><br/>{html.escape(clean_ui_text(al['detail']))}</div>",
                unsafe_allow_html=True,
            )

        comb_prob = float(np.prod([float(l.get("model_prob", 0.5)) for l in slip_legs]))
        model_fair_odds = prob_to_american(comb_prob)
        est_dec = float(np.prod([american_to_decimal(int(l.get("book_odds", l.get("odds", -110)))) for l in slip_legs]))
        est_odds = decimal_to_american(est_dec)

        st.divider()
        st.markdown("#### 4th & Edge Fair Price")
        m1, m2, m3 = st.columns(3)
        m1.metric("Legs", f"{len(slip_legs)}")
        m2.metric("Win Chance", f"{comb_prob*100:.1f}%")
        m3.metric("Fair Odds", format_odds(model_fair_odds))
        st.caption(
            f"Plain English: 4th & Edge gives this ticket a **{comb_prob*100:.1f}%** chance to win. "
            f"Any sportsbook paying **better than {format_odds(model_fair_odds)}** gives you positive mathematical value."
        )

        st.divider()
        st.markdown("#### Compare Sportsbook Payouts")
        slip_sig = "_".join(sorted(st.session_state.slip.keys()))[:60]

        stake_choice = st.pills("Bet Amount", options=["$5", "$10", "$25", "$50", "$100"], default="$10", selection_mode="single")
        stake = float(stake_choice.replace("$", "")) if stake_choice else 10.0

        oc1, oc2 = st.columns(2)
        with oc1:
            fd_odds = st.number_input("Sportsbook A Odds (e.g. 350 or -110)", value=int(est_odds), step=10, key=f"fd_{slip_sig}")
        with oc2:
            dk_odds = st.number_input(
                "Sportsbook B Odds (e.g. 340 or -115)",
                value=int(est_odds - 15 if est_odds > 150 else est_odds - 5),
                step=10,
                key=f"dk_{slip_sig}",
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
                headline = f"{book_name}: GOOD DEAL (+{ev_pct:.1f}% Edge)"
                plain = f"{book_name} is paying MORE than our fair price ({format_odds(model_fair_odds)})."
            elif ev_pct >= -3.0:
                cls = "verdict-mid"
                headline = f"{book_name}: FAIR PRICE ({ev_pct:+.1f}% Edge)"
                plain = f"Right around fair value ({format_odds(model_fair_odds)})."
            else:
                cls = "verdict-bad"
                headline = f"{book_name}: PAYS TOO LITTLE ({ev_pct:.1f}% Edge)"
                plain = f"{book_name} is underpaying for the true risk. Shop another book or trim the weakest leg."

            st.markdown(
                _clean_html(
                    f"""
                    <div class="{cls}">
                        <div style="font-weight:800; font-size:0.95rem; color:#FFFFFF;">{headline}</div>
                        <div style="font-size:0.81rem; color:#E2E8F0; margin-top:3px;">{plain}</div>
                        <div style="display:flex; justify-content:space-between; margin-top:7px; font-size:0.79rem; color:#CBD5E1; flex-wrap:wrap; gap:6px;">
                            <span>Odds: <b style="color:{color};">{format_odds(odds_val)}</b></span>
                            <span>Model vs Book: <b>{comb_prob*100:.1f}%</b> vs <b>{imp_p:.1f}%</b></span>
                            <span>${stake:.0f} Pays: <b style="color:#00E676;">${payout:,.2f}</b> (+${profit:,.2f})</span>
                        </div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )
            return ev_pct

        fd_ev = eval_book("Sportsbook A", int(fd_odds), "#38BDF8")
        dk_ev = eval_book("Sportsbook B", int(dk_odds), "#00E676")

        best_book_name = "Sportsbook A" if (fd_ev or -999) >= (dk_ev or -999) else "Sportsbook B"
        best_odds = int(fd_odds) if best_book_name == "Sportsbook A" else int(dk_odds)

        if fd_ev is not None and dk_ev is not None:
            if fd_ev > dk_ev:
                st.success(f"**Best Payout:** **Sportsbook A ({format_odds(int(fd_odds))})** beats Sportsbook B by **{fd_ev - dk_ev:.1f}%**.")
            elif dk_ev > fd_ev:
                st.success(f"**Best Payout:** **Sportsbook B ({format_odds(int(dk_odds))})** beats Sportsbook A by **{dk_ev - fd_ev:.1f}%**.")
            else:
                st.info("**Tie:** Both sportsbooks offer identical value.")

        st.divider()
        st.markdown("#### Smart Bet Size Calculator")
        st.caption("Helps protect your budget so one cold Sunday never wipes out your bankroll.")
        br = st.number_input("Your Total Betting Budget ($)", min_value=10.0, max_value=100000.0, step=25.0, key="bankroll")
        kelly = compute_kelly_sizing(comb_prob, best_odds, float(br), fraction=0.25, max_pct=0.05)

        k1, k2, k3 = st.columns(3)
        k1.metric("Best Book", f"{best_book_name} ({format_odds(best_odds)})")
        k2.metric("Suggested Bet", f"${kelly['rec_dollars']:,.2f}", f"{kelly['rec_pct']:.1f}% of budget")
        k3.metric("Confidence", clean_ui_text(kelly["tier"]))
        st.caption(clean_ui_text(kelly["note"]))

# =========================================================
# VIEW 5: 4TH & EDGE LAB (REPORT CARD + ADVANCED DRAWERS)
# =========================================================
elif active_view == "🧪 Lab":
    render_view_tip("🧪 Lab")

    st.markdown("### 4th & Edge Lab & Report Card")
    st.markdown(
        _clean_html(
            """
            <div class="chalkboard-box">
                <b>What is this page?</b> See how accurately 4th &amp; Edge has performed on real 2026 games (zero peeking ahead), and open the <b>Quant Engine &amp; Auto-Optimizer</b> drawer below to tune probabilities to the sharpest values for this season.
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    st.markdown("#### 2026 Season Accuracy (Out-of-Sample)")
    with st.spinner("Grading 2026 completed weeks against closing lines..."):
        bt = run_walkforward_backtest(SEASON, w_tuple)

    if not bt.get("ready"):
        st.info(bt.get("message", "Season grading will appear once completed weeks are available."))
    else:
        st.caption(
            f"Graded across **{bt['weeks_tested']}** using only stats available before kickoff. "
            "At standard -110 odds, anything above **52.4%** is profitable long-term."
        )
        b1, b2, b3 = st.columns(3)
        with b1:
            safe_metric("Beat the Spread (ATS)", bt["ats_rec"], f"{bt['ats_pct']:.1f}% ({bt['ats_roi']:+.1f}% ROI)", bt["ats_curve"])
        with b2:
            safe_metric("Over / Under", bt["ou_rec"], f"{bt['ou_pct']:.1f}% ({bt['ou_roi']:+.1f}% ROI)", bt["ou_curve"])
        with b3:
            safe_metric("Picked the Winner", bt["su_rec"], f"{bt['su_pct']:.1f}% Win Rate")

        s1, s2 = st.columns(2)
        s1.metric("High-Confidence Spreads (2+ pts edge)", bt["strong_ats_rec"], f"{bt['strong_ats_pct']:.1f}% ({bt['strong_ats_roi']:+.1f}% ROI)")
        s2.metric("High-Confidence Totals (2+ pts edge)", bt["strong_ou_rec"], f"{bt['strong_ou_pct']:.1f}% ({bt['strong_ou_roi']:+.1f}% ROI)")

        if not bt["weekly_df"].empty:
            st.markdown("**Season Profit Tracker (Units Won at -110)**")
            chart_df = bt["weekly_df"].set_index("Week")[["Cum ATS (u)", "Cum O/U (u)"]]
            st.line_chart(chart_df, height=210)
            with st.expander("See Week-by-Week Results", icon=":material/calendar_month:", expanded=False):
                st.dataframe(bt["weekly_df"], use_container_width=True, hide_index=True)

    fh = bundle.get("feed_health", [])
    pa = bundle.get("param_audit", [])
    live_feeds = sum(1 for r in fh if r["Status"].startswith("✅"))
    q_enabled = bool((st.session_state.get("quant_cfg") or {}).get("enabled", True))
    q_status_txt = "ON" if q_enabled else "OFF"
    st.info(f"**System Status:** {live_feeds}/{len(fh)} live data feeds active • Quant Engine: **{q_status_txt}**")

    st.divider()
    st.markdown("#### Advanced Controls")
    st.caption("Run the Auto Log-Loss Optimizer below to lock in the sharpest probabilities for this season, or explore custom weights.")

    # Open by default if user hasn't optimized yet so clicking "Go to Lab & Auto-Optimize" lands them right on it
    auto_open_quant = not bool(st.session_state.get("quant_opt_result"))
    with st.expander("Quant Engine, Auto Log-Loss Optimizer & Copula SGP", icon=":material/science:", expanded=auto_open_quant):
        render_quant_pro_panel(
            bundle,
            SEASON,
            st.session_state.selected_week,
            st.session_state.slip,
        )

    with st.expander("Custom Model Weight Sliders", icon=":material/tune:", expanded=is_custom_w):
        if is_custom_w:
            st.warning("You are currently testing **custom weights**. Tap below to restore standard 4th & Edge.")
        else:
            st.success("**Standard 4th & Edge Weights Active.**")

        st.button(
            "Reset All Weights to Standard",
            icon=":material/replay:",
            key="lab_reset_top",
            type="primary" if is_custom_w else "secondary",
            use_container_width=True,
            on_click=reset_weights_to_canonical,
        )

        st.caption("Moving any slider recalculates this week's Games, Props, Parlays, and the 2026 Report Card.")
        c1, c2 = st.columns(2)
        with c1:
            st.slider(f"Recent 4-Week Form Weight (Base: {DEFAULT_WEIGHTS['recent_form']:.2f})", 0.0, 0.80, step=0.05, key="w_recent_form")
            st.slider(f"EPA vs. Success Rate Split (Base: {DEFAULT_WEIGHTS['epa_vs_success']:.2f})", 0.25, 1.00, step=0.05, key="w_epa_vs_success")
            st.slider(f"Outdoor Weather Impact (Base: {DEFAULT_WEIGHTS['weather_scale']:.2f}x)", 0.0, 2.00, step=0.10, key="w_weather_scale")
            st.slider(f"Turnover Luck Regression (Base: {DEFAULT_WEIGHTS['turnover_reg']:.2f}x)", 0.0, 2.00, step=0.10, key="w_turnover_reg")
            st.slider(f"Rest & Short-Week Fatigue (Base: {DEFAULT_WEIGHTS['rest_factor']:.2f}x)", 0.0, 2.00, step=0.10, key="w_rest_factor")
            st.slider(f"Red-Zone Efficiency (Base: {DEFAULT_WEIGHTS['redzone_factor']:.2f}x)", 0.0, 2.00, step=0.10, key="w_redzone_factor")
        with c2:
            st.slider(f"Trench Pressure Matchups (Base: {DEFAULT_WEIGHTS['trench_factor']:.2f}x)", 0.0, 2.00, step=0.10, key="w_trench_factor")
            st.slider(f"Special Teams & Field Pos (Base: {DEFAULT_WEIGHTS['special_teams']:.2f}x)", 0.0, 2.00, step=0.10, key="w_special_teams")
            st.slider(f"Referee Crew Tendencies (Base: {DEFAULT_WEIGHTS['ref_factor']:.2f}x)", 0.0, 2.00, step=0.10, key="w_ref_factor")
            st.slider(f"NGS + Snap + xYds Props (Base: {DEFAULT_WEIGHTS['ngs_opp_props']:.2f}x)", 0.0, 2.00, step=0.10, key="w_ngs_opp_props")
            st.slider(f"Game-Script Prop Shift (Base: {DEFAULT_WEIGHTS['game_script']:.2f}x)", 0.0, 2.00, step=0.10, key="w_game_script")

        st.button(
            "Restore Standard Baseline",
            icon=":material/replay:",
            key="lab_reset_bottom",
            type="primary",
            use_container_width=True,
            on_click=reset_weights_to_canonical,
        )

    with st.expander(f"Live Data Feeds & Impact Diagnostics ({live_feeds}/{len(fh)} Live)", icon=":material/sensors:", expanded=(live_feeds < len(fh))):
        if pa:
            st.markdown(f"**What Moved Week {st.session_state.selected_week} Lines Most**")
            st.dataframe(pa, use_container_width=True, hide_index=True)
        if fh:
            st.markdown("**Upstream Feed Diagnostics**")
            st.dataframe(fh, use_container_width=True, hide_index=True)

# =========================================================
# 5. STICKY BOTTOM NAVIGATION BAR
# =========================================================
render_sticky_bottom_nav(active_view, slip_count, set_nav)