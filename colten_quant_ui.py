import streamlit as st
import pandas as pd

from colten_quant import (
    DEFAULT_QUANT_CFG,
    get_process_ram_mb,
    optimize_quant_hyperparams,
    price_slip_gaussian_copula,
)

RAM_BUDGET_MB = 1024.0

TOGGLE_KEYS = {
    "enabled": "q_en_tg",
    "use_vacated": "q_vac_tg",
    "use_travel_alt": "q_trv_tg",
}

SLIDER_SPECS = {
    "market_anchor": {
        "key": "q_mkt_sl",
        "label": "Market Shrinkage (Anchor)",
        "min": 0.00,
        "max": 0.85,
        "step": 0.01,
        "decimals": 2,
        "fmt": "%.2f",
        "help": "Blends raw model probabilities toward no-vig sportsbook lines to filter noise.",
    },
    "pass_weight": {
        "key": "q_passw_sl",
        "label": "Dropback vs. Rush EPA Share",
        "min": 0.50,
        "max": 0.95,
        "step": 0.01,
        "decimals": 2,
        "fmt": "%.2f",
        "help": "Weight assigned to pass EPA vs. rush EPA in Ridge matchup ratings.",
    },
    "ridge_lam": {
        "key": "q_ridge_sl",
        "label": "L2 Ridge Shrinkage (λ)",
        "min": 0.5,
        "max": 40.0,
        "step": 0.5,
        "decimals": 1,
        "fmt": "%.1f",
        "help": "Higher λ pulls small-sample team ratings closer to league average.",
    },
    "decay_alpha": {
        "key": "q_decay_sl",
        "label": "Exponential Time-Decay (α)",
        "min": 0.00,
        "max": 1.00,
        "step": 0.01,
        "decimals": 2,
        "fmt": "%.2f",
        "help": "Controls how aggressively recent weeks are weighted over earlier weeks.",
    },
    "cal_temp": {
        "key": "q_temp_sl",
        "label": "Calibration Temperature (T)",
        "min": 0.50,
        "max": 1.50,
        "step": 0.01,
        "decimals": 2,
        "fmt": "%.2f",
        "help": "Values > 1.00 soften extreme win probabilities; values < 1.00 sharpen them.",
    },
}


def _clamp_round(val: float, spec: dict) -> float:
    clamped = max(spec["min"], min(spec["max"], float(val)))
    return round(clamped, spec["decimals"])


def _ensure_quant_state() -> dict:
    """Guarantees quant_cfg and all widget keys exist before rendering."""
    cfg = {**DEFAULT_QUANT_CFG, **(st.session_state.get("quant_cfg") or {})}
    st.session_state["quant_cfg"] = cfg

    for cfg_key, w_key in TOGGLE_KEYS.items():
        if w_key not in st.session_state:
            st.session_state[w_key] = bool(cfg.get(cfg_key, True))

    for cfg_key, spec in SLIDER_SPECS.items():
        w_key = spec["key"]
        if w_key not in st.session_state:
            st.session_state[w_key] = _clamp_round(cfg.get(cfg_key, DEFAULT_QUANT_CFG.get(cfg_key, spec["min"])), spec)

    return cfg


def _sync_cfg_from_widgets() -> None:
    """on_change callback: pushes live widget changes into quant_cfg BEFORE app.py recomputes bundle."""
    cfg = {**DEFAULT_QUANT_CFG, **(st.session_state.get("quant_cfg") or {})}
    for cfg_key, w_key in TOGGLE_KEYS.items():
        if w_key in st.session_state:
            cfg[cfg_key] = bool(st.session_state[w_key])
    for cfg_key, spec in SLIDER_SPECS.items():
        w_key = spec["key"]
        if w_key in st.session_state:
            cfg[cfg_key] = _clamp_round(st.session_state[w_key], spec)
    st.session_state["quant_cfg"] = cfg


def _apply_cfg_to_state(new_cfg: dict, toast_msg: str = "Settings applied to live model & sliders.") -> None:
    """on_click callback: updates quant_cfg AND moves every slider/toggle atomically before rerun."""
    cfg = {**DEFAULT_QUANT_CFG, **(st.session_state.get("quant_cfg") or {})}
    for k, v in (new_cfg or {}).items():
        cfg[k] = v

    for cfg_key, w_key in TOGGLE_KEYS.items():
        if cfg_key in cfg:
            bval = bool(cfg[cfg_key])
            cfg[cfg_key] = bval
            st.session_state[w_key] = bval

    for cfg_key, spec in SLIDER_SPECS.items():
        if cfg_key in cfg:
            fval = _clamp_round(cfg[cfg_key], spec)
            cfg[cfg_key] = fval
            st.session_state[spec["key"]] = fval

    st.session_state["quant_cfg"] = cfg
    st.session_state["_quant_toast"] = toast_msg


def _fmt_odds(val) -> str:
    if val is None:
        return "—"
    if isinstance(val, str):
        return val
    iv = int(round(float(val)))
    return f"+{iv}" if iv > 0 else f"{iv}"


def _extract_eval_metric(ev: dict, keys: tuple[str, ...]) -> float | None:
    if not isinstance(ev, dict):
        return None
    for k in keys:
        if ev.get(k) is not None:
            return float(ev[k])
    return None


def render_quant_pro_panel(bundle: dict, season: int, selected_week: int, slip=None) -> None:
    """Renders the Quant Pro Control Room inside the 🧪 Lab tab."""
    cfg = _ensure_quant_state()

    toast_msg = st.session_state.pop("_quant_toast", None)
    if toast_msg:
        st.toast(toast_msg, icon="✅")

    qmeta = (bundle or {}).get("quant_meta") or {}
    ram_mb = float(qmeta.get("ram_mb") or get_process_ram_mb())
    enabled = bool(cfg.get("enabled", True))

    if ram_mb < 600.0:
        ram_color = "#22c55e"
    elif ram_mb < 850.0:
        ram_color = "#eab308"
    else:
        ram_color = "#ef4444"

    status_bg = "rgba(34,197,94,0.16)" if enabled else "rgba(148,163,184,0.16)"
    status_fg = "#4ade80" if enabled else "#94a3b8"
    status_txt = "QUANT ENGINE LIVE" if enabled else "QUANT BYPASSED (BASE MODEL)"

    st.markdown(
        f"""
        <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;
                    gap:10px;padding:12px 14px;border-radius:12px;
                    background:rgba(15,23,42,0.65);border:1px solid rgba(148,163,184,0.22);margin-bottom:12px;">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
            <span style="font-size:1.05rem;font-weight:700;letter-spacing:0.2px;">🧠 Quant Pro Control Room</span>
            <span style="font-size:0.75rem;font-weight:700;padding:3px 9px;border-radius:999px;
                         background:{status_bg};color:{status_fg};border:1px solid {status_fg}44;">
              {status_txt}
            </span>
          </div>
          <div style="font-size:0.8rem;font-weight:600;padding:3px 10px;border-radius:999px;
                      background:rgba(2,6,23,0.6);border:1px solid {ram_color}66;color:{ram_color};">
            RAM {ram_mb:.1f} / {RAM_BUDGET_MB:.0f} MB
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_tune, tab_opt, tab_copula, tab_ridge = st.tabs(
        ["⚙️ Engine Tuning", "⚡ Log-Loss Optimizer", "🔗 Copula SGP", "📊 Ridge Splits & Notes"]
    )

    # ---- TAB 1: ENGINE TUNING ----
    with tab_tune:
        t1, t2, t3 = st.columns(3)
        t1.toggle("Quant Engine Active", key="q_en_tg", on_change=_sync_cfg_from_widgets)
        t2.toggle("Vacated Targets Active", key="q_vac_tg", on_change=_sync_cfg_from_widgets)
        t3.toggle("Travel & Altitude Active", key="q_trv_tg", on_change=_sync_cfg_from_widgets)

        st.divider()
        c_left, c_right = st.columns(2)
        slider_order = ["market_anchor", "pass_weight", "ridge_lam", "decay_alpha", "cal_temp"]
        for idx, cfg_key in enumerate(slider_order):
            spec = SLIDER_SPECS[cfg_key]
            col = c_left if idx % 2 == 0 else c_right
            with col:
                st.slider(
                    spec["label"],
                    min_value=spec["min"],
                    max_value=spec["max"],
                    step=spec["step"],
                    format=spec["fmt"],
                    help=spec["help"],
                    key=spec["key"],
                    on_change=_sync_cfg_from_widgets,
                )

        st.button(
            "↩️ Reset Tuning to Defaults",
            key="q_reset_defaults_btn",
            on_click=_apply_cfg_to_state,
            args=(DEFAULT_QUANT_CFG, "Quant settings reset to defaults."),
        )

    # ---- TAB 2: WALK-FORWARD LOG-LOSS OPTIMIZER ----
    with tab_opt:
        st.caption(
            f"Runs out-of-sample walk-forward coordinate search across {season} weeks 1–{max(1, int(selected_week) - 1)} "
            "to minimize probability log-loss and Brier score."
        )

        if st.button("⚡ Auto-Optimize Weights", key="q_run_opt_btn", type="primary", use_container_width=True):
            with st.spinner("Running walk-forward log-loss optimization..."):
                st.session_state["quant_opt_result"] = optimize_quant_hyperparams(
                    season=int(season),
                    max_week=int(selected_week),
                )

        opt_res = st.session_state.get("quant_opt_result")
        if isinstance(opt_res, dict) and (opt_res.get("best_cfg") or opt_res.get("best_params")):
            best_cfg = opt_res.get("best_cfg") or opt_res.get("best_params") or {}
            base_ev = opt_res.get("base_eval") or {}
            opt_ev = opt_res.get("opt_eval") or {}

            base_ll = _extract_eval_metric(base_ev, ("log_loss", "logloss", "ll"))
            opt_ll = _extract_eval_metric(opt_ev, ("log_loss", "logloss", "ll"))
            base_br = _extract_eval_metric(base_ev, ("brier", "brier_score", "bs"))
            opt_br = _extract_eval_metric(opt_ev, ("brier", "brier_score", "bs"))
            n_games = opt_ev.get("n_games") or opt_ev.get("n") or base_ev.get("n_games") or base_ev.get("n")

            m1, m2, m3 = st.columns(3)
            if opt_ll is not None:
                delta_ll = (opt_ll - base_ll) if base_ll is not None else None
                m1.metric(
                    "Optimized Log-Loss",
                    f"{opt_ll:.4f}",
                    delta=f"{delta_ll:+.4f}" if delta_ll is not None else None,
                    delta_color="inverse",
                )
            if opt_br is not None:
                delta_br = (opt_br - base_br) if base_br is not None else None
                m2.metric(
                    "Optimized Brier",
                    f"{opt_br:.4f}",
                    delta=f"{delta_br:+.4f}" if delta_br is not None else None,
                    delta_color="inverse",
                )
            if n_games is not None:
                m3.metric("Out-of-Sample Games", f"{int(n_games)}")

            rows = []
            for cfg_key, spec in SLIDER_SPECS.items():
                if cfg_key in best_cfg:
                    cur_v = cfg.get(cfg_key)
                    opt_v = _clamp_round(best_cfg[cfg_key], spec)
                    rows.append({
                        "Parameter": spec["label"],
                        "Current": f"{float(cur_v):.{spec['decimals']}f}" if cur_v is not None else "—",
                        "Optimal": f"{opt_v:.{spec['decimals']}f}",
                    })
            if rows:
                st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

            st.button(
                "✅ Apply Optimal Settings to Live Model",
                key="q_apply_opt_btn",
                type="primary",
                use_container_width=True,
                on_click=_apply_cfg_to_state,
                args=(best_cfg, "Optimal settings applied to live model & sliders!"),
            )
        else:
            st.info("Click **⚡ Auto-Optimize Weights** to find the sharpest parameters for this season.")

    # ---- TAB 3: GAUSSIAN COPULA SGP PRICER ----
    with tab_copula:
        legs = list(slip.values()) if isinstance(slip, dict) else list(slip or [])
        if len(legs) < 2:
            st.info("Add at least **2 legs** to your Bet Slip to price same-game & cross-leg correlation with the Gaussian Copula.")
        else:
            res = price_slip_gaussian_copula(legs)
            indep_p = float(res.get("indep_prob", 0.0))
            cop_p = float(res.get("copula_prob", 0.0))
            lift_pct = float(res.get("lift_pct", 0.0))

            c1, c2, c3 = st.columns(3)
            c1.metric("Independent Prob", f"{indep_p * 100:.2f}%", _fmt_odds(res.get("indep_odds")))
            c2.metric("Copula Correlated Prob", f"{cop_p * 100:.2f}%", _fmt_odds(res.get("copula_odds")))
            c3.metric("Correlation Lift", f"{lift_pct:+.1f}%")

            pairs = res.get("pairs") or []
            if pairs:
                pair_rows = []
                for p in pairs:
                    if isinstance(p, dict):
                        pair_rows.append({
                            "Leg A": p.get("leg_a") or p.get("a") or "",
                            "Leg B": p.get("leg_b") or p.get("b") or "",
                            "ρ (Corr)": round(float(p.get("rho", p.get("corr", 0.0))), 3),
                            "Reason": p.get("reason") or p.get("type") or "",
                        })
                    elif isinstance(p, (list, tuple)) and len(p) >= 3:
                        pair_rows.append({
                            "Leg A": str(p[0]),
                            "Leg B": str(p[1]),
                            "ρ (Corr)": round(float(p[2]), 3),
                            "Reason": str(p[3]) if len(p) > 3 else "",
                        })
                if pair_rows:
                    st.dataframe(pd.DataFrame(pair_rows), hide_index=True, use_container_width=True)

    # ---- TAB 4: RIDGE SPLIT EPA & MATCHUP NOTES ----
    with tab_ridge:
        ridge = qmeta.get("ridge") or {}
        proe_map = qmeta.get("team_proe") or {}
        ds_map = qmeta.get("deep_short") or {}

        if ridge:
            r_rows = []
            pw = float(cfg.get("pass_weight", 0.72))
            rw = 1.0 - pw
            for tm, vals in sorted(ridge.items()):
                po = float(vals.get("pass_off", 0.0))
                ro = float(vals.get("rush_off", 0.0))
                pd_ = float(vals.get("pass_def", 0.0))
                rd_ = float(vals.get("rush_def", 0.0))
                net = pw * (po + pd_) + rw * (ro + rd_)
                ds = ds_map.get(tm, (0.0, 0.0))
                r_rows.append({
                    "Team": tm,
                    "Net EPA": round(net, 3),
                    "Pass Off": round(po, 3),
                    "Rush Off": round(ro, 3),
                    "Pass Def": round(pd_, 3),
                    "Rush Def": round(rd_, 3),
                    "PROE %": proe_map.get(tm, 0.0),
                    "Deep Def": ds[0] if len(ds) > 0 else 0.0,
                    "Short Def": ds[1] if len(ds) > 1 else 0.0,
                })
            df_ridge = pd.DataFrame(r_rows).sort_values("Net EPA", ascending=False)
            st.dataframe(df_ridge, hide_index=True, use_container_width=True)
        else:
            st.info("Enable the Quant Engine to view 32-team Ridge Split EPA ratings.")

        game_notes = qmeta.get("game_notes") or {}
        if game_notes:
            st.markdown("**Matchup Quant Adjustments**")
            g_lookup = {g.get("matchup", f"{g.get('away')} @ {g.get('home')}"): g for g in (bundle or {}).get("games_list", [])}
            n_rows = []
            for matchup, note in game_notes.items():
                g = g_lookup.get(matchup, {})
                n_rows.append({
                    "Matchup": matchup,
                    "Proj Score": f"{g.get('proj_away', '—')} - {g.get('proj_home', '—')}",
                    "Ridge Δ (Home)": f"{float(note.get('ridge_delta', 0.0)):+.2f}",
                    "Key-Num Push %": f"{float(note.get('push_pct', 0.0)):.1f}%",
                    "Travel / Alt": ", ".join(note.get("travel_tags") or []) or "—",
                })
            st.dataframe(pd.DataFrame(n_rows), hide_index=True, use_container_width=True)

        vac = qmeta.get("vacated_beneficiaries") or []
        if vac:
            st.markdown("**Vacated Target Beneficiaries**")
            st.dataframe(pd.DataFrame(vac), hide_index=True, use_container_width=True)