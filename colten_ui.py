import html
import re
import streamlit as st
import numpy as np

from colten_engine import (
    american_to_decimal,
    decimal_to_american,
    format_odds,
    prob_to_american,
)

# Fallback team colors for copyright-safe broadcast badges
_FALLBACK_TEAM_COLORS = {
    "ARI": ("#97233F", "#FFB612"),
    "ATL": ("#A71930", "#A5ACAF"),
    "BAL": ("#241773", "#9E7C0C"),
    "BUF": ("#00338D", "#C60C30"),
    "CAR": ("#0085CA", "#BFC0BF"),
    "CHI": ("#0B162A", "#C83803"),
    "CIN": ("#FB4F14", "#111111"),
    "CLE": ("#311D00", "#FF3C00"),
    "DAL": ("#041E42", "#869397"),
    "DEN": ("#FB4F14", "#002244"),
    "DET": ("#0076B6", "#B0B7BC"),
    "GB":  ("#203731", "#FFB612"),
    "HOU": ("#03202F", "#A71930"),
    "IND": ("#002C5F", "#A2AAAD"),
    "JAX": ("#006778", "#D7A22A"),
    "KC":  ("#E31837", "#FFB81C"),
    "LA":  ("#003594", "#FFA300"),
    "LAR": ("#003594", "#FFA300"),
    "LAC": ("#0080C6", "#FFC20E"),
    "LV":  ("#101820", "#A5ACAF"),
    "MIA": ("#008E97", "#FC4C02"),
    "MIN": ("#4F2683", "#FFC62F"),
    "NE":  ("#002244", "#C60C30"),
    "NO":  ("#101820", "#D3BC8D"),
    "NYG": ("#0B2265", "#A71930"),
    "NYJ": ("#125740", "#FFFFFF"),
    "PHI": ("#004C54", "#A5ACAF"),
    "PIT": ("#101820", "#FFB612"),
    "SEA": ("#002244", "#69BE28"),
    "SF":  ("#AA0000", "#B3995D"),
    "TB":  ("#D50A0A", "#B1BABF"),
    "TEN": ("#0C2340", "#4B92DB"),
    "WAS": ("#5A1414", "#FFB612"),
}

_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U0000FE00-\U0000FE0F"
    "\U0000200D"
    "]+",
    flags=re.UNICODE,
)


def _clean_html(raw: str) -> str:
    """Strips blank lines and leading indentation so Streamlit never renders HTML as a code block."""
    return "\n".join(line.strip() for line in str(raw).splitlines() if line.strip())


def strip_emojis(text: str) -> str:
    """Removes iOS/Unicode emojis while keeping normal text, punctuation, and symbols."""
    cleaned = _EMOJI_RE.sub("", str(text or ""))
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def clean_brand_text(text: str) -> str:
    """Strips emojis and replaces any leftover legacy branding with 4th & Edge terminology."""
    s = strip_emojis(text)
    s = re.sub(r"(?i)the\s+colten\s+model", "4th & Edge", s)
    s = re.sub(r"(?i)colten\s*wx", "Weather Impact", s)
    s = re.sub(r"(?i)colten\s+model", "4th & Edge", s)
    s = re.sub(r"(?i)\bcolten\b", "4th & Edge", s)
    return re.sub(r"\s{2,}", " ", s).strip()


def _hex_to_rgb(hex_col: str) -> tuple[int, int, int]:
    h = str(hex_col or "").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (30, 41, 59)
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return (30, 41, 59)


def _luminance(hex_col: str) -> float:
    r, g, b = _hex_to_rgb(hex_col)
    return 0.299 * r + 0.587 * g + 0.114 * b


def readable_accent_color(primary: str, secondary: str) -> str:
    """Returns a guaranteed high-contrast accent color for dark backgrounds."""
    for col in (secondary, primary):
        if col and _luminance(col) >= 135:
            return col
    r, g, b = _hex_to_rgb(primary or "#38BDF8")
    lr = int(round(r + (255 - r) * 0.52))
    lg = int(round(g + (255 - g) * 0.52))
    lb = int(round(b + (255 - b) * 0.52))
    cand = f"#{lr:02X}{lg:02X}{lb:02X}"
    return cand if _luminance(cand) >= 140 else "#E2E8F0"


def _get_team_colors(team: str, team_meta: dict) -> tuple[str, str]:
    ab = str(team or "NFL").upper()
    fb1, fb2 = _FALLBACK_TEAM_COLORS.get(ab, ("#1E293B", "#38BDF8"))
    info = (team_meta or {}).get(ab, {}) if isinstance(team_meta, dict) else {}
    c1 = str(info.get("color") or info.get("team_color") or fb1)
    c2 = str(info.get("color2") or info.get("team_color2") or fb2)
    return c1, c2


def _weather_svg(wx_label: str, is_bad: bool) -> str:
    low = str(wx_label or "").lower()
    stroke = "#FDE68A" if is_bad else "#94A3B8"
    if any(k in low for k in ("dome", "indoor", "retract")):
        path = '<path d="M3 15h18M5 15a7 7 0 0 1 14 0" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round"/>'
    elif any(k in low for k in ("snow", "flurr", "sleet", "blizzard")):
        path = '<path d="M12 3v18M4.5 7.5l15 9M19.5 7.5l-15 9" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>'
    elif any(k in low for k in ("rain", "shower", "storm", "drizzle")):
        path = '<path d="M6 13a4 4 0 0 1 .8-7.9A5 5 0 0 1 17 7a3.5 3.5 0 0 1 .5 6.9H6zM9 17l-1 3M14 17l-1 3" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
    elif any(k in low for k in ("wind", "gust")):
        path = '<path d="M3 9h11a2.5 2.5 0 1 0-2.5-2.5M3 14h15a2.5 2.5 0 1 1-2.5 2.5" fill="none" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>'
    else:
        path = '<circle cx="12" cy="12" r="4" fill="none" stroke="{c}" stroke-width="1.8"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6l1.4 1.4M17 17l1.4 1.4M18.4 5.6L17 7M7 17l-1.4 1.4" stroke="{c}" stroke-width="1.8" stroke-linecap="round"/>'
    return (
        f'<svg viewBox="0 0 24 24" width="14" height="14" style="vertical-align:-2px; margin-right:5px;" xmlns="http://www.w3.org/2000/svg">'
        f'{path.format(c=stroke)}</svg>'
    )


def _fmt_edge_num(val: float) -> str:
    s = f"{float(val):.1f}"
    return s[:-2] if s.endswith(".0") else s


def compute_display_spread_edge(g: dict, away_pts: float, home_pts: float) -> float:
    """Computes spread edge in points from the displayed scores against Vegas home spread."""
    lbl = str(g.get("home_sp_label") or "")
    vegas_home_margin = None
    if "pk" in lbl.lower():
        vegas_home_margin = 0.0
    else:
        m = re.search(r"([+-]?\d+(?:\.\d+)?)", lbl)
        if m:
            home_handicap = float(m.group(1))
            # If home is -3.5, Vegas expects home to win by +3.5
            vegas_home_margin = -home_handicap
    if vegas_home_margin is None:
        raw_v = g.get("vegas_spread")
        if raw_v is not None:
            vegas_home_margin = -float(raw_v)
        else:
            return float(g.get("abs_spread_edge", 0.0) or 0.0)
    model_home_margin = float(home_pts) - float(away_pts)
    return abs(model_home_margin - vegas_home_margin)


# =========================================================
# 1. SPORTSBOOK CSS, FONTS, STICKY WEEK BAR & BOTTOM NAV
# =========================================================
def inject_sportsbook_css():
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800;900&family=Inter:wght@400;600;700;800&display=swap');

html, body, [data-testid="stAppViewContainer"], .main {
    overflow-x: clip !important;
    background-color: #0B1117 !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {
    display: none !important;
    visibility: hidden !important;
}
.block-container {
    padding-top: 0.60rem !important;
    padding-bottom: 5.4rem !important;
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

/* Broadcast Team Monogram Badges (Copyright-Safe Replacement for NFL Logos) */
.tm-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-family: 'Barlow Condensed', 'Inter', sans-serif;
    font-weight: 900;
    letter-spacing: 0.06em;
    border-radius: 7px;
    line-height: 1;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.22);
    text-shadow: 0 1px 2px rgba(0, 0, 0, 0.70);
    flex-shrink: 0;
    vertical-align: middle;
}
.tm-badge-md {
    min-width: 42px;
    height: 26px;
    padding: 0 7px;
    font-size: 1.00rem;
}
.tm-badge-sm {
    min-width: 30px;
    height: 20px;
    padding: 0 5px;
    font-size: 0.79rem;
    border-radius: 5px;
}
.tm-badge-lg {
    min-width: 56px;
    height: 36px;
    padding: 0 10px;
    font-size: 1.32rem;
    border-radius: 9px;
}

/* Sticky Top Week Selector Bar */
.st-key-sticky_week_bar,
div.block-container > div > div[data-testid="stVerticalBlock"] > div:has(.sticky-week-anchor) {
    position: sticky !important;
    top: 0 !important;
    z-index: 950 !important;
    background: rgba(11, 17, 23, 0.95) !important;
    backdrop-filter: blur(12px) !important;
    -webkit-backdrop-filter: blur(12px) !important;
    padding: 6px 2px 7px 2px !important;
    margin-bottom: 6px !important;
    border-bottom: 1px solid #1E2D3D !important;
}

/* Hero Stadium Banner */
.hero-banner {
    background:
        repeating-linear-gradient(
            90deg,
            rgba(16, 85, 48, 0.40) 0px,
            rgba(16, 85, 48, 0.40) 34px,
            rgba(10, 62, 35, 0.40) 34px,
            rgba(10, 62, 35, 0.40) 68px
        ),
        linear-gradient(135deg, #071A12 0%, #0A271B 52%, #0B1220 100%);
    border: 1px solid rgba(0, 230, 118, 0.40);
    border-top: 3px solid #00E676;
    border-radius: 16px;
    padding: 13px 16px;
    margin-bottom: 8px;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
}
.hero-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
}
.hero-brand {
    display: flex;
    align-items: center;
    gap: 10px;
}
.hero-title {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 1.65rem;
    font-weight: 900;
    letter-spacing: 0.05em;
    color: #FFFFFF;
    margin: 0;
    line-height: 1.05;
    text-shadow: 0 2px 10px rgba(0, 0, 0, 0.6);
}

/* Clean Game Separator (No loading-bar look) */
.game-sep {
    height: 1px;
    background: linear-gradient(90deg, transparent 0%, rgba(148, 163, 184, 0.25) 20%, rgba(148, 163, 184, 0.25) 80%, transparent 100%);
    margin: 16px 0 14px 0;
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
    font-size: 1.24rem;
    font-weight: 800;
    color: #F8FAFC;
    letter-spacing: 0.4px;
}
.sb-score {
    font-size: 0.86rem;
    color: #94A3B8;
    margin-top: 6px;
}
.sb-score-num {
    font-family: 'Barlow Condensed', sans-serif;
    font-size: 1.12rem;
    font-weight: 800;
    color: #F8FAFC;
    letter-spacing: 0.3px;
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
    letter-spacing: 0.03em;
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
    letter-spacing: 0.03em;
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
    letter-spacing: 0.03em;
}
.wx-pill {
    display: inline-flex;
    align-items: center;
    background: #0F1722;
    border: 1px solid #28384A;
    border-radius: 8px;
    padding: 4px 9px;
    font-size: 0.75rem;
    color: #CBD5E1;
    margin-top: 7px;
}
.wx-pill-alert {
    display: inline-flex;
    align-items: center;
    background: rgba(245, 158, 11, 0.15);
    border: 1px solid #F59E0B;
    border-radius: 8px;
    padding: 4px 9px;
    font-size: 0.75rem;
    color: #FDE68A;
    font-weight: 700;
    margin-top: 7px;
}
.factor-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-top: 6px;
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

/* Compact Popover Chips for Game Factors */
[data-testid="stPopover"] > button {
    background: #0F1722 !important;
    border: 1px solid #25364A !important;
    color: #CBD5E1 !important;
    border-radius: 8px !important;
    font-size: 0.72rem !important;
    font-weight: 700 !important;
    padding: 0.24rem 0.50rem !important;
    min-height: 30px !important;
}
[data-testid="stPopover"] > button:hover {
    border-color: #38BDF8 !important;
    color: #FFFFFF !important;
}

/* Animated SVG Jersey */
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

/* Sticky Bottom Navigation Bar (6 Native-Feel Vector Icon Tabs) */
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
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 2px !important;
    padding: 0.34rem 0.10rem !important;
    font-size: 0.68rem !important;
    border-radius: 10px !important;
    min-height: 48px !important;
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

/* Slip Strip, Chalkboard, Correlation & Verdict Boxes */
.slip-strip {
    background: linear-gradient(90deg, #0E2F1E 0%, #12263A 100%);
    border: 1px solid #00E676;
    border-radius: 12px;
    padding: 9px 13px;
    margin-bottom: 10px;
    box-shadow: 0 0 14px rgba(0, 230, 118, 0.2);
}
.chalkboard-box {
    background: linear-gradient(135deg, rgba(11, 40, 27, 0.72) 0%, rgba(15, 23, 42, 0.92) 100%);
    border: 1px solid rgba(0, 230, 118, 0.28);
    border-left: 4px solid #FACC15;
    border-radius: 12px;
    padding: 10px 13px;
    margin-bottom: 10px;
    font-size: 0.83rem;
    color: #E2E8F0;
    line-height: 1.45;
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
# 2. GRAPHIC HTML HELPERS (TEAM BADGES, JERSEYS, LAST-5 BARS)
# =========================================================
def team_logo_html(team: str, team_meta: dict, cls: str = "team-logo-md") -> str:
    """Copyright-safe broadcast Team Monogram Badge in official team colors."""
    ab = str(team or "NFL").upper()
    c1, c2 = _get_team_colors(ab, team_meta)
    border_c = readable_accent_color(c1, c2)
    size_cls = "tm-badge-sm" if "sm" in cls else ("tm-badge-lg" if "lg" in cls else "tm-badge-md")
    return (
        f'<span class="tm-badge {size_cls}" '
        f'style="background:{html.escape(c1)}; border:1.5px solid {html.escape(border_c)}; color:#FFFFFF;">'
        f'{html.escape(ab)}</span>'
    )


def jersey_svg_html(jersey_num: str, primary: str, secondary: str) -> str:
    num_txt = html.escape(jersey_num or "?")
    p_col = html.escape(primary or "#1E293B")
    s_col = html.escape(readable_accent_color(primary, secondary))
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


def player_visual_html(headshot_url: str, jersey_num: str, team: str, team_meta: dict, style: str = "Jerseys") -> str:
    """Always renders the copyright-safe custom team jersey SVG."""
    c1, c2 = _get_team_colors(team, team_meta)
    return jersey_svg_html(jersey_num, c1, c2)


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
# 3. STICKY BOTTOM NAVIGATION BAR (6 VECTOR ICON TABS)
# =========================================================
def render_sticky_bottom_nav(active_nav: str, slip_count: int, on_nav_click):
    """Thumb-friendly 6-tab bottom navigation with crisp Material vector icons."""
    slip_lbl = f"Slip ({slip_count})" if slip_count > 0 else "Slip"
    tabs = [
        ("Games",    "Games",   ":material/sports_football:"),
        ("Sim",      "Sim",     ":material/sports_esports:"),
        ("Props",    "Props",   ":material/track_changes:"),
        ("Parlays",  "Parlays", ":material/bolt:"),
        ("Bet Slip", slip_lbl,  ":material/confirmation_number:"),
        ("Lab",      "Lab",     ":material/science:"),
    ]

    def draw_bar():
        cols = st.columns(6)
        for col, (nav_id, label, icon_name) in zip(cols, tabs):
            is_active = (active_nav == nav_id)
            with col:
                st.button(
                    label,
                    icon=icon_name,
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
# 4. GAME CARD + CLICKABLE FACTOR POPOVERS + PICKERS + PARLAY CARD
# =========================================================
def _explain_factor_tag(raw_tag: str, g: dict) -> tuple[str, str, str, str]:
    """Maps a compact game-factor pill to (clean_label, icon, popup_title, plain_english_explanation)."""
    clean = clean_brand_text(raw_tag)
    low = clean.lower()
    away = g.get("away", "Away")
    home = g.get("home", "Home")

    if low.startswith("st:") or "st " in low or "special" in low:
        return (
            clean,
            ":material/sports:",
            "Special Teams & Field Position",
            f"**{clean}** measures the point advantage created by kickers, punters, and return units. "
            "Better punting pins the opponent deep while reliable kickers turn stalled drives into 3 points—quietly swinging close NFL games.",
        )
    if "pace" in low or "tempo" in low:
        return (
            clean,
            ":material/speed:",
            "Game Pace & Total Plays",
            f"**{clean}** shows how fast {away} and {home} snap the ball when the score is close. "
            "Positive (+) means faster offenses running more plays and pushing the projected total higher; negative (-) means slower, clock-chewing drives.",
        )
    if any(k in low for k in ("trench", "ol", "dl", "press", "sack")):
        return (
            clean,
            ":material/shield:",
            "Trenches (Pass Blocking vs. Pass Rush)",
            f"**{clean}** compares each offensive line's pass protection against the opposing defensive line's pressure rate. "
            "A mismatch here disrupts timing, creates sacks, and shifts the projected point spread.",
        )
    if any(k in low for k in ("rest", "bye", "short")):
        return (
            clean,
            ":material/schedule:",
            "Rest & Recovery Edge",
            f"**{clean}** tracks the gap in days off between {away} and {home}. "
            "Teams coming off a bye week or mini-bye historically outperform opponents playing on short rest.",
        )
    if any(k in low for k in ("ref", "crew", "flag", "pen")):
        return (
            clean,
            ":material/gavel:",
            "Referee Crew Tendency",
            f"**{clean}** reflects the assigned officiating crew's penalty rate this season. "
            "Flag-heavy crews extend drives and lift scoring totals; lighter-whistle crews keep the clock moving.",
        )
    if any(k in low for k in ("to ", "to:", "turn", "luck", "reg")):
        return (
            clean,
            ":material/casino:",
            "Turnover Luck Adjustment",
            f"**{clean}** gently trims teams riding unsustainable fumble recoveries or lucky interception streaks—and gives a boost to teams due for positive bounce-back luck.",
        )
    if any(k in low for k in ("div", "rival")):
        return (
            clean,
            ":material/groups:",
            "Division Rivalry Tightener",
            f"**{clean}** accounts for the fact that division rivals face each other twice a year, know each other's playbooks, and historically play tighter games than raw stats suggest.",
        )
    if any(k in low for k in ("dome", "cold", "grass", "alt", "den", "travel", "jet")):
        return (
            clean,
            ":material/flight:",
            "Environment, Travel & Altitude",
            f"**{clean}** adjusts for real-world stadium conditions—such as an indoor dome offense playing outdoors in cold weather, cross-country body-clock travel, or Denver's thin air.",
        )
    if any(k in low for k in ("rz", "red zone", "red-zone")):
        return (
            clean,
            ":material/sports_score:",
            "Red-Zone Scoring Efficiency",
            f"**{clean}** tracks how reliably each offense punches in touchdowns (7 pts) instead of settling for field goals (3 pts) inside the 20-yard line.",
        )
    return (
        clean,
        ":material/info:",
        "Matchup Factor",
        f"**{clean}** is an active matchup adjustment baked into 4th & Edge's projected score for {away} at {home}. Open **Game Center** below for the full point-by-point breakdown.",
    )


def render_game_card_html(g: dict, team_meta: dict, whole_scores: bool = False) -> str:
    raw_away = float(g.get("proj_away", g.get("away_pts", 21.0)))
    raw_home = float(g.get("proj_home", g.get("home_pts", 21.0)))

    if whole_scores:
        disp_away = int(round(raw_away))
        disp_home = int(round(raw_home))
        disp_total = disp_away + disp_home
        score_str = f"{g['away']} {disp_away} – {g['home']} {disp_home}"
        total_str = f"{disp_total}"
        edge_pts = compute_display_spread_edge(g, float(disp_away), float(disp_home))
    else:
        disp_total = raw_away + raw_home
        score_str = f"{g['away']} {raw_away:.1f} – {g['home']} {raw_home:.1f}"
        total_str = f"{disp_total:.1f}"
        edge_pts = compute_display_spread_edge(g, raw_away, raw_home)

    edge_txt = _fmt_edge_num(edge_pts)
    if edge_pts >= 3.0:
        badge = f'<span class="edge-badge-strong">STRONG EDGE (+{edge_txt} pts)</span>'
    elif edge_pts >= 1.5:
        badge = f'<span class="edge-badge-mild">SLIGHT EDGE (+{edge_txt} pts)</span>'
    else:
        badge = '<span class="edge-badge-even">CLOSE TO VEGAS</span>'

    fav_is_home = g["model_home_win_p"] >= g["model_away_win_p"]
    fav_name = g["home"] if fav_is_home else g["away"]
    m_pct = (g["model_home_win_p"] if fav_is_home else g["model_away_win_p"]) * 100
    v_pct = (g["vegas_home_win_p"] if fav_is_home else g["vegas_away_win_p"]) * 100

    away_badge = team_logo_html(g["away"], team_meta, "team-logo-md")
    home_badge = team_logo_html(g["home"], team_meta, "team-logo-md")
    accent_c1, accent_c2 = _get_team_colors(fav_name, team_meta)
    top_border = readable_accent_color(accent_c1, accent_c2)

    wx = g["wx"]
    wx_cls = "wx-pill-alert" if wx["is_bad"] else "wx-pill"
    wx_clean = clean_brand_text(wx["label"])
    wx_svg = _weather_svg(wx_clean, bool(wx["is_bad"]))
    reason_clean = clean_brand_text(g.get("reason", ""))

    return _clean_html(
        f"""
        <div class="sb-card" style="border-top: 3px solid {html.escape(top_border)};">
            <div class="sb-matchup-row">
                <div class="sb-teams-inline">
                    {away_badge}
                    <span style="color:#64748B; font-size:0.92rem; font-weight:700;">@</span>
                    {home_badge}
                </div>
                {badge}
            </div>
            <div class="sb-score">
                Projected Score: <span class="sb-score-num">{html.escape(score_str)}</span>
                &nbsp;•&nbsp; Total: <span class="sb-score-num">{html.escape(total_str)}</span>
            </div>
            <div class="{wx_cls}">{wx_svg}<span>{html.escape(wx_clean)}</span></div>
            <div class="prob-wrap" style="margin-top:9px;">
                <div class="prob-labels"><span>4th &amp; Edge Win Chance ({html.escape(fav_name)})</span><b style="color:#00E676;">{m_pct:.0f}%</b></div>
                <div class="prob-track"><div class="prob-fill-model" style="width:{m_pct:.0f}%;"></div></div>
            </div>
            <div class="prob-wrap">
                <div class="prob-labels"><span>Vegas Implied Chance ({html.escape(fav_name)})</span><b style="color:#38BDF8;">{v_pct:.0f}%</b></div>
                <div class="prob-track"><div class="prob-fill-vegas" style="width:{v_pct:.0f}%;"></div></div>
            </div>
            <div style="font-size:0.78rem; color:#94A3B8; margin-top:7px;">
                <b style="color:#FACC15;">Matchup Note:</b> {html.escape(reason_clean)}
            </div>
        </div>
        """
    )


def render_game_factor_popovers(g: dict):
    """Renders each compact game factor (ST, Pace, Trenches, Refs, etc.) as a clickable explainer popup."""
    factors = [f for f in (g.get("factors") or []) if clean_brand_text(f)]
    if not factors:
        return
    shown = factors[:4]
    cols = st.columns(len(shown))
    for idx, (col, raw_f) in enumerate(zip(cols, shown)):
        lbl, icon_name, title, body = _explain_factor_tag(raw_f, g)
        with col:
            with st.popover(lbl, icon=icon_name, use_container_width=True):
                st.markdown(f"**{title}**")
                st.markdown(body)


def render_hidden_players_bar(hidden_players: dict, prefix: str, on_unhide, on_unhide_all):
    if not hidden_players:
        return
    with st.expander(f"Hidden Players ({len(hidden_players)}) — Excluded from Props & Parlays", icon=":material/visibility_off:", expanded=False):
        h_cols = st.columns(2)
        for idx, (pid, pname) in enumerate(list(hidden_players.items())):
            with h_cols[idx % 2]:
                st.button(
                    f"Restore {pname}",
                    icon=":material/restart_alt:",
                    key=f"{prefix}_unhide_{pid}",
                    use_container_width=True,
                    on_click=on_unhide,
                    args=(pid,),
                )
        st.button(
            "Restore All Hidden Players",
            icon=":material/restart_alt:",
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

    abadge = team_logo_html(cur_g["away"], team_meta, "team-logo-md")
    hbadge = team_logo_html(cur_g["home"], team_meta, "team-logo-md")
    wx = cur_g["wx"]
    wx_cls = "wx-pill-alert" if wx["is_bad"] else "wx-pill"
    wx_clean = clean_brand_text(wx["label"])
    wx_svg = _weather_svg(wx_clean, bool(wx["is_bad"]))
    away_pts = float(cur_g.get("proj_away", cur_g.get("away_pts", 21.0)))
    home_pts = float(cur_g.get("proj_home", cur_g.get("home_pts", 21.0)))

    st.markdown(
        _clean_html(
            f"""
            <div class="sb-card" style="padding:10px 13px; border-left:4px solid #00E676;">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                    <div class="sb-teams-inline">
                        {abadge}
                        <span style="color:#64748B; font-size:0.85rem;">@</span>
                        {hbadge}
                    </div>
                    <span style="font-size:0.78rem; color:#94A3B8;">Projected: <b style="color:#F8FAFC;">{away_pts:.1f} – {home_pts:.1f}</b></span>
                </div>
                <div class="{wx_cls}">{wx_svg}<span>{html.escape(wx_clean)}</span></div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    with st.expander("Switch Game", icon=":material/swap_horiz:", expanded=False):
        cols = st.columns(2)
        for idx, g in enumerate(games_list):
            is_sel = g["matchup"] == st.session_state[state_key]
            a_nick = (team_meta.get(g["away"], {}) or {}).get("nick", g["away"])
            h_nick = (team_meta.get(g["home"], {}) or {}).get("nick", g["home"])
            label = f"{g['away']} @ {g['home']}  •  {a_nick} at {h_nick}"
            with cols[idx % 2]:
                st.button(
                    label,
                    icon=":material/check:" if is_sel else ":material/sports_football:",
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
        opp_txt = f"vs {opp} • {clean_brand_text(cur_game['wx']['label'])}"

    tbadge = team_logo_html(cur_t, team_meta, "team-logo-md")
    nick = team_meta.get(cur_t, {}).get("nick", cur_t)
    st.markdown(
        _clean_html(
            f"""
            <div class="sb-card" style="padding:10px 13px; border-left:4px solid #38BDF8;">
                <div class="sb-teams-inline">{tbadge} <span>{html.escape(nick)} — Team Players Only</span></div>
                <div style="font-size:0.76rem; color:#94A3B8; margin-top:4px;">{html.escape(opp_txt)}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    with st.expander("Pick a Team", icon=":material/shield:", expanded=False):
        cols = st.columns(3)
        for idx, tm in enumerate(teams_in_week):
            is_sel = tm == cur_t
            with cols[idx % 3]:
                st.button(
                    tm,
                    icon=":material/check:" if is_sel else None,
                    key=f"{prefix}_tm_{tm}",
                    type="primary" if is_sel else "secondary",
                    use_container_width=True,
                    on_click=on_select,
                    args=(state_key, tm),
                )
    return cur_t


def render_parlay_card(title: str, subtitle: str, accent: str, legs: list[dict], team_meta: dict, btn_key: str, on_load):
    if not legs:
        st.warning(f"Not enough active picks available to build {clean_brand_text(title)}.")
        return
    comb_prob = float(np.prod([float(l.get("model_prob", 0.5)) for l in legs]))
    comb_dec = float(np.prod([american_to_decimal(int(l.get("book_odds", l.get("odds", -110)))) for l in legs]))
    est_book_odds = decimal_to_american(comb_dec)
    model_fair_odds = prob_to_american(comb_prob)
    book_imp_prob = (1.0 / comb_dec) * 100
    payout_10 = 10.0 * comb_dec

    leg_html = ""
    for l in legs:
        tbadge = team_logo_html(l.get("team", ""), team_meta, "team-logo-sm")
        l_odds = int(l.get("book_odds", l.get("odds", -110)))
        l_detail = clean_brand_text(str(l.get("detail") or ""))
        l_meta = f"{l.get('game', '')} • {clean_brand_text(str(l.get('market', '')))}" + (f" • {l_detail}" if l_detail else "")
        leg_html += (
            f"<div style='padding:6px 0; border-bottom:1px solid #1E293B; display:flex; justify-content:space-between; align-items:center; gap:8px;'>"
            f"<div style='display:flex; align-items:center; gap:8px;'>{tbadge}"
            f"<div><b style='color:#F8FAFC; font-size:0.87rem;'>{html.escape(clean_brand_text(str(l.get('label', ''))))}</b><br/>"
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
                        <div style="font-size:1.03rem; font-weight:800; color:#FFFFFF;">{html.escape(clean_brand_text(title))}</div>
                        <div style="font-size:0.76rem; color:#94A3B8;">{html.escape(clean_brand_text(subtitle))} • {len(legs)} Legs</div>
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
        "Load into Bet Slip & Compare Odds",
        icon=":material/confirmation_number:",
        key=btn_key,
        type="primary",
        use_container_width=True,
        on_click=on_load,
        args=(legs,),
    )


# =========================================================
# 5. GAME CENTER DEEP-DIVE POPUP (st.dialog — NO EMOJIS / NO LOGOS)
# =========================================================
@st.dialog("4th & Edge Game Center", width="large")
def open_game_center_dialog(
    g: dict,
    team_meta: dict,
    game_legs: list[dict],
    hidden_ids: set[str],
    on_toggle_leg,
    whole_scores: bool = False,
):
    dd = g["deep_dive"]
    bd = dd["breakdown"]
    wx = g["wx"]
    wx_clean = clean_brand_text(wx["label"])
    wx_svg = _weather_svg(wx_clean, bool(wx["is_bad"]))
    abadge = team_logo_html(g["away"], team_meta, "team-logo-md")
    hbadge = team_logo_html(g["home"], team_meta, "team-logo-md")

    raw_away = float(g.get("proj_away", g.get("away_pts", 21.0)))
    raw_home = float(g.get("proj_home", g.get("home_pts", 21.0)))
    a_disp = f"{int(round(raw_away))}" if whole_scores else f"{raw_away:.1f}"
    h_disp = f"{int(round(raw_home))}" if whole_scores else f"{raw_home:.1f}"

    st.markdown(
        _clean_html(
            f"""
            <div class="sb-card" style="padding:11px 13px; border-top:3px solid #00E676;">
                <div class="sb-teams-inline" style="justify-content:center;">
                    {abadge} <span>{a_disp}</span>
                    <span style="color:#64748B;">@</span>
                    {hbadge} <span>{h_disp}</span>
                </div>
                <div style="text-align:center; font-size:0.78rem; color:#94A3B8; margin-top:5px;">
                    {wx_svg}{html.escape(wx_clean)} &nbsp;•&nbsp; Referee: <b style="color:#E2E8F0;">{html.escape(str(dd['ref_name']))}</b>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    st.markdown("#### Team-vs-Team Tale of the Tape")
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

    st.markdown("#### Point Adjustments")
    a1, a2, a3, a4 = st.columns(4)
    a1.metric("Home / Alt", f"{bd['hfa']:+.1f}")
    a2.metric("Rest Edge", f"{bd['rest_diff']:+.1f}")
    a3.metric("Trenches", f"{bd['trench_diff']:+.1f}")
    a4.metric("Weather Tot", f"{wx['total_adj']:+.1f}")

    b1, b2, b3, b4 = st.columns(4)
    b1.metric("TO Luck", f"{bd['to_diff']:+.1f}")
    b2.metric("Spec Teams", f"{bd['st_diff']:+.1f}")
    b3.metric("Pace Tot", f"{bd['pace_pts']:+.1f}")
    b4.metric("Ref Crew", f"{bd['ref_tot_adj']:+.1f}")
    st.caption(f"Positive spread adjustments favor **{g['home']}**; negative values favor **{g['away']}**.")

    st.markdown("#### Top 3 Value Picks in This Game")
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
                    f"**{clean_brand_text(leg['label'])}** ({format_odds(l_odds)})  \n"
                    f"<span style='font-size:0.78rem; color:#94A3B8;'>{html.escape(clean_brand_text(str(leg.get('detail', ''))))} • Edge: <b style='color:#00E676;'>{ev_pct:+.1f}%</b></span>",
                    unsafe_allow_html=True,
                )
            with c2:
                st.button(
                    "In Slip" if sel else "Add",
                    icon=":material/check:" if sel else ":material/add:",
                    key=f"dlg_add_{leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                    on_click=on_toggle_leg,
                    args=(leg,),
                )