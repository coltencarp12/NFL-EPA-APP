import html
import streamlit as st
import numpy as np

from colten_engine import (
    american_to_decimal,
    decimal_to_american,
    format_odds,
    prob_to_american,
)


def _clean_html(raw: str) -> str:
    """Strips blank lines and leading indentation so Streamlit never renders HTML as a code block."""
    return "\n".join(line.strip() for line in str(raw).splitlines() if line.strip())


# =========================================================
# 1. SPORTSBOOK CSS, FONTS & STICKY BOTTOM NAV STYLING
# =========================================================
def inject_sportsbook_css():
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Inter:wght@400;600;700;800&display=swap');

html, body, [data-testid="stAppViewContainer"], .main {
    overflow-x: hidden !important;
    background-color: #0B1117 !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {
    display: none !important;
    visibility: hidden !important;
}
.block-container {
    padding-top: 0.65rem !important;
    padding-bottom: 5.2rem !important;
    padding-left: 0.78rem !important;
    padding-right: 0.78rem !important;
    max-width: 920px !important;
    margin: 0 auto !important;
}

/* Condensed Scoreboard Font for Titles, Scores & Odds */
.score-font {
    font-family: 'Barlow Condensed', 'Inter', sans-serif !important;
    letter-spacing: 0.4px;
}

/* Hero Stadium Banner */
.hero-banner {
    background: linear-gradient(135deg, #0C2617 0%, #10243A 55%, #0F172A 100%);
    border: 1px solid #1E3A2F;
    border-top: 3px solid #00E676;
    border-radius: 16px;
    padding: 13px 16px;
    margin-bottom: 10px;
    box-shadow: 0 6px 22px rgba(0, 0, 0, 0.48);
}
.hero-title {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 1.55rem;
    font-weight: 800;
    letter-spacing: 0.7px;
    color: #FFFFFF;
    margin: 0;
    line-height: 1.1;
}
.hero-sub {
    font-size: 0.77rem;
    color: #94A3B8;
    margin: 4px 0 0 0;
}

/* Sportsbook Cards */
.sb-card {
    background: #131C26;
    border: 1px solid #233142;
    border-radius: 14px;
    padding: 12px 14px;
    margin-bottom: 8px;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.28);
}
.sb-matchup-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 6px;
}
.sb-teams-inline {
    display: flex;
    align-items: center;
    gap: 7px;
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 1.22rem;
    font-weight: 800;
    color: #F8FAFC;
    letter-spacing: 0.4px;
}
.team-logo-md {
    width: 28px;
    height: 28px;
    object-fit: contain;
    vertical-align: middle;
    filter: drop-shadow(0 1px 3px rgba(0,0,0,0.55));
}
.team-logo-sm {
    width: 20px;
    height: 20px;
    object-fit: contain;
    vertical-align: middle;
}
.sb-score {
    font-size: 0.85rem;
    color: #94A3B8;
    margin-top: 4px;
}
.sb-score-num {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 1.05rem;
    font-weight: 700;
    color: #F8FAFC;
}

/* Badges & Factor Tags */
.edge-badge-strong {
    display: inline-block;
    background: rgba(0, 230, 118, 0.16);
    color: #00E676;
    border: 1px solid #00E676;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.71rem;
    font-weight: 800;
}
.edge-badge-mild {
    display: inline-block;
    background: rgba(56, 189, 248, 0.15);
    color: #38BDF8;
    border: 1px solid #38BDF8;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.71rem;
    font-weight: 800;
}
.edge-badge-even {
    display: inline-block;
    background: rgba(148, 163, 184, 0.14);
    color: #CBD5E1;
    border: 1px solid #475569;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.71rem;
    font-weight: 700;
}
.wx-pill {
    display: inline-block;
    background: #0F1722;
    border: 1px solid #28384A;
    border-radius: 8px;
    padding: 3px 8px;
    font-size: 0.74rem;
    color: #CBD5E1;
    margin-top: 6px;
}
.wx-pill-alert {
    display: inline-block;
    background: rgba(245, 158, 11, 0.15);
    border: 1px solid #F59E0B;
    border-radius: 8px;
    padding: 3px 8px;
    font-size: 0.74rem;
    color: #FDE68A;
    font-weight: 700;
    margin-top: 6px;
}
.factor-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-top: 6px;
}
.factor-tag {
    background: #0F1722;
    border: 1px solid #203042;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 0.70rem;
    color: #94A3B8;
}
.sig-tag {
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.45);
    color: #7DD3FC;
    border-radius: 6px;
    padding: 1px 6px;
    font-size: 0.68rem;
    font-weight: 700;
}

/* Player Avatar & Animated Jersey */
.player-avatar-wrap {
    position: relative;
    width: 50px;
    height: 50px;
    flex-shrink: 0;
}
.player-headshot {
    width: 50px;
    height: 50px;
    border-radius: 50%;
    object-fit: cover;
    object-position: top center;
    background: #0F172A;
}
.jersey-num-pill {
    position: absolute;
    bottom: -3px;
    right: -4px;
    font-size: 0.63rem;
    font-weight: 900;
    padding: 1px 5px;
    border-radius: 999px;
    border: 1.5px solid #0B1117;
    line-height: 1.2;
}
@keyframes jerseyFloat {
    0%, 100% { transform: translateY(0px) scale(1); }
    50% { transform: translateY(-2px) scale(1.03); }
}
.jersey-svg-wrap {
    width: 50px;
    height: 50px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    animation: jerseyFloat 3.2s ease-in-out infinite;
    filter: drop-shadow(0 3px 6px rgba(0, 0, 0, 0.55));
}

/* Pixel-Exact Last-5 Visual Hit-Rate Bars */
.l5-box {
    background: #0D141D;
    border: 1px solid #1E2C3B;
    border-radius: 10px;
    padding: 7px 10px 6px 10px;
    margin-top: 8px;
}
.l5-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.70rem;
    color: #94A3B8;
    margin-bottom: 4px;
}
.l5-chart {
    position: relative;
    height: 56px;
    margin-top: 16px;
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 6px;
    border-bottom: 1px solid #1E293B;
    overflow: visible;
}
.l5-dash-line {
    position: absolute;
    left: 0;
    right: 0;
    height: 0;
    border-top: 1.5px dashed #FACC15;
    pointer-events: none;
    z-index: 3;
}
.l5-col {
    flex: 1;
    height: 56px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-end;
    position: relative;
    z-index: 1;
    overflow: visible;
}
.l5-val {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 0.74rem;
    font-weight: 800;
    color: #E2E8F0;
    line-height: 1;
    margin-bottom: 3px;
    flex-shrink: 0;
    text-shadow: 0 1px 3px rgba(0,0,0,0.85);
}
.l5-bar-hit {
    width: 72%;
    max-width: 34px;
    flex-shrink: 0;
    background: linear-gradient(180deg, #00E676 0%, #059669 100%);
    border-radius: 4px 4px 0 0;
}
.l5-bar-miss {
    width: 72%;
    max-width: 34px;
    flex-shrink: 0;
    background: linear-gradient(180deg, #F87171 0%, #B91C1C 100%);
    border-radius: 4px 4px 0 0;
}
.l5-opps {
    display: flex;
    justify-content: space-between;
    gap: 6px;
    margin-top: 4px;
}
.l5-opp {
    flex: 1;
    text-align: center;
    font-size: 0.65rem;
    color: #64748B;
    font-weight: 700;
}

/* Model vs Vegas Probability Bars */
.prob-wrap { margin: 7px 0 4px 0; }
.prob-labels {
    display: flex;
    justify-content: space-between;
    font-size: 0.76rem;
    color: #CBD5E1;
    margin-bottom: 3px;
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

/* Sportsbook Light-Up Buttons */
div.stButton > button {
    border-radius: 11px !important;
    font-weight: 700 !important;
    font-size: 0.83rem !important;
    padding: 0.48rem 0.50rem !important;
    transition: transform 0.06s ease, box-shadow 0.12s ease, border-color 0.12s ease !important;
    line-height: 1.22 !important;
}
div.stButton > button img {
    height: 19px !important;
    width: 19px !important;
    object-fit: contain !important;
    vertical-align: middle !important;
    margin: 0 3px !important;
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
    box-shadow: 0 0 15px rgba(0, 230, 118, 0.50) !important;
}

/* Sticky Bottom Navigation Bar (6 Tabs: Games, Sim, Props, Parlays, Slip, Lab) */
[data-testid="stBottom"] {
    background: rgba(11, 17, 23, 0.96) !important;
    backdrop-filter: blur(12px) !important;
    -webkit-backdrop-filter: blur(12px) !important;
    border-top: 1px solid #233447 !important;
    padding: 6px 0 8px 0 !important;
    z-index: 999 !important;
}
[data-testid="stBottom"] > div {
    max-width: 920px !important;
    margin: 0 auto !important;
    padding: 0 6px !important;
}
[data-testid="stBottom"] [data-testid="stHorizontalBlock"],
div[data-testid="stVerticalBlock"]:has(.colten-bottom-fallback) [data-testid="stHorizontalBlock"] {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    gap: 4px !important;
}
[data-testid="stBottom"] [data-testid="stColumn"],
div[data-testid="stVerticalBlock"]:has(.colten-bottom-fallback) [data-testid="stColumn"] {
    min-width: 0 !important;
    flex: 1 1 0 !important;
    width: 16.66% !important;
}
[data-testid="stBottom"] div.stButton > button,
div[data-testid="stVerticalBlock"]:has(.colten-bottom-fallback) div.stButton > button {
    padding: 0.34rem 0.10rem !important;
    font-size: 0.68rem !important;
    border-radius: 10px !important;
    min-height: 44px !important;
}
div[data-testid="stVerticalBlock"]:has(> div .colten-bottom-fallback) {
    position: fixed !important;
    bottom: 0 !important;
    left: 0 !important;
    right: 0 !important;
    background: rgba(11, 17, 23, 0.96) !important;
    backdrop-filter: blur(12px) !important;
    border-top: 1px solid #233447 !important;
    padding: 6px 6px 10px 6px !important;
    z-index: 999 !important;
}

/* Slip Strip, Correlation & Verdict Boxes */
.slip-strip {
    background: linear-gradient(90deg, #0E2F1E 0%, #12263A 100%);
    border: 1px solid #00E676;
    border-radius: 12px;
    padding: 9px 13px;
    margin-bottom: 10px;
    box-shadow: 0 0 14px rgba(0, 230, 118, 0.2);
}
.verdict-good {
    background: rgba(0, 230, 118, 0.12);
    border: 1px solid #00E676;
    border-left: 5px solid #00E676;
    border-radius: 12px;
    padding: 11px 13px;
    margin-top: 8px;
}
.verdict-mid {
    background: rgba(250, 204, 21, 0.10);
    border: 1px solid #FACC15;
    border-left: 5px solid #FACC15;
    border-radius: 12px;
    padding: 11px 13px;
    margin-top: 8px;
}
.verdict-bad {
    background: rgba(248, 113, 113, 0.12);
    border: 1px solid #F87171;
    border-left: 5px solid #F87171;
    border-radius: 12px;
    padding: 11px 13px;
    margin-top: 8px;
}
.corr-pos {
    background: rgba(0, 230, 118, 0.10);
    border: 1px solid rgba(0, 230, 118, 0.45);
    border-radius: 10px;
    padding: 8px 11px;
    margin-top: 6px;
    font-size: 0.79rem;
}
.corr-warn {
    background: rgba(250, 204, 21, 0.10);
    border: 1px solid rgba(250, 204, 21, 0.55);
    border-radius: 10px;
    padding: 8px 11px;
    margin-top: 6px;
    font-size: 0.79rem;
}
.corr-info {
    background: rgba(56, 189, 248, 0.10);
    border: 1px solid rgba(56, 189, 248, 0.45);
    border-radius: 10px;
    padding: 8px 11px;
    margin-top: 6px;
    font-size: 0.79rem;
}
</style>
""",
        unsafe_allow_html=True,
    )


# =========================================================
# 2. GRAPHIC HTML HELPERS (LOGOS, JERSEYS, PIXEL-EXACT LAST-5 BARS)
# =========================================================
def team_logo_html(team: str, team_meta: dict, cls: str = "team-logo-md") -> str:
    url = team_meta.get(team, {}).get("logo", "")
    return f'<img src="{html.escape(url)}" class="{cls}" alt="{html.escape(team)}" />' if url else ""


def team_logo_md(team: str, team_meta: dict) -> str:
    url = team_meta.get(team, {}).get("logo", "")
    return f"![{team}]({url}) " if url else ""


def jersey_svg_html(jersey_num: str, primary: str, secondary: str) -> str:
    num_txt = html.escape(jersey_num or "?")
    p_col = html.escape(primary or "#1E293B")
    s_col = html.escape(secondary or "#00E676")
    return (
        f'<div class="jersey-svg-wrap">'
        f'<svg viewBox="0 0 64 64" width="48" height="48" xmlns="http://www.w3.org/2000/svg">'
        f'<path d="M18 8 L25 8 C26 13 38 13 39 8 L46 8 L58 18 L52 29 L46 25 L46 57 L18 57 L18 25 L12 29 L6 18 Z" '
        f'fill="{p_col}" stroke="{s_col}" stroke-width="2.6" stroke-linejoin="round"/>'
        f'<path d="M24 8 C26 14 38 14 40 8" fill="none" stroke="{s_col}" stroke-width="2.6"/>'
        f'<text x="32" y="42" text-anchor="middle" fill="#FFFFFF" font-family="Barlow Condensed,Arial,sans-serif" '
        f'font-size="21" font-weight="900" stroke="#0B1117" stroke-width="0.9">{num_txt}</text>'
        f'</svg></div>'
    )


def player_visual_html(headshot_url: str, jersey_num: str, team: str, team_meta: dict, style: str = "📸 Photos") -> str:
    info = team_meta.get(team, {})
    primary = info.get("color", "#1E293B")
    secondary = info.get("color2", "#00E676")
    if style == "👕 Jerseys" or not headshot_url:
        return jersey_svg_html(jersey_num, primary, secondary)
    badge = (
        f'<span class="jersey-num-pill" style="background:{html.escape(primary)}; color:#FFFFFF;">#{html.escape(jersey_num)}</span>'
        if jersey_num
        else ""
    )
    return (
        f'<div class="player-avatar-wrap">'
        f'<img src="{html.escape(headshot_url)}" class="player-headshot" '
        f'style="border:2px solid {html.escape(primary)};" alt="" />'
        f'{badge}</div>'
    )


def last5_chart_html(values: list, labels: list, line: float, is_td: bool = False) -> str:
    """Pixel-exact 5-bar hit-rate chart where bars and the dashed line share the same 56px scale."""
    if not values:
        return ""
    clean_vals = [max(0.0, float(v)) for v in values]
    n = len(clean_vals)
    thresh = 0.5 if is_td else max(0.0, float(line))
    hits = sum((v >= 1.0 if is_td else v > thresh) for v in clean_vals)
    hit_color = "#00E676" if hits / n >= 0.6 else ("#FACC15" if hits / n >= 0.4 else "#F87171")

    plot_h = 56.0
    max_val = max(max(clean_vals), thresh, 1.0) * 1.10
    line_px = int(round((thresh / max_val) * plot_h))
    line_px = max(4, min(int(plot_h) - 4, line_px))

    cols_html = ""
    opps_html = ""
    for i, val in enumerate(clean_vals):
        is_hit = (val >= 1.0) if is_td else (val > thresh)
        bar_cls = "l5-bar-hit" if is_hit else "l5-bar-miss"

        bar_px = int(round((val / max_val) * plot_h)) if val > 0 else 2
        # Guarantee visual honesty: every green hit bar visually clears the dashed line; every red miss stays under it
        if is_hit and bar_px <= line_px:
            bar_px = min(int(plot_h), line_px + 2)
        elif (not is_hit) and val < thresh and bar_px >= line_px:
            bar_px = max(2, line_px - 2)
        bar_px = max(2, min(int(plot_h), bar_px))

        val_txt = f"{int(round(val))}" if (is_td or abs(val - round(val)) < 1e-6) else f"{val:.1f}"
        opp_txt = html.escape(str(labels[i])[:4]) if i < len(labels) and labels[i] else f"G{i+1}"

        cols_html += (
            f'<div class="l5-col">'
            f'<div class="l5-val">{val_txt}</div>'
            f'<div class="{bar_cls}" style="height:{bar_px}px;"></div>'
            f'</div>'
        )
        opps_html += f'<div class="l5-opp">{opp_txt}</div>'

    line_lbl = "1+ TD Line" if is_td else f"Line: {line}"
    hit_lbl = f"{hits}/{n} TD" if is_td else f"{hits}/{n} Over"

    return (
        f'<div class="l5-box">'
        f'<div class="l5-head">'
        f'<span>Last {n} Games • <span style="color:#FACC15;">- - {line_lbl}</span></span>'
        f'<b style="color:{hit_color};">{hit_lbl}</b>'
        f'</div>'
        f'<div class="l5-chart">'
        f'<div class="l5-dash-line" style="bottom:{line_px}px;"></div>'
        f'{cols_html}'
        f'</div>'
        f'<div class="l5-opps">{opps_html}</div>'
        f'</div>'
    )


# =========================================================
# 3. STICKY BOTTOM NAVIGATION BAR (6 TABS INCLUDING DEDICATED SIM)
# =========================================================
def render_sticky_bottom_nav(active_nav: str, slip_count: int, on_nav_click):
    """Thumb-friendly 6-tab bottom navigation pinned to the viewport bottom."""
    slip_lbl = f"🎫\nSlip ({slip_count})" if slip_count > 0 else "🎫\nSlip"
    tabs = [
        ("🏈 Games",    "🏈\nGames"),
        ("🎮 Sim",      "🎮\nSim"),
        ("🎯 Props",    "🎯\nProps"),
        ("⚡ Parlays",  "⚡\nParlays"),
        ("🎫 Bet Slip", slip_lbl),
        ("🧪 Lab",      "🧪\nLab"),
    ]

    def draw_bar():
        cols = st.columns(6)
        for col, (nav_id, label) in zip(cols, tabs):
            is_active = (active_nav == nav_id)
            with col:
                st.button(
                    label,
                    key=f"bnav_{nav_id}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                    on_click=on_nav_click,
                    args=(nav_id,),
                )

    if hasattr(st, "bottom"):
        with st.bottom:
            draw_bar()
    else:
        with st.container():
            st.markdown('<div class="colten-bottom-fallback"></div>', unsafe_allow_html=True)
            draw_bar()


# =========================================================
# 4. GAME CARD, LOGO PICKERS & PARLAY CARD RENDERERS
# =========================================================
def render_game_card_html(g: dict, team_meta: dict) -> str:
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

    away_pts = float(g.get("proj_away", g.get("away_pts", 21.0)))
    home_pts = float(g.get("proj_home", g.get("home_pts", 21.0)))
    disp_total = away_pts + home_pts

    away_logo = team_logo_html(g["away"], team_meta, "team-logo-md")
    home_logo = team_logo_html(g["home"], team_meta, "team-logo-md")
    accent_color = team_meta.get(fav_name, {}).get("color", "#00E676")
    wx = g["wx"]
    wx_cls = "wx-pill-alert" if wx["is_bad"] else "wx-pill"
    factor_html = "".join(f'<span class="factor-tag">{html.escape(f)}</span>' for f in g["factors"])

    return _clean_html(
        f"""
        <div class="sb-card" style="border-top: 3px solid {html.escape(accent_color)};">
            <div class="sb-matchup-row">
                <div class="sb-teams-inline">
                    {away_logo} <span>{g["away"]}</span>
                    <span style="color:#64748B; font-size:0.90rem;">@</span>
                    {home_logo} <span>{g["home"]}</span>
                </div>
                {badge}
            </div>
            <div class="sb-score">
                Projected Score: <span class="sb-score-num">{g["away"]} {away_pts:.1f} – {g["home"]} {home_pts:.1f}</span>
                &nbsp;•&nbsp; Total: <span class="sb-score-num">{disp_total:.1f}</span>
            </div>
            <div class="{wx_cls}">{wx["icon"]} {html.escape(wx["label"])}</div>
            <div class="factor-strip">{factor_html}</div>
            <div class="prob-wrap">
                <div class="prob-labels"><span>🟢 4th &amp; Edge Win Chance ({fav_name})</span><b style="color:#00E676;">{m_pct:.0f}%</b></div>
                <div class="prob-track"><div class="prob-fill-model" style="width:{m_pct:.0f}%;"></div></div>
            </div>
            <div class="prob-wrap">
                <div class="prob-labels"><span>🔵 Vegas Implied Chance ({fav_name})</span><b style="color:#38BDF8;">{v_pct:.0f}%</b></div>
                <div class="prob-track"><div class="prob-fill-vegas" style="width:{v_pct:.0f}%;"></div></div>
            </div>
            <div style="font-size:0.78rem; color:#94A3B8; margin-top:6px;">💡 {html.escape(g["reason"])}</div>
        </div>
        """
    )


def render_hidden_players_bar(hidden_players: dict, prefix: str, on_unhide, on_unhide_all):
    if not hidden_players:
        return
    with st.expander(f"👁️ Hidden Players ({len(hidden_players)}) — Excluded from Props & Parlays", expanded=False):
        h_cols = st.columns(2)
        for idx, (pid, pname) in enumerate(list(hidden_players.items())):
            with h_cols[idx % 2]:
                st.button(
                    f"↩ Restore {pname}",
                    key=f"{prefix}_unhide_{pid}",
                    use_container_width=True,
                    on_click=on_unhide,
                    args=(pid,),
                )
        st.button(
            "Restore All Hidden Players",
            key=f"{prefix}_unhide_all",
            type="secondary",
            use_container_width=True,
            on_click=on_unhide_all,
        )


def render_game_logo_picker(games_list: list[dict], team_meta: dict, state_key: str, prefix: str, on_select) -> dict:
    matchup_names = [g["matchup"] for g in games_list]
    if state_key not in st.session_state or st.session_state[state_key] not in matchup_names:
        st.session_state[state_key] = matchup_names[0]
    cur_g = next(g for g in games_list if g["matchup"] == st.session_state[state_key])

    alogo = team_logo_html(cur_g["away"], team_meta, "team-logo-md")
    hlogo = team_logo_html(cur_g["home"], team_meta, "team-logo-md")
    wx = cur_g["wx"]
    wx_cls = "wx-pill-alert" if wx["is_bad"] else "wx-pill"
    away_pts = float(cur_g.get("proj_away", cur_g.get("away_pts", 21.0)))
    home_pts = float(cur_g.get("proj_home", cur_g.get("home_pts", 21.0)))

    st.markdown(
        _clean_html(
            f"""
            <div class="sb-card" style="padding:10px 13px; border-left:4px solid #00E676;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                    <div class="sb-teams-inline">
                        {alogo} <span>{cur_g['away']}</span>
                        <span style="color:#64748B; font-size:0.85rem;">@</span>
                        {hlogo} <span>{cur_g['home']}</span>
                    </div>
                    <span style="font-size:0.78rem; color:#94A3B8;">Projected: <b style="color:#F8FAFC;">{away_pts:.1f} – {home_pts:.1f}</b></span>
                </div>
                <div class="{wx_cls}">{wx['icon']} {html.escape(wx['label'])}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    with st.expander("🔄 Tap to Switch Game (Team Logos)", expanded=False):
        cols = st.columns(2)
        for idx, g in enumerate(games_list):
            is_sel = g["matchup"] == st.session_state[state_key]
            a_md = team_logo_md(g["away"], team_meta)
            h_md = team_logo_md(g["home"], team_meta)
            wx_ic = f" {g['wx']['icon']}" if g["wx"]["is_bad"] else ""
            label = f"{'✓ ' if is_sel else ''}{a_md}{g['away']} @ {h_md}{g['home']}{wx_ic}"
            with cols[idx % 2]:
                st.button(
                    label,
                    key=f"{prefix}_gm_{g['matchup']}",
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                    on_click=on_select,
                    args=(state_key, g["matchup"]),
                )
    return cur_g


def render_team_logo_picker(games_list: list[dict], team_meta: dict, state_key: str, prefix: str, on_select) -> str:
    teams_in_week = sorted({t for g in games_list for t in (g["away"], g["home"])})
    if state_key not in st.session_state or st.session_state[state_key] not in teams_in_week:
        st.session_state[state_key] = teams_in_week[0]
    cur_t = st.session_state[state_key]

    cur_game = next((g for g in games_list if cur_t in (g["away"], g["home"])), None)
    opp_txt = ""
    if cur_game:
        opp = cur_game["home"] if cur_game["away"] == cur_t else cur_game["away"]
        opp_txt = f"vs {opp} • {cur_game['wx']['icon']} {cur_game['wx']['label']}"

    tlogo = team_logo_html(cur_t, team_meta, "team-logo-md")
    nick = team_meta.get(cur_t, {}).get("nick", cur_t)
    st.markdown(
        _clean_html(
            f"""
            <div class="sb-card" style="padding:10px 13px; border-left:4px solid #38BDF8;">
                <div class="sb-teams-inline">{tlogo} <span>{html.escape(nick)} ({cur_t}) — Team Players Only</span></div>
                <div style="font-size:0.76rem; color:#94A3B8; margin-top:4px;">{html.escape(opp_txt)}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    with st.expander("🛡️ Tap to Pick a Team (Team Logos)", expanded=False):
        cols = st.columns(3)
        for idx, tm in enumerate(teams_in_week):
            is_sel = tm == cur_t
            t_md = team_logo_md(tm, team_meta)
            with cols[idx % 3]:
                st.button(
                    f"{'✓ ' if is_sel else ''}{t_md}{tm}",
                    key=f"{prefix}_tm_{tm}",
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                    on_click=on_select,
                    args=(state_key, tm),
                )
    return cur_t


def render_parlay_card(title: str, subtitle: str, accent: str, legs: list[dict], team_meta: dict, btn_key: str, on_load):
    if not legs:
        st.warning(f"Not enough active picks available to build {title}.")
        return
    comb_prob = float(np.prod([float(l.get("model_prob", 0.5)) for l in legs]))
    comb_dec = float(np.prod([american_to_decimal(int(l.get("book_odds", l.get("odds", -110)))) for l in legs]))
    est_book_odds = decimal_to_american(comb_dec)
    model_fair_odds = prob_to_american(comb_prob)
    book_imp_prob = (1.0 / comb_dec) * 100
    payout_10 = 10.0 * comb_dec

    leg_html = ""
    for l in legs:
        tlogo = team_logo_html(l.get("team", ""), team_meta, "team-logo-sm")
        l_odds = int(l.get("book_odds", l.get("odds", -110)))
        l_detail = str(l.get("detail") or "")
        l_meta = f"{l.get('game', '')} • {l.get('market', '')}" + (f" • {l_detail}" if l_detail else "")
        leg_html += (
            f"<div style='padding:6px 0; border-bottom:1px solid #1E293B; display:flex; justify-content:space-between; align-items:center; gap:8px;'>"
            f"<div style='display:flex; align-items:center; gap:8px;'>{tlogo}"
            f"<div><b style='color:#F8FAFC; font-size:0.87rem;'>{html.escape(str(l.get('label', '')))}</b><br/>"
            f"<span style='font-size:0.73rem; color:#94A3B8;'>{html.escape(l_meta)}</span></div></div>"
            f"<div style='text-align:right; white-space:nowrap;'><span class='score-font' style='color:{accent}; font-weight:800; font-size:1.0rem;'>{format_odds(l_odds)}</span><br/>"
            f"<span style='font-size:0.72rem; color:#CBD5E1;'>{float(l.get('model_prob', 0.5))*100:.0f}%</span></div></div>"
        )

    st.markdown(
        _clean_html(
            f"""
            <div class="sb-card" style="border-left: 5px solid {accent};">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                    <div>
                        <div style="font-size:1.03rem; font-weight:800; color:#FFFFFF;">{title}</div>
                        <div style="font-size:0.76rem; color:#94A3B8;">{subtitle} • {len(legs)} Legs</div>
                    </div>
                    <div style="text-align:right;">
                        <div class="score-font" style="font-size:1.45rem; font-weight:800; color:{accent}; line-height:1;">{format_odds(est_book_odds)}</div>
                        <div style="font-size:0.73rem; color:#CBD5E1;">$10 pays <b>${payout_10:,.2f}</b></div>
                    </div>
                </div>
                <div style="display:flex; gap:12px; margin:9px 0 7px 0; background:#0F1722; padding:7px 10px; border-radius:10px; font-size:0.78rem; flex-wrap:wrap;">
                    <div>Fair Odds: <b style="color:#00E676;">{format_odds(model_fair_odds)}</b></div>
                    <div>Win Chance: <b style="color:#00E676;">{comb_prob*100:.1f}%</b></div>
                    <div>Vegas Implied: <b style="color:#38BDF8;">{book_imp_prob:.1f}%</b></div>
                </div>
                {leg_html}
            </div>
            """
        ),
        unsafe_allow_html=True,
    )
    st.button(
        "🎫 Load into Bet Slip & Compare FD/DK",
        key=btn_key,
        type="primary",
        use_container_width=True,
        on_click=on_load,
        args=(legs,),
    )


# =========================================================
# 5. GAME CENTER DEEP-DIVE POPUP (st.dialog)
# =========================================================
@st.dialog("🏟️ 4th & Edge Game Center", width="large")
def open_game_center_dialog(g: dict, team_meta: dict, game_legs: list[dict], hidden_ids: set[str], on_toggle_leg):
    dd = g["deep_dive"]
    bd = dd["breakdown"]
    wx = g["wx"]
    alogo = team_logo_html(g["away"], team_meta, "team-logo-md")
    hlogo = team_logo_html(g["home"], team_meta, "team-logo-md")
    away_pts = float(g.get("proj_away", g.get("away_pts", 21.0)))
    home_pts = float(g.get("proj_home", g.get("home_pts", 21.0)))

    st.markdown(
        _clean_html(
            f"""
            <div class="sb-card" style="padding:11px 13px; border-top:3px solid #00E676;">
                <div class="sb-teams-inline" style="justify-content:center;">
                    {alogo} <span>{g['away']} {away_pts:.1f}</span>
                    <span style="color:#64748B;">@</span>
                    {hlogo} <span>{g['home']} {home_pts:.1f}</span>
                </div>
                <div style="text-align:center; font-size:0.78rem; color:#94A3B8; margin-top:4px;">
                    {wx['icon']} {html.escape(wx['label'])} • 🦓 Ref: <b>{html.escape(dd['ref_name'])}</b>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    st.markdown("#### 📊 Team-vs-Team Tale of the Tape")
    comp_rows = [
        ("Offense Power Rank",     f"#{dd['away_off_rk']}",            f"#{dd['home_off_rk']}"),
        ("Defense Power Rank",     f"#{dd['away_def_rk']}",            f"#{dd['home_def_rk']}"),
        ("Offense Efficiency",     f"{dd['away_epa']:+.3f}",           f"{dd['home_epa']:+.3f}"),
        ("Defense Allowed",        f"{dd['away_def_epa']:+.3f}",       f"{dd['home_def_epa']:+.3f}"),
        ("Pass-Heavy Rate (PROE)", f"{dd['away_proe']:+.1f}%",         f"{dd['home_proe']:+.1f}%"),
        ("O-Line Pressure Allow",  f"{dd['away_press_alw']:.1f}%",     f"{dd['home_press_alw']:.1f}%"),
        ("D-Line Pressure Rate",   f"{dd['away_dl_press']:.1f}%",      f"{dd['home_dl_press']:.1f}%"),
        ("Red-Zone TD Rate",       f"{dd['away_rz']:.1f}%",            f"{dd['home_rz']:.1f}%"),
        ("Special Teams Impact",   f"{dd['away_st']:+.2f}",            f"{dd['home_st']:+.2f}"),
        ("Days of Rest",           f"{dd['away_rest']} days",          f"{dd['home_rest']} days"),
    ]
    tbl_html = (
        f"<table style='width:100%; border-collapse:collapse; font-size:0.80rem;'>"
        f"<tr style='border-bottom:1px solid #263547; color:#94A3B8;'>"
        f"<th style='text-align:left; padding:5px;'>Stat</th>"
        f"<th style='text-align:center; padding:5px;'>{g['away']}</th>"
        f"<th style='text-align:center; padding:5px;'>{g['home']}</th></tr>"
    )
    for label, av, hv in comp_rows:
        tbl_html += (
            f"<tr style='border-bottom:1px solid #1B2735;'>"
            f"<td style='padding:5px; color:#CBD5E1;'>{label}</td>"
            f"<td style='text-align:center; padding:5px; font-weight:700; color:#F8FAFC;'>{av}</td>"
            f"<td style='text-align:center; padding:5px; font-weight:700; color:#F8FAFC;'>{hv}</td></tr>"
        )
    tbl_html += "</table>"
    st.markdown(tbl_html, unsafe_allow_html=True)

    st.markdown("#### 🧠 Why the Line Moved (Point Adjustments)")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Home/Alt", f"{bd['hfa']:+.1f}")
    a2.metric("Rest Edge", f"{bd['rest_diff']:+.1f}")
    a3.metric("Trenches", f"{bd['trench_diff']:+.1f}")
    a4.metric("Weather Tot", f"{wx['total_adj']:+.1f}")

    b1, b2, b3, b4 = st.columns(4)
    b1.metric("TO Luck", f"{bd['to_diff']:+.1f}")
    b2.metric("Spec Teams", f"{bd['st_diff']:+.1f}")
    b3.metric("Pace Tot", f"{bd['pace_pts']:+.1f}")
    b4.metric("Ref Crew", f"{bd['ref_tot_adj']:+.1f}")
    st.caption(f"Positive spread adjustments favor **{g['home']}**; negative values favor **{g['away']}**.")

    st.markdown("#### 🎯 Top 3 Best Value Picks in This Game")
    top_edges = sorted(
        [
            l for l in game_legs
            if l["type_group"] != "game" and not any(pid in hidden_ids for pid in l.get("player_ids", []))
        ],
        key=lambda x: x.get("ev", 0.0),
        reverse=True,
    )[:3]

    if not top_edges:
        st.info("No player prop edges qualified yet for this matchup.")
    else:
        for leg in top_edges:
            sel = leg["id"] in st.session_state.slip
            ev_pct = leg.get("ev", 0.0) * 100.0
            l_odds = int(leg.get("book_odds", leg.get("odds", -110)))
            c1, c2 = st.columns([3.3, 1.3])
            with c1:
                st.markdown(
                    f"**{leg['label']}** ({format_odds(l_odds)})  \n"
                    f"<span style='font-size:0.78rem; color:#94A3B8;'>{html.escape(str(leg.get('detail', '')))} • Edge: <b style='color:#00E676;'>{ev_pct:+.1f}%</b></span>",
                    unsafe_allow_html=True,
                )
            with c2:
                st.button(
                    "✓ In Slip" if sel else "+ Add",
                    key=f"dlg_add_{leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                    on_click=on_toggle_leg,
                    args=(leg,),
                )