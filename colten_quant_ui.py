import html
import pandas as pd
import streamlit as st
from colten_quant import (
    DEFAULT_QUANT_CFG,
    evaluate_walkforward_quant,
    get_process_ram_mb,
    optimize_quant_hyperparams,
    price_slip_gaussian_copula,
)


def _fmt_odds(o: int) -> str:
    return f"+{o}" if int(o) > 0 else str(int(o))


def render_quant_pro_panel(
    bundle: dict,
    season: int,
    selected_week: int,
    slip: dict,
):
    """
    Standalone Quant Pro Control Room mounted inside 🧪 Lab:
      - Live RAM budget gauge (< 100 MB target)
      - Quant Engine sliders (Ridge, Decay, Pass/Rush Split, Market Anchor, Calibration)
      - 1-Tap Walk-Forward Log-Loss Auto-Optimizer + Calibration Table
      - Gaussian Copula SGP Pricer for your active Bet Slip
      - 32-Team Ridge Split Pass/Rush Power Matrix & Weekly Mismatch Radar
    """
    cfg = st.session_state.quant_cfg
    qmeta = bundle.get("quant_meta") or {}
    ram_mb = get_process_ram_mb()
    ram_color = "#00E676" if ram_mb < 85 else ("#FACC15" if ram_mb < 100 else "#F87171")

    st.markdown(
        f"""
        <div class="sb-card" style="padding:14px 16px; border:1px solid #10B981; background:linear-gradient(135deg, #064E3B 0%, #0F172A 65%, #111C2F 100%); margin-bottom:10px;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                <div>
                    <div style="font-size:1.05rem; font-weight:900; color:#F8FAFC;">🧠 Colten Quant Pro Engine</div>
                    <div style="font-size:0.78rem; color:#CBD5E1;">
                        L2 Ridge Split EPA • Key-Number PMF (3/7/6/10/14) • Gamma/NegBin Props • Gaussian Copula SGP
                    </div>
                </div>
                <span style="background:rgba(11,18,32,0.85); border:1px solid {ram_color}; color:{ram_color}; border-radius:999px; padding:4px 10px; font-size:0.75rem; font-weight:900;">
                    RAM: {ram_mb:.1f} / 100 MB
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    t1, t2, t3, t4 = st.tabs(["⚙️ Engine Tuning", "⚡ Log-Loss Optimizer", "🔗 Copula SGP", "📊 Ridge Matrix"])

    # ---- TAB 1: LIVE QUANT CONTROLS ----
    with t1:
        c_en, c_vac, c_trv = st.columns(3)
        with c_en:
            cfg["enabled"] = st.toggle("🧠 Quant Engine Active", value=bool(cfg["enabled"]), key="q_en_tog")
        with c_vac:
            cfg["use_vacated"] = st.toggle("🎯 Vacated Targets", value=bool(cfg["use_vacated"]), key="q_vac_tog")
        with c_trv:
            cfg["use_travel_alt"] = st.toggle("✈️ Travel & Altitude", value=bool(cfg["use_travel_alt"]), key="q_trv_tog")

        s1, s2 = st.columns(2)
        with s1:
            cfg["market_anchor"] = st.slider(
                "Market Shrinkage Anchor",
                min_value=0.0, max_value=0.55, value=float(cfg["market_anchor"]), step=0.02,
                help="Blends Colten Model with No-Vig Sportsbook lines to eliminate phantom edges.",
                key="q_anchor_sl",
            )
            cfg["pass_weight"] = st.slider(
                "Dropback vs. Rush EPA Share",
                min_value=0.55, max_value=0.90, value=float(cfg["pass_weight"]), step=0.02,
                help="NFL dropback EPA is ~3x more predictive than rushing EPA (0.74 = ~3:1 split).",
                key="q_passw_sl",
            )
            cfg["ridge_lam"] = st.slider(
                "Ridge Shrinkage (λ)",
                min_value=60.0, max_value=400.0, value=float(cfg["ridge_lam"]), step=10.0,
                help="Higher λ pulls small-sample teams closer to league average.",
                key="q_lam_sl",
            )
        with s2:
            cfg["decay_alpha"] = st.slider(
                "Exponential Time-Decay (α)",
                min_value=0.02, max_value=0.32, value=float(cfg["decay_alpha"]), step=0.02,
                help="Higher α weights recent weeks more heavily via exp(-α × weeks_ago).",
                key="q_dec_sl",
            )
            cfg["cal_temp"] = st.slider(
                "Calibration Temperature",
                min_value=0.85, max_value=1.40, value=float(cfg["cal_temp"]), step=0.02,
                help="> 1.00 dampens overconfident 75%+ tail probabilities for safer Kelly sizing.",
                key="q_cal_sl",
            )
            if st.button("↺ Reset Quant Defaults", key="q_reset_btn", use_container_width=True):
                st.session_state.quant_cfg = dict(DEFAULT_QUANT_CFG)
                st.rerun()

        # Weekly Travel/Altitude & Vacated Target Alerts
        notes = qmeta.get("game_notes") or {}
        travel_hits = [(m, info["travel_tags"]) for m, info in notes.items() if info.get("travel_tags")]
        vac_hits = qmeta.get("vacated_beneficiaries") or []
        if travel_hits:
            st.markdown("**✈️ Active Week Travel & Altitude Adjustments:**")
            for m, tags in travel_hits:
                st.caption(f"**{m}:** " + " • ".join(tags))
        if vac_hits:
            st.markdown("**🎯 Active Vacated Target Boosts (from Hidden/Out Players):**")
            st.caption("  |  ".join(f"**{v['player']} ({v['team']})** +{v['boost_pct']:.1f}%" for v in vac_hits[:8]))

    # ---- TAB 2: WALK-FORWARD PROPER SCORING AUDIT & 1-TAP AUTO-OPTIMIZER ----
    with t2:
        st.caption(
            f"Evaluates Weeks **4 through {max(4, selected_week - 1)}** strictly out-of-sample "
            "(each week uses ONLY prior weeks' play-by-play data) on **Log-Loss**, **Brier Score**, and **Spread MAE**."
        )
        cur_ev = evaluate_walkforward_quant(
            season, selected_week,
            cfg["ridge_lam"], cfg["decay_alpha"], cfg["pass_weight"],
            cfg["market_anchor"], cfg["cal_temp"], cfg["use_travel_alt"],
        )

        if cur_ev.get("n_games", 0) == 0:
            st.info("Need completed games from Week 4+ to run the walk-forward proper scoring audit.")
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Log-Loss", f"{cur_ev['log_loss']:.4f}", "Lower = sharper")
            m2.metric("Brier Score", f"{cur_ev['brier']:.4f}", "Lower = sharper")
            m3.metric("Spread MAE", f"{cur_ev['spread_mae']:.2f} pts", f"{cur_ev['n_games']} games")
            m4.metric("ATS / ML", f"{cur_ev['ats_pct']:.1f}%", f"{cur_ev['ats_w']}-{cur_ev['ats_l']} ATS • {cur_ev['ml_pct']:.1f}% ML")

            if cur_ev.get("cal_rows"):
                st.markdown("**🎯 Probability Calibration Check (Does a 60% pick actually hit 60%?)**")
                st.dataframe(pd.DataFrame(cur_ev["cal_rows"]), use_container_width=True, hide_index=True)

            if st.button("⚡ Auto-Optimize Weights (Minimize 2026 Walk-Forward Log-Loss)", key="q_opt_run", type="primary", use_container_width=True):
                with st.spinner("Optimizing Ridge λ, Decay α, Pass/Rush Split, Market Anchor & Calibration..."):
                    res = optimize_quant_hyperparams(season, selected_week)
                st.session_state["q_last_opt"] = res

            opt_res = st.session_state.get("q_last_opt")
            if opt_res and opt_res.get("opt_eval", {}).get("n_games", 0) > 0:
                be = opt_res["base_eval"]
                oe = opt_res["opt_eval"]
                bc = opt_res["best_cfg"]
                st.success(
                    f"**Optimal Found!** Log-Loss: `{be['log_loss']:.4f}` → **`{oe['log_loss']:.4f}`** • "
                    f"Brier: `{be['brier']:.4f}` → **`{oe['brier']:.4f}`** • "
                    f"Spread MAE: `{be['spread_mae']:.2f}` → **`{oe['spread_mae']:.2f}`** • "
                    f"ATS: **{oe['ats_w']}-{oe['ats_l']} ({oe['ats_pct']:.1f}%)**"
                )
                st.caption(
                    f"Optimal Settings → Ridge λ: **{bc['ridge_lam']:.0f}** | Decay α: **{bc['decay_alpha']:.2f}** | "
                    f"Pass Share: **{bc['pass_weight']*100:.0f}%** | Market Anchor: **{bc['market_anchor']*100:.0f}%** | "
                    f"Cal Temp: **{bc['cal_temp']:.2f}**"
                )
                if st.button("✅ Apply Optimal Settings to Live Model", key="q_apply_opt", type="primary", use_container_width=True):
                    st.session_state.quant_cfg.update({
                        "ridge_lam": bc["ridge_lam"],
                        "decay_alpha": bc["decay_alpha"],
                        "pass_weight": bc["pass_weight"],
                        "market_anchor": bc["market_anchor"],
                        "cal_temp": bc["cal_temp"],
                    })
                    st.rerun()

    # ---- TAB 3: GAUSSIAN COPULA SGP PRICER (ACTIVE BET SLIP) ----
    with t3:
        legs = list((slip or {}).values())
        if len(legs) < 2:
            st.info("Add **2+ legs** to your **🎫 Bet Slip** (especially Same-Game Parlay legs) to compute exact Gaussian Copula correlated odds.")
        else:
            cop = price_slip_gaussian_copula(legs, n_draws=4000)
            lift_c = "#00E676" if cop["lift_pct"] > 2 else ("#F87171" if cop["lift_pct"] < -2 else "#38BDF8")
            st.markdown(
                f"""
                <div class="sb-card" style="padding:13px 15px; border:1px solid {lift_c}; margin-bottom:10px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
                        <div>
                            <div style="font-size:0.74rem; color:#94A3B8; font-weight:800;">NAIVE INDEPENDENT ODDS</div>
                            <div style="font-size:1.15rem; font-weight:900; color:#CBD5E1;">{_fmt_odds(cop['indep_odds'])} ({cop['indep_prob']*100:.1f}%)</div>
                        </div>
                        <div style="text-align:center;">
                            <div style="font-size:0.74rem; color:#94A3B8; font-weight:800;">CORRELATION LIFT</div>
                            <div style="font-size:1.10rem; font-weight:900; color:{lift_c};">{cop['lift_pct']:+.1f}%</div>
                        </div>
                        <div style="text-align:right;">
                            <div style="font-size:0.74rem; color:#94A3B8; font-weight:800;">TRUE COPULA FAIR SGP</div>
                            <div style="font-size:1.25rem; font-weight:900; color:{lift_c};">{_fmt_odds(cop['copula_odds'])} ({cop['copula_prob']*100:.1f}%)</div>
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if cop["pairs"]:
                st.markdown("**Active Pairwise SGP Correlations Detected:**")
                for pr in cop["pairs"]:
                    c_col = "#00E676" if pr["corr"] > 0 else "#F87171"
                    tag = "Positive Stack" if pr["corr"] > 0 else "Negative Conflict"
                    st.markdown(
                        f"<div style='font-size:0.80rem; color:#CBD5E1; margin-bottom:4px;'>"
                        f"<b style='color:{c_col};'>{pr['corr']:+.2f} ({tag})</b> — {html.escape(pr['leg_a'])} ↔ {html.escape(pr['leg_b'])}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
            else:
                st.caption("All legs are across separate games or uncorrelated — Copula matches independent pricing.")

    # ---- TAB 4: 32-TEAM RIDGE SPLIT PASS/RUSH POWER MATRIX ----
    with t4:
        ridge = qmeta.get("ridge") or {}
        proe_map = qmeta.get("team_proe") or {}
        ds_map = qmeta.get("deep_short") or {}
        if not ridge:
            st.info("Ridge ratings populate once 2026 play-by-play data is available prior to the selected week.")
        else:
            pw = float(cfg["pass_weight"])
            rw = 1.0 - pw
            rows = []
            for tm, r in ridge.items():
                net_epa = pw * (r["pass_off"] + r["pass_def"]) + rw * (r["rush_off"] + r["rush_def"])
                d_deep, d_short = ds_map.get(tm, (0.0, 0.0))
                rows.append({
                    "Team": tm,
                    "Net Rating": round(net_epa * 58.0, 1),
                    "Pass Off": round(r["pass_off"], 3),
                    "Pass Def": round(r["pass_def"], 3),
                    "Rush Off": round(r["rush_off"], 3),
                    "Rush Def": round(r["rush_def"], 3),
                    "PROE %": proe_map.get(tm, 0.0),
                    "Deep Def": d_deep,
                })
            df_r = pd.DataFrame(rows).sort_values("Net Rating", ascending=False)
            st.caption("Simultaneous L2-Regularized EPA/play (garbage time removed, explosive plays dampened). Positive Def = better defense.")
            st.dataframe(df_r, use_container_width=True, hide_index=True, height=340)