import math
import streamlit as st
import nflreadpy as nfl
import pandas as pd
import numpy as np

# ---------------------------------------------------------
# 1. PAGE CONFIG & FULL-BLEED SPORTSBOOK STYLING
# ---------------------------------------------------------
st.set_page_config(
    page_title="Gridiron Edge • NFL Model",
    page_icon="🏈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

SEASON = 2026
SPREAD_SD = 13.45  # Standard NFL margin-of-victory deviation
TOTAL_SD = 13.50

st.markdown(
    """
<style>
/* Kill stray right bar, horizontal overflow & Streamlit chrome on iPhone Duo */
html, body, [data-testid="stAppViewContainer"], .main {
    overflow-x: hidden !important;
    background-color: #0B1117 !important;
}
header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {
    display: none !important;
    visibility: hidden !important;
}
.block-container {
    padding-top: 0.75rem !important;
    padding-bottom: 3.5rem !important;
    padding-left: 0.85rem !important;
    padding-right: 0.85rem !important;
    max-width: 900px !important;
    margin: 0 auto !important;
}

/* Stadium Turf Hero Banner */
.hero-banner {
    background: linear-gradient(135deg, #0D2818 0%, #10253A 55%, #0F172A 100%);
    border: 1px solid #1E3A2F;
    border-top: 3px solid #00E676;
    border-radius: 16px;
    padding: 14px 16px;
    margin-bottom: 12px;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.45);
}
.hero-title {
    font-size: 1.35rem;
    font-weight: 800;
    letter-spacing: 0.4px;
    color: #FFFFFF;
    margin: 0;
}
.hero-sub {
    font-size: 0.82rem;
    color: #94A3B8;
    margin: 3px 0 0 0;
}

/* Sportsbook Game / Parlay Cards */
.sb-card {
    background: #141D26;
    border: 1px solid #243242;
    border-radius: 14px;
    padding: 12px 14px;
    margin-bottom: 8px;
}
.sb-matchup {
    font-size: 1.05rem;
    font-weight: 800;
    color: #F8FAFC;
}
.sb-score {
    font-size: 0.85rem;
    color: #94A3B8;
    margin-top: 2px;
}
.edge-badge-strong {
    display: inline-block;
    background: rgba(0, 230, 118, 0.16);
    color: #00E676;
    border: 1px solid #00E676;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.4px;
}
.edge-badge-mild {
    display: inline-block;
    background: rgba(56, 189, 248, 0.15);
    color: #38BDF8;
    border: 1px solid #38BDF8;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.72rem;
    font-weight: 800;
}
.edge-badge-even {
    display: inline-block;
    background: rgba(148, 163, 184, 0.14);
    color: #CBD5E1;
    border: 1px solid #475569;
    border-radius: 999px;
    padding: 2px 10px;
    font-size: 0.72rem;
    font-weight: 700;
}

/* Model vs Vegas Visual Bar */
.prob-wrap {
    margin: 8px 0 6px 0;
}
.prob-labels {
    display: flex;
    justify-content: space-between;
    font-size: 0.78rem;
    color: #CBD5E1;
    margin-bottom: 4px;
}
.prob-track {
    width: 100%;
    height: 8px;
    background: #1E293B;
    border-radius: 999px;
    overflow: hidden;
    position: relative;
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

/* Interactive Light-Up Sportsbook Buttons (DraftKings / FanDuel feel) */
div.stButton > button {
    border-radius: 11px !important;
    font-weight: 700 !important;
    font-size: 0.86rem !important;
    padding: 0.55rem 0.65rem !important;
    transition: transform 0.08s ease, box-shadow 0.15s ease, border-color 0.15s ease !important;
    line-height: 1.25 !important;
}
div.stButton > button:active {
    transform: scale(0.96) !important;
}
div.stButton > button[kind="secondary"] {
    background: #182330 !important;
    border: 1px solid #2C3E50 !important;
    color: #F1F5F9 !important;
}
div.stButton > button[kind="secondary"]:hover {
    border-color: #00E676 !important;
    box-shadow: 0 0 10px rgba(0, 230, 118, 0.22) !important;
}
/* Selected / Lit-Up Bet Slip Pick */
div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #00E676 0%, #00C853 100%) !important;
    color: #04150A !important;
    border: 1px solid #80F9B6 !important;
    box-shadow: 0 0 16px rgba(0, 230, 118, 0.55) !important;
}

/* Floating Active Slip Strip */
.slip-strip {
    background: linear-gradient(90deg, #0E2F1E 0%, #12263A 100%);
    border: 1px solid #00E676;
    border-radius: 12px;
    padding: 10px 14px;
    margin-bottom: 10px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    box-shadow: 0 0 14px rgba(0, 230, 118, 0.2);
}

/* Verdict Boxes */
.verdict-good {
    background: rgba(0, 230, 118, 0.12);
    border: 1px solid #00E676;
    border-left: 5px solid #00E676;
    border-radius: 12px;
    padding: 12px 14px;
    margin-top: 8px;
}
.verdict-mid {
    background: rgba(250, 204, 21, 0.10);
    border: 1px solid #FACC15;
    border-left: 5px solid #FACC15;
    border-radius: 12px;
    padding: 12px 14px;
    margin-top: 8px;
}
.verdict-bad {
    background: rgba(248, 113, 113, 0.12);
    border: 1px solid #F87171;
    border-left: 5px solid #F87171;
    border-radius: 12px;
    padding: 12px 14px;
    margin-top: 8px;
}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# 2. MATH & ODDS HELPERS (ZERO EXTRA DEPENDENCIES)
# ---------------------------------------------------------
def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def prob_to_american(p: float) -> int:
    p = min(max(p, 0.001), 0.995)
    if p >= 0.5:
        return -int(round((p / (1.0 - p)) * 100))
    return int(round(((1.0 - p) / p) * 100))

def format_odds(odds: int) -> str:
    return f"+{odds}" if odds > 0 else f"{odds}"

def american_to_decimal(odds: int) -> float:
    if odds >= 0:
        return 1.0 + (odds / 100.0)
    return 1.0 + (100.0 / abs(odds))

def decimal_to_american(dec: float) -> int:
    if dec <= 1.005:
        return -10000
    if dec >= 2.0:
        return int(round((dec - 1.0) * 100))
    return -int(round(100.0 / (dec - 1.0)))

def american_to_implied_prob(odds: int) -> float:
    if odds >= 0:
        return 100.0 / (odds + 100.0)
    return abs(odds) / (abs(odds) + 100.0)

def format_spread(home_margin: float, home: str, away: str) -> str:
    if abs(home_margin) < 0.05:
        return "PK"
    return f"{home} -{home_margin:.1f}" if home_margin > 0 else f"{away} -{abs(home_margin):.1f}"

def vigged_ml_from_prob(p: float, vig: float = 0.045) -> int:
    """Convert fair win probability into realistic sportsbook moneyline odds."""
    adj_p = min(max(p + (vig / 2.0), 0.03), 0.96)
    return prob_to_american(adj_p)

# ---------------------------------------------------------
# 3. LOAD & PROCESS NFLVERSE / NFLFASTR DATA
# ---------------------------------------------------------
@st.cache_data(ttl=3600)
def load_nfl_data(season: int):
    pbp = nfl.load_pbp(season).to_pandas()
    sched = nfl.load_schedules(season).to_pandas()
    players = nfl.load_player_stats(season).to_pandas()
    return pbp, sched, players

def build_team_epa(pbp: pd.DataFrame):
    df = pbp[
        (pbp["season_type"] == "REG")
        & (pbp["play_type"].isin(["pass", "run"]))
        & (pbp["posteam"].notna())
        & (pbp["defteam"].notna())
        & (pbp["posteam"] != "")
        & (pbp["defteam"] != "")
    ].dropna(subset=["epa"])

    max_wk = int(df["week"].max())
    recent = df[df["week"] >= max(1, max_wk - 3)]

    def agg(data: pd.DataFrame, col: str, prefix: str) -> pd.DataFrame:
        all_p = data.groupby(col)["epa"].mean().rename(f"{prefix}_epa")
        pas = data[data["play_type"] == "pass"].groupby(col)["epa"].mean().rename(f"{prefix}_pass")
        rus = data[data["play_type"] == "run"].groupby(col)["epa"].mean().rename(f"{prefix}_rush")
        return pd.concat([all_p, pas, rus], axis=1)

    off_all = agg(df, "posteam", "off")
    off_rec = agg(recent, "posteam", "off_rec")
    def_all = agg(df, "defteam", "def")
    def_rec = agg(recent, "defteam", "def_rec")
    plays_pg = df.groupby(["posteam", "game_id"]).size().groupby("posteam").mean().rename("plays_pg")

    stats = pd.concat([off_all, off_rec, def_all, def_rec, plays_pg], axis=1)
    stats["plays_pg"] = stats["plays_pg"].fillna(62.0)

    for side in ["off", "def"]:
        for m in ["epa", "pass", "rush"]:
            base_col = stats[f"{side}_{m}"].fillna(0.0)
            rec_col = stats[f"{side}_rec_{m}"].fillna(base_col)
            stats[f"{side}_{m}_blend"] = 0.60 * base_col + 0.40 * rec_col

    # Rankings (1 = best offense / best defense)
    stats["off_rank"] = stats["off_epa_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_rank"] = stats["def_epa_blend"].rank(ascending=True).fillna(16).astype(int)
    stats["off_pass_rank"] = stats["off_pass_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_pass_rank"] = stats["def_pass_blend"].rank(ascending=True).fillna(16).astype(int)
    stats["off_rush_rank"] = stats["off_rush_blend"].rank(ascending=False).fillna(16).astype(int)
    stats["def_rush_rank"] = stats["def_rush_blend"].rank(ascending=True).fillna(16).astype(int)

    lg_epa = float(df["epa"].mean())
    lg_pass = float(df[df["play_type"] == "pass"]["epa"].mean())
    lg_rush = float(df[df["play_type"] == "run"]["epa"].mean())
    return stats, lg_epa, lg_pass, lg_rush

# ---------------------------------------------------------
# 4. SESSION STATE SETUP (BET SLIP + SAFE NAVIGATION)
# ---------------------------------------------------------
if "slip" not in st.session_state:
    st.session_state.slip = {}  # leg_id -> dict
if "active_nav" not in st.session_state:
    st.session_state.active_nav = "🏈 Games"

def toggle_leg(leg: dict):
    lid = leg["id"]
    if lid in st.session_state.slip:
        del st.session_state.slip[lid]
    else:
        st.session_state.slip[lid] = leg

def load_parlay_to_slip(legs: list[dict]):
    st.session_state.slip = {leg["id"]: leg for leg in legs}
    st.session_state.active_nav = "🎫 Bet Slip"

# ---------------------------------------------------------
# 5. LOAD DATA & BUILD WEEK PROJECTIONS
# ---------------------------------------------------------
with st.spinner("Loading 2026 nflverse EPA data..."):
    pbp, sched, players = load_nfl_data(SEASON)

if "season" in sched.columns:
    sched = sched[sched["season"] == SEASON]
reg_sched = sched[sched["game_type"] == "REG"].copy()
completed = reg_sched.dropna(subset=["home_score", "away_score"])
upcoming = reg_sched[reg_sched["home_score"].isna()]

all_weeks = sorted(reg_sched["week"].dropna().astype(int).unique().tolist())
default_week = int(upcoming["week"].min()) if not upcoming.empty else int(reg_sched["week"].max())

if "selected_week" not in st.session_state or st.session_state.selected_week not in all_weeks:
    st.session_state.selected_week = default_week

team_epa, lg_epa, lg_pass, lg_rush = build_team_epa(pbp)
lg_ppg = float((completed["home_score"].mean() + completed["away_score"].mean()) / 2) if not completed.empty else 22.5

# Hero Header
st.markdown(
    f"""
<div class="hero-banner">
    <div class="hero-title">🏈 GRIDIRON EDGE <span style="color:#00E676; font-size:0.85rem;">• WEEK {st.session_state.selected_week}</span></div>
    <div class="hero-sub">Open-source nflfastR EPA Model vs. Vegas • Zero APIs • Built for FanDuel &amp; DraftKings</div>
</div>
""",
    unsafe_allow_html=True,
)

# Mobile-friendly Week Selector (NO dropdown / NO keyboard popup!)
wk_idx = all_weeks.index(st.session_state.selected_week)
wc1, wc2, wc3 = st.columns([1, 2, 1])
with wc1:
    if st.button("◀ Prev", use_container_width=True, disabled=(wk_idx == 0)):
        st.session_state.selected_week = all_weeks[wk_idx - 1]
        st.rerun()
with wc2:
    st.markdown(
        f"<div style='text-align:center; padding-top:8px; font-weight:800; color:#E2E8F0;'>2026 Week {st.session_state.selected_week}</div>",
        unsafe_allow_html=True,
    )
with wc3:
    if st.button("Next ▶", use_container_width=True, disabled=(wk_idx == len(all_weeks) - 1)):
        st.session_state.selected_week = all_weeks[wk_idx + 1]
        st.rerun()

# Main Sportsbook Navigation Bar (Fixed options so state never glitches)
nav_options = ["🏈 Games", "🎯 Props", "⚡ Parlays", "🎫 Bet Slip"]
chosen_nav = st.segmented_control(
    "Navigate",
    options=nav_options,
    default=st.session_state.active_nav,
    selection_mode="single",
    label_visibility="collapsed",
)
if chosen_nav is not None and chosen_nav != st.session_state.active_nav:
    st.session_state.active_nav = chosen_nav
    st.rerun()

# Live Bet Slip Banner (visible whenever you have picks selected)
slip_count = len(st.session_state.slip)
if slip_count > 0 and st.session_state.active_nav != "🎫 Bet Slip":
    slip_prob = float(np.prod([l["model_prob"] for l in st.session_state.slip.values()]))
    slip_fair = prob_to_american(slip_prob)
    sc1, sc2 = st.columns([3, 1.3])
    with sc1:
        st.markdown(
            f"""
            <div class="slip-strip">
                <div>
                    <span style="color:#00E676; font-weight:800;">🎫 {slip_count}-Leg Parlay Active</span><br/>
                    <span style="color:#CBD5E1; font-size:0.80rem;">Model Hit Chance: <b>{slip_prob*100:.1f}%</b> • Fair Odds: <b>{format_odds(slip_fair)}</b></span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with sc2:
        if st.button("Open Slip →", type="primary", use_container_width=True):
            st.session_state.active_nav = "🎫 Bet Slip"
            st.rerun()

# ---------------------------------------------------------
# 6. COMPUTE GAMES, PROPS & CANDIDATE PARLAY LEGS FOR WEEK
# ---------------------------------------------------------
week_games = reg_sched[reg_sched["week"] == st.session_state.selected_week].copy()

games_list = []
candidate_legs = []

for _, g in week_games.iterrows():
    home, away = g["home_team"], g["away_team"]
    if home not in team_epa.index or away not in team_epa.index:
        continue

    h = team_epa.loc[home]
    a = team_epa.loc[away]
    hfa = 0.0 if g.get("location") == "Neutral" else 1.5
    avg_plays = float((h["plays_pg"] + a["plays_pg"]) / 2)

    h_match_epa = 0.5 * (h["off_epa_blend"] + a["def_epa_blend"])
    a_match_epa = 0.5 * (a["off_epa_blend"] + h["def_epa_blend"])

    home_pts = lg_ppg + (h_match_epa - lg_epa) * avg_plays + (hfa / 2)
    away_pts = lg_ppg + (a_match_epa - lg_epa) * avg_plays - (hfa / 2)

    proj_margin = home_pts - away_pts  # positive = home wins
    proj_total = home_pts + away_pts

    vegas_spread = g.get("spread_line", np.nan)
    vegas_total = g.get("total_line", np.nan)
    home_ml_raw = g.get("home_moneyline", np.nan)
    away_ml_raw = g.get("away_moneyline", np.nan)

    # Win probabilities (Model vs Vegas)
    model_home_win_p = norm_cdf(proj_margin / SPREAD_SD)
    model_away_win_p = 1.0 - model_home_win_p

    if pd.notna(home_ml_raw) and pd.notna(away_ml_raw):
        h_imp = american_to_implied_prob(int(home_ml_raw))
        a_imp = american_to_implied_prob(int(away_ml_raw))
        vegas_home_win_p = h_imp / (h_imp + a_imp)
        home_ml = int(home_ml_raw)
        away_ml = int(away_ml_raw)
    elif pd.notna(vegas_spread):
        vegas_home_win_p = norm_cdf(float(vegas_spread) / SPREAD_SD)
        home_ml = vigged_ml_from_prob(vegas_home_win_p)
        away_ml = vigged_ml_from_prob(1.0 - vegas_home_win_p)
    else:
        vegas_home_win_p = model_home_win_p
        home_ml = vigged_ml_from_prob(model_home_win_p)
        away_ml = vigged_ml_from_prob(model_away_win_p)

    vegas_away_win_p = 1.0 - vegas_home_win_p

    # Spread pick & cover probability
    if pd.notna(vegas_spread):
        v_sp = float(vegas_spread)
        spread_edge = proj_margin - v_sp
        home_cover_p = norm_cdf(spread_edge / SPREAD_SD)
        away_cover_p = 1.0 - home_cover_p
        home_sp_label = f"{home} {-v_sp:+.1f}"
        away_sp_label = f"{away} {v_sp:+.1f}"
    else:
        v_sp = proj_margin
        spread_edge = 0.0
        home_cover_p = 0.50
        away_cover_p = 0.50
        home_sp_label = f"{home} {-proj_margin:+.1f}"
        away_sp_label = f"{away} {proj_margin:+.1f}"

    # Total pick & cover probability
    if pd.notna(vegas_total):
        v_tot = float(vegas_total)
        total_edge = proj_total - v_tot
        over_p = norm_cdf(total_edge / TOTAL_SD)
        under_p = 1.0 - over_p
    else:
        v_tot = round(proj_total * 2) / 2
        total_edge = 0.0
        over_p = 0.50
        under_p = 0.50

    # Plain-English reason summary
    fav_team = home if proj_margin >= 0 else away
    fav_row = h if proj_margin >= 0 else a
    dog_team = away if proj_margin >= 0 else home
    dog_row = a if proj_margin >= 0 else h

    if fav_row["off_pass_rank"] <= 10 and dog_row["def_pass_rank"] >= 20:
        reason = f"{fav_team}'s #{fav_row['off_pass_rank']} passing attack has a major mismatch against {dog_team}'s #{dog_row['def_pass_rank']} pass defense."
    elif fav_row["off_rush_rank"] <= 10 and dog_row["def_rush_rank"] >= 20:
        reason = f"{fav_team}'s #{fav_row['off_rush_rank']} run game should control the clock against {dog_team}'s #{dog_row['def_rush_rank']} run defense."
    elif fav_row["def_rank"] <= 10 and dog_row["off_rank"] >= 20:
        reason = f"{fav_team}'s #{fav_row['def_rank']} defense holds a clear advantage over {dog_team}'s #{dog_row['off_rank']} offense."
    else:
        reason = f"{fav_team} (#{fav_row['off_rank']} Off / #{fav_row['def_rank']} Def) edges out {dog_team} (#{dog_row['off_rank']} Off / #{dog_row['def_rank']} Def) in recent EPA efficiency."

    matchup_key = f"{away} @ {home}"

    game_obj = {
        "matchup": matchup_key,
        "away": away,
        "home": home,
        "away_pts": away_pts,
        "home_pts": home_pts,
        "proj_margin": proj_margin,
        "proj_total": proj_total,
        "vegas_spread": v_sp,
        "has_vegas_spread": pd.notna(vegas_spread),
        "vegas_total": v_tot,
        "has_vegas_total": pd.notna(vegas_total),
        "model_home_win_p": model_home_win_p,
        "model_away_win_p": model_away_win_p,
        "vegas_home_win_p": vegas_home_win_p,
        "vegas_away_win_p": vegas_away_win_p,
        "home_ml": home_ml,
        "away_ml": away_ml,
        "home_sp_label": home_sp_label,
        "away_sp_label": away_sp_label,
        "home_cover_p": home_cover_p,
        "away_cover_p": away_cover_p,
        "spread_edge": spread_edge,
        "abs_spread_edge": abs(spread_edge),
        "over_p": over_p,
        "under_p": under_p,
        "total_edge": total_edge,
        "reason": reason,
    }
    games_list.append(game_obj)

    # Register best candidate legs for auto-parlays
    # 1) Best ML side
    if model_home_win_p >= model_away_win_p:
        ml_leg = {
            "id": f"ml_{home}_{away}",
            "game": matchup_key,
            "type_group": "game",
            "market": "Moneyline",
            "label": f"{home} ML",
            "model_prob": model_home_win_p,
            "book_odds": home_ml,
            "detail": f"Model {model_home_win_p*100:.0f}% vs Vegas {vegas_home_win_p*100:.0f}%",
        }
    else:
        ml_leg = {
            "id": f"ml_{away}_{home}",
            "game": matchup_key,
            "type_group": "game",
            "market": "Moneyline",
            "label": f"{away} ML",
            "model_prob": model_away_win_p,
            "book_odds": away_ml,
            "detail": f"Model {model_away_win_p*100:.0f}% vs Vegas {vegas_away_win_p*100:.0f}%",
        }
    ml_leg["ev"] = ml_leg["model_prob"] * american_to_decimal(ml_leg["book_odds"]) - 1.0
    candidate_legs.append(ml_leg)

    # 2) Best Spread side
    if home_cover_p >= away_cover_p:
        sp_leg = {
            "id": f"sp_{home}_{away}",
            "game": matchup_key,
            "type_group": "game",
            "market": "Spread",
            "label": home_sp_label,
            "model_prob": home_cover_p,
            "book_odds": -110,
            "detail": f"Model covers {home_cover_p*100:.0f}% ({spread_edge:+.1f} pt edge)",
        }
    else:
        sp_leg = {
            "id": f"sp_{away}_{home}",
            "game": matchup_key,
            "type_group": "game",
            "market": "Spread",
            "label": away_sp_label,
            "model_prob": away_cover_p,
            "book_odds": -110,
            "detail": f"Model covers {away_cover_p*100:.0f}% ({abs(spread_edge):+.1f} pt edge)",
        }
    sp_leg["ev"] = sp_leg["model_prob"] * american_to_decimal(sp_leg["book_odds"]) - 1.0
    candidate_legs.append(sp_leg)

    # 3) Best Total side
    if over_p >= under_p:
        tot_leg = {
            "id": f"tot_over_{away}_{home}",
            "game": matchup_key,
            "type_group": "game",
            "market": "Total",
            "label": f"{away}/{home} Over {v_tot:.1f}",
            "model_prob": over_p,
            "book_odds": -110,
            "detail": f"Model projects {proj_total:.1f} pts ({over_p*100:.0f}% Over)",
        }
    else:
        tot_leg = {
            "id": f"tot_under_{away}_{home}",
            "game": matchup_key,
            "type_group": "game",
            "market": "Total",
            "label": f"{away}/{home} Under {v_tot:.1f}",
            "model_prob": under_p,
            "book_odds": -110,
            "detail": f"Model projects {proj_total:.1f} pts ({under_p*100:.0f}% Under)",
        }
    tot_leg["ev"] = tot_leg["model_prob"] * american_to_decimal(tot_leg["book_odds"]) - 1.0
    candidate_legs.append(tot_leg)

games_list.sort(key=lambda x: x["abs_spread_edge"], reverse=True)

# Pre-build top Player Prop projections for this week's games
team_col = "team" if "team" in players.columns else "recent_team"
name_col = "player_display_name" if "player_display_name" in players.columns else "player_name"

PROP_SPECS = {
    "Pass Yds": ("QB", "passing_yards", "pass", 120.0),
    "Pass TDs": ("QB", "passing_tds", "pass", 0.8),
    "Rush Yds": ("RB", "rushing_yards", "rush", 32.0),
    "Rec Yds": ("WR/TE", "receiving_yards", "pass", 30.0),
    "Receptions": ("WR/TE", "receptions", "pass", 2.5),
}

def get_opp_mult(off_team: str, opp_team: str, play_kind: str) -> float:
    if opp_team not in team_epa.index:
        return 1.0
    if play_kind == "pass":
        diff = team_epa.loc[opp_team, "def_pass_blend"] - lg_pass
    else:
        diff = team_epa.loc[opp_team, "def_rush_blend"] - lg_rush
    return float(np.clip(1.0 + diff * 0.75, 0.85, 1.15))

def get_game_props(away: str, home: str, prop_label: str) -> list[dict]:
    pos_group, stat_col, kind, min_avg = PROP_SPECS[prop_label]
    if stat_col not in players.columns:
        return []
    sub = players[(players["season_type"] == "REG") & (players[team_col].isin([away, home]))].copy()
    if pos_group == "WR/TE":
        sub = sub[sub["position"].isin(["WR", "TE", "RB"])]
    else:
        sub = sub[sub["position"] == pos_group]

    results = []
    for (pid, pname, pteam, ppos), grp in sub.groupby(["player_id", name_col, team_col, "position"]):
        grp = grp.sort_values("week")
        vals = grp[stat_col].fillna(0).astype(float)
        if len(vals) < 3 or vals.mean() < min_avg:
            continue
        season_avg = float(vals.mean())
        last4_avg = float(vals.tail(4).mean())
        std_val = max(float(vals.std(ddof=0)), season_avg * 0.22, 0.75)

        opp = away if pteam == home else home
        mult = get_opp_mult(pteam, opp, kind)
        proj = (0.60 * season_avg + 0.40 * last4_avg) * mult

        # Estimated typical sportsbook line = season average rounded to .5
        est_line = math.floor(season_avg) + 0.5
        z = (proj - est_line) / std_val
        p_over = float(np.clip(norm_cdf(z), 0.15, 0.85))
        p_under = 1.0 - p_over
        hist_over_pct = float((vals > est_line).mean())

        results.append({
            "player_id": pid,
            "player": pname,
            "team": pteam,
            "opp": opp,
            "pos": ppos,
            "prop_label": prop_label,
            "proj": proj,
            "est_line": est_line,
            "season_avg": season_avg,
            "last4_avg": last4_avg,
            "std": std_val,
            "mult_pct": (mult - 1.0) * 100.0,
            "p_over": p_over,
            "p_under": p_under,
            "hist_over_pct": hist_over_pct,
            "history": vals.tolist(),
        })
    results.sort(key=lambda x: x["proj"], reverse=True)
    return results

# Add top high-confidence player props to candidate pool for Auto-Parlays
for g in games_list:
    for plabel in ["Pass Yds", "Rush Yds", "Rec Yds"]:
        for pr in get_game_props(g["away"], g["home"], plabel)[:2]:
            side = "Over" if pr["p_over"] >= pr["p_under"] else "Under"
            prob = pr["p_over"] if side == "Over" else pr["p_under"]
            if prob >= 0.54:
                leg = {
                    "id": f"prop_{pr['player_id']}_{plabel}_{side}",
                    "game": g["matchup"],
                    "type_group": "prop",
                    "market": plabel,
                    "label": f"{pr['player']} {side} {pr['est_line']} {plabel}",
                    "model_prob": prob,
                    "book_odds": -115,
                    "detail": f"Model projects {pr['proj']:.1f} vs est. {pr['est_line']} ({prob*100:.0f}%)",
                }
                leg["ev"] = leg["model_prob"] * american_to_decimal(leg["book_odds"]) - 1.0
                candidate_legs.append(leg)

# ---------------------------------------------------------
# 7. AUTO-PARLAY ENGINE (3 EXACT ODDS TIERS)
# ---------------------------------------------------------
def build_parlay(legs_pool: list[dict], min_dec: float, max_dec: float, mode: str, target_legs: int = 8) -> list[dict]:
    selected = []
    used_games = set()
    used_slots = set()  # (game, type_group) for Juiced mode
    cur_dec = 1.0

    if mode == "conservative":
        # Safest high-probability picks with good value (+100 to +300 => dec 2.0 to 4.0)
        ranked = sorted(
            [l for l in legs_pool if l["model_prob"] >= 0.55 and l["book_odds"] <= 140],
            key=lambda x: (x["model_prob"] * 0.7 + max(x["ev"], -0.05) * 0.3),
            reverse=True,
        )
        for leg in ranked:
            if leg["game"] in used_games:
                continue
            nxt = cur_dec * american_to_decimal(leg["book_odds"])
            if nxt <= max_dec:
                selected.append(leg)
                used_games.add(leg["game"])
                cur_dec = nxt
            if cur_dec >= min_dec:
                break
        # If still slightly under +100, add the safest remaining leg that fits
        if cur_dec < min_dec:
            for leg in sorted(legs_pool, key=lambda x: x["model_prob"], reverse=True):
                if leg["game"] in used_games:
                    continue
                nxt = cur_dec * american_to_decimal(leg["book_odds"])
                if min_dec <= nxt <= max_dec:
                    selected.append(leg)
                    used_games.add(leg["game"])
                    cur_dec = nxt
                    break
        return selected

    if mode == "balanced":
        # Best EV picks targeting +301 to +1,000 => dec 4.01 to 11.0
        ranked = sorted(
            [l for l in legs_pool if l["model_prob"] >= 0.51 and -240 <= l["book_odds"] <= 170],
            key=lambda x: x["ev"],
            reverse=True,
        )
        for leg in ranked:
            if leg["game"] in used_games:
                continue
            nxt = cur_dec * american_to_decimal(leg["book_odds"])
            if nxt <= max_dec:
                selected.append(leg)
                used_games.add(leg["game"])
                cur_dec = nxt
            if cur_dec >= min_dec:
                break
        return selected

    # Juiced mode: +1,000+ (dec > 11.0), scaling up to target_legs / Max Slate
    ranked = sorted(
        [l for l in legs_pool if l["model_prob"] >= 0.45 and l["book_odds"] >= -180],
        key=lambda x: (x["ev"], x["model_prob"]),
        reverse=True,
    )
    for leg in ranked:
        slot = (leg["game"], leg["type_group"])
        if slot in used_slots:
            continue
        selected.append(leg)
        used_slots.add(slot)
        cur_dec *= american_to_decimal(leg["book_odds"])
        if len(selected) >= target_legs and cur_dec >= min_dec:
            break
    return selected

# =========================================================
# VIEW 1: GAMES (SPREADS, TOTALS, MONEYLINES)
# =========================================================
if st.session_state.active_nav == "🏈 Games":
    with st.expander("ℹ️ How to Read This (Plain English)", expanded=False):
        st.markdown(
            """
            - **Green Bar (Model %):** How often our `nflfastR` EPA model expects the favorite to win.
            - **Blue Bar (Vegas %):** What the sportsbooks think will happen based on their current line.
            - **Big Gap = Value:** When the Green Bar is noticeably higher than the Blue Bar, Vegas may be undervaluing that team.
            - **Tap Any Button:** Tapping a Spread, Total, or Moneyline **lights it up green** and adds it directly to your **Bet Slip**.
            """
        )

    if not games_list:
        st.info("No games found for this week.")
    else:
        for g in games_list:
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

            st.markdown(
                f"""
                <div class="sb-card">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                        <div class="sb-matchup">{g['away']} @ {g['home']}</div>
                        {badge}
                    </div>
                    <div class="sb-score">
                        Model Score: <b style="color:#F8FAFC;">{g['away']} {g['away_pts']:.1f} – {g['home']} {g['home_pts']:.1f}</b>
                        &nbsp;•&nbsp; Total: <b>{g['proj_total']:.1f}</b>
                    </div>
                    <div class="prob-wrap">
                        <div class="prob-labels">
                            <span>🟢 Model Win Chance ({fav_name})</span>
                            <b style="color:#00E676;">{m_pct:.0f}%</b>
                        </div>
                        <div class="prob-track"><div class="prob-fill-model" style="width:{m_pct:.0f}%;"></div></div>
                    </div>
                    <div class="prob-wrap">
                        <div class="prob-labels">
                            <span>🔵 Vegas Implied Chance ({fav_name})</span>
                            <b style="color:#38BDF8;">{v_pct:.0f}%</b>
                        </div>
                        <div class="prob-track"><div class="prob-fill-vegas" style="width:{v_pct:.0f}%;"></div></div>
                    </div>
                    <div style="font-size:0.79rem; color:#94A3B8; margin-top:6px;">💡 {g['reason']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            # Interactive Tap-to-Add Bet Buttons (Away Row & Home Row + Totals)
            away_sp_leg = {
                "id": f"sp_{g['away']}_{g['home']}",
                "game": g["matchup"],
                "market": "Spread",
                "label": g["away_sp_label"],
                "model_prob": g["away_cover_p"],
                "book_odds": -110,
                "detail": f"Model cover chance: {g['away_cover_p']*100:.0f}%",
            }
            home_sp_leg = {
                "id": f"sp_{g['home']}_{g['away']}",
                "game": g["matchup"],
                "market": "Spread",
                "label": g["home_sp_label"],
                "model_prob": g["home_cover_p"],
                "book_odds": -110,
                "detail": f"Model cover chance: {g['home_cover_p']*100:.0f}%",
            }
            away_ml_leg = {
                "id": f"ml_{g['away']}_{g['home']}",
                "game": g["matchup"],
                "market": "Moneyline",
                "label": f"{g['away']} ML",
                "model_prob": g["model_away_win_p"],
                "book_odds": g["away_ml"],
                "detail": f"Model {g['model_away_win_p']*100:.0f}% vs Vegas {g['vegas_away_win_p']*100:.0f}%",
            }
            home_ml_leg = {
                "id": f"ml_{g['home']}_{g['away']}",
                "game": g["matchup"],
                "market": "Moneyline",
                "label": f"{g['home']} ML",
                "model_prob": g["model_home_win_p"],
                "book_odds": g["home_ml"],
                "detail": f"Model {g['model_home_win_p']*100:.0f}% vs Vegas {g['vegas_home_win_p']*100:.0f}%",
            }
            over_leg = {
                "id": f"tot_over_{g['away']}_{g['home']}",
                "game": g["matchup"],
                "market": "Total",
                "label": f"{g['away']}/{g['home']} O {g['vegas_total']:.1f}",
                "model_prob": g["over_p"],
                "book_odds": -110,
                "detail": f"Model projects {g['proj_total']:.1f} pts ({g['over_p']*100:.0f}% Over)",
            }
            under_leg = {
                "id": f"tot_under_{g['away']}_{g['home']}",
                "game": g["matchup"],
                "market": "Total",
                "label": f"{g['away']}/{g['home']} U {g['vegas_total']:.1f}",
                "model_prob": g["under_p"],
                "book_odds": -110,
                "detail": f"Model projects {g['proj_total']:.1f} pts ({g['under_p']*100:.0f}% Under)",
            }

            r1c1, r1c2, r1c3 = st.columns(3)
            with r1c1:
                sel = away_sp_leg["id"] in st.session_state.slip
                if st.button(
                    f"{'✓ ' if sel else ''}{g['away_sp_label']}\n({g['away_cover_p']*100:.0f}%)",
                    key=f"btn_{away_sp_leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                ):
                    toggle_leg(away_sp_leg)
                    st.rerun()
            with r1c2:
                sel = away_ml_leg["id"] in st.session_state.slip
                if st.button(
                    f"{'✓ ' if sel else ''}{g['away']} ML {format_odds(g['away_ml'])}\n({g['model_away_win_p']*100:.0f}%)",
                    key=f"btn_{away_ml_leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                ):
                    toggle_leg(away_ml_leg)
                    st.rerun()
            with r1c3:
                sel = over_leg["id"] in st.session_state.slip
                if st.button(
                    f"{'✓ ' if sel else ''}Over {g['vegas_total']:.1f}\n({g['over_p']*100:.0f}%)",
                    key=f"btn_{over_leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                ):
                    toggle_leg(over_leg)
                    st.rerun()

            r2c1, r2c2, r2c3 = st.columns(3)
            with r2c1:
                sel = home_sp_leg["id"] in st.session_state.slip
                if st.button(
                    f"{'✓ ' if sel else ''}{g['home_sp_label']}\n({g['home_cover_p']*100:.0f}%)",
                    key=f"btn_{home_sp_leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                ):
                    toggle_leg(home_sp_leg)
                    st.rerun()
            with r2c2:
                sel = home_ml_leg["id"] in st.session_state.slip
                if st.button(
                    f"{'✓ ' if sel else ''}{g['home']} ML {format_odds(g['home_ml'])}\n({g['model_home_win_p']*100:.0f}%)",
                    key=f"btn_{home_ml_leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                ):
                    toggle_leg(home_ml_leg)
                    st.rerun()
            with r2c3:
                sel = under_leg["id"] in st.session_state.slip
                if st.button(
                    f"{'✓ ' if sel else ''}Under {g['vegas_total']:.1f}\n({g['under_p']*100:.0f}%)",
                    key=f"btn_{under_leg['id']}",
                    type="primary" if sel else "secondary",
                    use_container_width=True,
                ):
                    toggle_leg(under_leg)
                    st.rerun()

            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

# =========================================================
# VIEW 2: PLAYER PROPS (100% TAP-BASED, ZERO DROPDOWNS)
# =========================================================
elif st.session_state.active_nav == "🎯 Props":
    if not games_list:
        st.info("No games available for this week.")
    else:
        matchup_names = [g["matchup"] for g in games_list]
        if "prop_game" not in st.session_state or st.session_state.prop_game not in matchup_names:
            st.session_state.prop_game = matchup_names[0]

        st.markdown("**1. Tap a Game**")
        sel_game = st.pills(
            "Game",
            options=matchup_names,
            default=st.session_state.prop_game,
            selection_mode="single",
            label_visibility="collapsed",
        )
        if sel_game is not None:
            st.session_state.prop_game = sel_game

        prop_cats = list(PROP_SPECS.keys())
        if "prop_cat" not in st.session_state:
            st.session_state.prop_cat = prop_cats[0]

        st.markdown("**2. Tap a Stat Category**")
        sel_cat = st.pills(
            "Category",
            options=prop_cats,
            default=st.session_state.prop_cat,
            selection_mode="single",
            label_visibility="collapsed",
        )
        if sel_cat is not None:
            st.session_state.prop_cat = sel_cat

        g_obj = next(g for g in games_list if g["matchup"] == st.session_state.prop_game)
        prop_rows = get_game_props(g_obj["away"], g_obj["home"], st.session_state.prop_cat)

        if not prop_rows:
            st.info("No qualifying player stats found for this matchup yet.")
        else:
            st.caption("Tap **Over** or **Under** on any player to light it up and add it to your Bet Slip.")
            for pr in prop_rows[:10]:
                adj_color = "#00E676" if pr["mult_pct"] >= 0 else "#F87171"
                st.markdown(
                    f"""
                    <div class="sb-card" style="padding:10px 12px;">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <div>
                                <span style="font-weight:800; color:#F8FAFC; font-size:0.98rem;">{pr['player']}</span>
                                <span style="color:#94A3B8; font-size:0.80rem;"> ({pr['team']} {pr['pos']} vs {pr['opp']})</span>
                            </div>
                            <span style="color:{adj_color}; font-weight:700; font-size:0.78rem;">Matchup {pr['mult_pct']:+.1f}%</span>
                        </div>
                        <div style="font-size:0.82rem; color:#CBD5E1; margin-top:4px;">
                            Model Projection: <b style="color:#00E676;">{pr['proj']:.1f}</b>
                            &nbsp;•&nbsp; Last 4 Avg: <b>{pr['last4_avg']:.1f}</b>
                            &nbsp;•&nbsp; Est. Line: <b>{pr['est_line']}</b>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                over_leg = {
                    "id": f"prop_{pr['player_id']}_{pr['prop_label']}_Over",
                    "game": g_obj["matchup"],
                    "market": pr["prop_label"],
                    "label": f"{pr['player']} Over {pr['est_line']} {pr['prop_label']}",
                    "model_prob": pr["p_over"],
                    "book_odds": -115,
                    "detail": f"Model projects {pr['proj']:.1f} ({pr['p_over']*100:.0f}% Over)",
                }
                under_leg = {
                    "id": f"prop_{pr['player_id']}_{pr['prop_label']}_Under",
                    "game": g_obj["matchup"],
                    "market": pr["prop_label"],
                    "label": f"{pr['player']} Under {pr['est_line']} {pr['prop_label']}",
                    "model_prob": pr["p_under"],
                    "book_odds": -115,
                    "detail": f"Model projects {pr['proj']:.1f} ({pr['p_under']*100:.0f}% Under)",
                }

                pc1, pc2 = st.columns(2)
                with pc1:
                    sel = over_leg["id"] in st.session_state.slip
                    if st.button(
                        f"{'✓ ' if sel else ''}Over {pr['est_line']} ({pr['p_over']*100:.0f}%)",
                        key=f"btn_{over_leg['id']}",
                        type="primary" if sel else "secondary",
                        use_container_width=True,
                    ):
                        toggle_leg(over_leg)
                        st.rerun()
                with pc2:
                    sel = under_leg["id"] in st.session_state.slip
                    if st.button(
                        f"{'✓ ' if sel else ''}Under {pr['est_line']} ({pr['p_under']*100:.0f}%)",
                        key=f"btn_{under_leg['id']}",
                        type="primary" if sel else "secondary",
                        use_container_width=True,
                    ):
                        toggle_leg(under_leg)
                        st.rerun()

            # Custom Sportsbook Prop Line Checker (No Dropdown!)
            st.divider()
            st.markdown("#### 🔍 Check a Specific FanDuel / DraftKings Prop Line")
            p_names = [p["player"] for p in prop_rows[:8]]
            if "chk_player" not in st.session_state or st.session_state.chk_player not in p_names:
                st.session_state.chk_player = p_names[0]
            picked_p = st.pills(
                "Pick Player",
                options=p_names,
                default=st.session_state.chk_player,
                selection_mode="single",
                label_visibility="collapsed",
            )
            if picked_p is not None:
                st.session_state.chk_player = picked_p

            pr_sel = next(p for p in prop_rows if p["player"] == st.session_state.chk_player)
            custom_line = st.number_input(
                f"Enter FanDuel/DraftKings line for {pr_sel['player']} ({st.session_state.prop_cat})",
                min_value=0.5,
                value=float(pr_sel["est_line"]),
                step=0.5,
            )
            z_c = (pr_sel["proj"] - custom_line) / pr_sel["std"]
            p_over_c = float(np.clip(norm_cdf(z_c), 0.08, 0.92))
            p_under_c = 1.0 - p_over_c
            best_side = "OVER" if p_over_c >= p_under_c else "UNDER"
            best_prob = max(p_over_c, p_under_c)
            hit_cnt = sum(v > custom_line for v in pr_sel["history"])
            tot_g = len(pr_sel["history"])

            cc1, cc2, cc3 = st.columns(3)
            cc1.metric("Model Projection", f"{pr_sel['proj']:.1f}")
            cc2.metric("Best Lean", f"{best_side} ({best_prob*100:.0f}%)")
            cc3.metric("2026 Over Rate", f"{hit_cnt}/{tot_g}", f"{(hit_cnt/tot_g)*100:.0f}%")

            custom_leg = {
                "id": f"custom_prop_{pr_sel['player_id']}_{st.session_state.prop_cat}_{custom_line}_{best_side}",
                "game": g_obj["matchup"],
                "market": st.session_state.prop_cat,
                "label": f"{pr_sel['player']} {best_side.title()} {custom_line} {st.session_state.prop_cat}",
                "model_prob": best_prob,
                "book_odds": -115,
                "detail": f"Model projects {pr_sel['proj']:.1f} ({best_prob*100:.0f}%)",
            }
            if st.button(f"➕ Add {custom_leg['label']} to Bet Slip", type="primary", use_container_width=True):
                st.session_state.slip[custom_leg["id"]] = custom_leg
                st.rerun()

# =========================================================
# VIEW 3: 3 AUTO-GENERATED PARLAYS
# =========================================================
elif st.session_state.active_nav == "⚡ Parlays":
    st.markdown("### ⚡ Auto-Generated Week Parlays")
    st.caption("Built automatically from the week's highest-edge `nflfastR` model plays. Tap any card to load it into your Bet Slip and compare live FanDuel/DraftKings odds.")

    if not candidate_legs:
        st.info("Not enough game data this week to generate parlays.")
    else:
        # Let user crank up the Juiced tier if they want
        juiced_map = {"6 Legs": 6, "8 Legs": 8, "10 Legs": 10, "MAX SLATE": 16}
        if "juiced_size" not in st.session_state:
            st.session_state.juiced_size = "8 Legs"

        p_cons = build_parlay(candidate_legs, 2.00, 4.00, "conservative")
        p_mid = build_parlay(candidate_legs, 4.01, 11.00, "balanced")
        p_juice = build_parlay(candidate_legs, 11.01, 99999.0, "juiced", target_legs=juiced_map[st.session_state.juiced_size])

        def render_parlay_card(title: str, subtitle: str, accent: str, legs: list[dict], btn_key: str):
            if not legs:
                st.warning(f"Not enough qualifying legs to build {title} this week.")
                return
            comb_prob = float(np.prod([l["model_prob"] for l in legs]))
            comb_dec = float(np.prod([american_to_decimal(l["book_odds"]) for l in legs]))
            est_book_odds = decimal_to_american(comb_dec)
            model_fair_odds = prob_to_american(comb_prob)
            book_imp_prob = (1.0 / comb_dec) * 100
            payout_10 = 10.0 * comb_dec

            leg_html = ""
            for l in legs:
                leg_html += (
                    f"<div style='padding:6px 0; border-bottom:1px solid #1E293B; display:flex; justify-content:space-between; gap:8px;'>"
                    f"<div><b style='color:#F8FAFC;'>{l['label']}</b><br/><span style='font-size:0.76rem; color:#94A3B8;'>{l['game']} • {l['detail']}</span></div>"
                    f"<div style='text-align:right; white-space:nowrap;'><span style='color:{accent}; font-weight:800;'>{format_odds(l['book_odds'])}</span><br/>"
                    f"<span style='font-size:0.74rem; color:#CBD5E1;'>{l['model_prob']*100:.0f}%</span></div></div>"
                )

            st.markdown(
                f"""
                <div class="sb-card" style="border-left: 5px solid {accent};">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                        <div>
                            <div style="font-size:1.08rem; font-weight:800; color:#FFFFFF;">{title}</div>
                            <div style="font-size:0.78rem; color:#94A3B8;">{subtitle} • {len(legs)} Legs</div>
                        </div>
                        <div style="text-align:right;">
                            <div style="font-size:1.25rem; font-weight:900; color:{accent};">{format_odds(est_book_odds)}</div>
                            <div style="font-size:0.74rem; color:#CBD5E1;">$10 wins <b>${payout_10:,.2f}</b></div>
                        </div>
                    </div>
                    <div style="display:flex; gap:12px; margin:10px 0 8px 0; background:#0F1722; padding:8px 10px; border-radius:10px; font-size:0.80rem;">
                        <div>Model Fair Odds: <b style="color:#00E676;">{format_odds(model_fair_odds)}</b></div>
                        <div>Model Hit %: <b style="color:#00E676;">{comb_prob*100:.1f}%</b></div>
                        <div>Book Implied: <b style="color:#38BDF8;">{book_imp_prob:.1f}%</b></div>
                    </div>
                    {leg_html}
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(f"🎫 Load {title} into Bet Slip & Compare to FD/DK", key=btn_key, type="primary", use_container_width=True):
                load_parlay_to_slip(legs)
                st.rerun()
            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)

        render_parlay_card(
            "🛡️ Conservative Parlay",
            "Target: +100 to +300 • Safest high-probability legs",
            "#00E676",
            p_cons,
            "load_cons",
        )
        render_parlay_card(
            "⚖️ Middle Ground Parlay",
            "Target: +301 to +1,000 • Balanced value & upside",
            "#38BDF8",
            p_mid,
            "load_mid",
        )

        st.markdown("**🚀 Juiced Longshot Size**")
        sel_js = st.pills(
            "Juiced Legs",
            options=list(juiced_map.keys()),
            default=st.session_state.juiced_size,
            selection_mode="single",
            label_visibility="collapsed",
        )
        if sel_js is not None and sel_js != st.session_state.juiced_size:
            st.session_state.juiced_size = sel_js
            st.rerun()

        render_parlay_card(
            "🚀 Juiced Longshot Parlay",
            "Target: +1,000+ • Max-upside positive-edge lotto",
            "#F59E0B",
            p_juice,
            "load_juice",
        )

# =========================================================
# VIEW 4: BET SLIP & FANDUEL / DRAFTKINGS ODDS COMPARATOR
# =========================================================
elif st.session_state.active_nav == "🎫 Bet Slip":
    st.markdown("### 🎫 Your Parlay Bet Slip")

    slip_legs = list(st.session_state.slip.values())
    if not slip_legs:
        st.markdown(
            """
            <div class="sb-card" style="text-align:center; padding:26px 14px;">
                <div style="font-size:1.8rem;">🎫</div>
                <div style="font-weight:800; font-size:1.05rem; margin-top:6px;">Your Bet Slip is Empty</div>
                <div style="color:#94A3B8; font-size:0.85rem; margin-top:4px;">
                    Tap any Spread, Moneyline, Total, or Player Prop—or load one of the 3 Auto-Parlays—to compare against FanDuel and DraftKings.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        b1, b2 = st.columns(2)
        with b1:
            if st.button("🏈 Browse Games", type="primary", use_container_width=True):
                st.session_state.active_nav = "🏈 Games"
                st.rerun()
        with b2:
            if st.button("⚡ View 3 Auto-Parlays", type="secondary", use_container_width=True):
                st.session_state.active_nav = "⚡ Parlays"
                st.rerun()
    else:
        # List each leg with one-tap remove
        for leg in slip_legs:
            lc1, lc2 = st.columns([4.5, 1])
            with lc1:
                st.markdown(
                    f"""
                    <div class="sb-card" style="padding:9px 12px; margin-bottom:4px;">
                        <div style="font-weight:800; color:#F8FAFC;">{leg['label']}</div>
                        <div style="font-size:0.78rem; color:#94A3B8;">{leg['game']} • {leg['detail']} • Model: <b style="color:#00E676;">{leg['model_prob']*100:.0f}%</b></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with lc2:
                if st.button("✕", key=f"rm_{leg['id']}", use_container_width=True):
                    del st.session_state.slip[leg["id"]]
                    st.rerun()

        if st.button("🗑️ Clear All Legs", use_container_width=True):
            st.session_state.slip = {}
            st.rerun()

        # Combined Model Math
        comb_prob = float(np.prod([l["model_prob"] for l in slip_legs]))
        model_fair_odds = prob_to_american(comb_prob)
        est_dec = float(np.prod([american_to_decimal(l["book_odds"]) for l in slip_legs]))
        est_odds = decimal_to_american(est_dec)

        st.divider()
        st.markdown("#### 📊 Model Fair Price")
        m1, m2, m3 = st.columns(3)
        m1.metric("Legs", f"{len(slip_legs)}")
        m2.metric("Model Hit %", f"{comb_prob*100:.1f}%")
        m3.metric("Model Fair Odds", format_odds(model_fair_odds))
        st.caption(
            f"Plain English: Based on `nflfastR` EPA, this parlay should hit about **{comb_prob*100:.1f}%** of the time. "
            f"Any sportsbook offering **better than {format_odds(model_fair_odds)}** is giving you a positive mathematical edge (+EV)."
        )

        # Sportsbook Comparison Inputs
        st.divider()
        st.markdown("#### 🆚 Compare Against FanDuel & DraftKings")

        stake_choice = st.pills(
            "Bet Amount",
            options=["$5", "$10", "$25", "$50", "$100"],
            default="$10",
            selection_mode="single",
        )
        stake = float(stake_choice.replace("$", "")) if stake_choice else 10.0

        oc1, oc2 = st.columns(2)
        with oc1:
            fd_odds = st.number_input(
                "FanDuel Parlay Odds (e.g. 350 or -110)",
                value=int(est_odds),
                step=10,
                help="Enter positive odds like 450 for +450, or negative like -110.",
            )
        with oc2:
            dk_odds = st.number_input(
                "DraftKings Parlay Odds (e.g. 340 or -115)",
                value=int(est_odds - 15 if est_odds > 150 else est_odds - 5),
                step=10,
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
                headline = f"✅ {book_name} BEATS THE MODEL (+{ev_pct:.1f}% Edge)"
                plain = f"{book_name} is paying MORE than our model's fair odds ({format_odds(model_fair_odds)}). Good value bet!"
            elif ev_pct >= -3.0:
                cls = "verdict-mid"
                headline = f"⚖️ {book_name} IS FAIR ({ev_pct:+.1f}% Edge)"
                plain = f"Right around the model's true price ({format_odds(model_fair_odds)}). Solid if you like the matchups."
            else:
                cls = "verdict-bad"
                headline = f"🚫 {book_name} UNDERPAYS ({ev_pct:.1f}% Edge)"
                plain = f"{book_name} is paying less than the true risk. Shop another book or trim the weakest leg."

            st.markdown(
                f"""
                <div class="{cls}">
                    <div style="font-weight:800; font-size:0.98rem; color:#FFFFFF;">{headline}</div>
                    <div style="font-size:0.82rem; color:#E2E8F0; margin-top:4px;">{plain}</div>
                    <div style="display:flex; justify-content:space-between; margin-top:8px; font-size:0.80rem; color:#CBD5E1; flex-wrap:wrap; gap:6px;">
                        <span>Odds: <b style="color:{color};">{format_odds(odds_val)}</b></span>
                        <span>Model % vs Book %: <b>{comb_prob*100:.1f}%</b> vs <b>{imp_p:.1f}%</b></span>
                        <span>${stake:.0f} Pays: <b style="color:#00E676;">${payout:,.2f}</b> (+${profit:,.2f})</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            return ev_pct

        fd_ev = eval_book("FanDuel", int(fd_odds), "#38BDF8")
        dk_ev = eval_book("DraftKings", int(dk_odds), "#00E676")

        if fd_ev is not None and dk_ev is not None:
            if fd_ev > dk_ev:
                st.success(f"🏆 **Best Book:** Place this on **FanDuel ({format_odds(int(fd_odds))})** — it beats DraftKings by **{fd_ev - dk_ev:.1f}%** in value.")
            elif dk_ev > fd_ev:
                st.success(f"🏆 **Best Book:** Place this on **DraftKings ({format_odds(int(dk_odds))})** — it beats FanDuel by **{dk_ev - fd_ev:.1f}%** in value.")
            else:
                st.info("🤝 **Tie:** Both FanDuel and DraftKings are offering identical value on this parlay.")
