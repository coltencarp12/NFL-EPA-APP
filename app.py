import streamlit as st
import nflreadpy as nfl
import pandas as pd
import numpy as np

st.set_page_config(page_title="NFL EPA Betting Model", page_icon="🏈", layout="centered")

SEASON = 2026

@st.cache_data(ttl=3600)
def load_nfl_data(season: int):
    pbp = nfl.load_pbp(season).to_pandas()
    sched = nfl.load_schedules(season).to_pandas()
    players = nfl.load_player_stats(season).to_pandas()
    return pbp, sched, players

def format_spread(home_margin: float, home: str, away: str) -> str:
    if abs(home_margin) < 0.05:
        return "PK"
    if home_margin > 0:
        return f"{home} -{home_margin:.1f}"
    return f"{away} -{abs(home_margin):.1f}"

def build_team_epa(pbp: pd.DataFrame) -> tuple[pd.DataFrame, float, float, float]:
    df = pbp[(pbp["season_type"] == "REG") & (pbp["play_type"].isin(["pass", "rush"]))].dropna(subset=["epa", "posteam", "defteam"])
    max_wk = int(df["week"].max())
    recent_cut = max(1, max_wk - 3)
    recent = df[df["week"] >= recent_cut]

    def agg_side(data: pd.DataFrame, team_col: str, prefix: str) -> pd.DataFrame:
        overall = data.groupby(team_col)["epa"].mean().rename(f"{prefix}_epa")
        passing = data[data["play_type"] == "pass"].groupby(team_col)["epa"].mean().rename(f"{prefix}_pass_epa")
        rushing = data[data["play_type"] == "rush"].groupby(team_col)["epa"].mean().rename(f"{prefix}_rush_epa")
        return pd.concat([overall, passing, rushing], axis=1)

    off_all = agg_side(df, "posteam", "off")
    off_rec = agg_side(recent, "posteam", "off_rec")
    def_all = agg_side(df, "defteam", "def")
    def_rec = agg_side(recent, "defteam", "def_rec")

    plays_per_game = (
        df.groupby(["posteam", "game_id"]).size().groupby("posteam").mean().rename("plays_pg")
    )

    stats = pd.concat([off_all, off_rec, def_all, def_rec, plays_per_game], axis=1)
    # Blend 60% full season + 40% last 4 weeks
    for side in ["off", "def"]:
        for metric in ["epa", "pass_epa", "rush_epa"]:
            stats[f"{side}_{metric}_blend"] = (
                0.60 * stats[f"{side}_{metric}"] + 0.40 * stats[f"{side}_rec_{metric}"].fillna(stats[f"{side}_{metric}"])
            )

    lg_epa = float(df["epa"].mean())
    lg_pass_epa = float(df[df["play_type"] == "pass"]["epa"].mean())
    lg_rush_epa = float(df[df["play_type"] == "rush"]["epa"].mean())
    return stats, lg_epa, lg_pass_epa, lg_rush_epa

st.title("🏈 NFL EPA Model")
st.caption("Powered by nflverse / nflfastR open-source EPA data — no paid APIs")

with st.spinner("Loading 2026 nflverse play-by-play & player data..."):
    pbp, sched, players = load_nfl_data(SEASON)

reg_sched = sched[sched["game_type"] == "REG"].copy()
completed = reg_sched.dropna(subset=["home_score", "away_score"])
upcoming = reg_sched[reg_sched["home_score"].isna()]

if not upcoming.empty:
    default_week = int(upcoming["week"].min())
else:
    default_week = int(reg_sched["week"].max())

all_weeks = sorted(reg_sched["week"].dropna().astype(int).unique().tolist())
selected_week = st.selectbox("Select Week", all_weeks, index=all_weeks.index(default_week))

team_epa, lg_epa, lg_pass_epa, lg_rush_epa = build_team_epa(pbp)
lg_ppg = float((completed["home_score"].mean() + completed["away_score"].mean()) / 2) if not completed.empty else 22.5
lg_plays = float(team_epa["plays_pg"].mean())

week_games = reg_sched[reg_sched["week"] == selected_week].copy()

# Calculate projections for every game in the selected week
game_rows = []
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

    proj_margin = home_pts - away_pts
    proj_total = home_pts + away_pts

    vegas_spread = g.get("spread_line", np.nan)
    vegas_total = g.get("total_line", np.nan)

    spread_edge = (proj_margin - vegas_spread) if pd.notna(vegas_spread) else np.nan
    total_edge = (proj_total - vegas_total) if pd.notna(vegas_total) else np.nan

    if pd.notna(spread_edge):
        spread_pick = f"{home} ({spread_edge:+.1f} pts)" if spread_edge > 0 else f"{away} ({abs(spread_edge):+.1f} pts)"
    else:
        spread_pick = "—"

    if pd.notna(total_edge):
        total_pick = f"OVER ({total_edge:+.1f})" if total_edge > 0 else f"UNDER ({total_edge:+.1f})"
    else:
        total_pick = "—"

    game_rows.append({
        "Matchup": f"{away} @ {home}",
        "away": away,
        "home": home,
        "home_pts": home_pts,
        "away_pts": away_pts,
        "proj_margin": proj_margin,
        "Model Spread": format_spread(proj_margin, home, away),
        "Vegas Spread": format_spread(vegas_spread, home, away) if pd.notna(vegas_spread) else "TBD",
        "Spread Edge": spread_pick,
        "abs_spread_edge": abs(spread_edge) if pd.notna(spread_edge) else 0.0,
        "Model Total": round(proj_total, 1),
        "Vegas Total": round(vegas_total, 1) if pd.notna(vegas_total) else None,
        "Total Edge": total_pick,
        "abs_total_edge": abs(total_edge) if pd.notna(total_edge) else 0.0,
    })

games_df = pd.DataFrame(game_rows)

tab1, tab2, tab3 = st.tabs(["Spreads & Totals", "Player Props", "EPA Matchup"])

# --- TAB 1: SPREADS & TOTALS ---
with tab1:
    st.subheader(f"Week {selected_week} Best Edges")
    if games_df.empty:
        st.info("No games found for this week.")
    else:
        ranked = games_df.sort_values("abs_spread_edge", ascending=False)
        for _, row in ranked.iterrows():
            with st.container(border=True):
                st.markdown(f"**{row['Matchup']}** — Projected Score: **{row['away']} {row['away_pts']:.1f}** | **{row['home']} {row['home_pts']:.1f}**")
                c1, c2 = st.columns(2)
                c1.metric("Model Spread", row["Model Spread"], f"Vegas: {row['Vegas Spread']}")
                c2.metric("Model Total", f"{row['Model Total']}", f"Vegas: {row['Vegas Total'] or 'TBD'}")
                st.caption(f"Spread Lean: **{row['Spread Edge']}**  •  Total Lean: **{row['Total Edge']}**")

# --- TAB 2: PLAYER PROPS & LINE CHECKER ---
with tab2:
    st.subheader("Matchup-Adjusted Player Props")
    if not games_df.empty:
        chosen_game = st.selectbox("Pick a Game", games_df["Matchup"].tolist())
        g_info = games_df[games_df["Matchup"] == chosen_game].iloc[0]
        home, away = g_info["home"], g_info["away"]

        team_col = "team" if "team" in players.columns else "recent_team"
        p_reg = players[(players["season_type"] == "REG") & (players[team_col].isin([home, away]))].copy()

        # Opponent EPA adjustment multipliers (capped at +/-15%)
        def get_mult(off_team: str, play_kind: str) -> float:
            opp = away if off_team == home else home
            if opp not in team_epa.index:
                return 1.0
            if play_kind == "pass":
                diff = team_epa.loc[opp, "def_pass_epa_blend"] - lg_pass_epa
            else:
                diff = team_epa.loc[opp, "def_rush_epa_blend"] - lg_rush_epa
            return float(np.clip(1.0 + diff * 0.75, 0.85, 1.15))

        prop_options = {
            "Passing Yards": ("QB", "passing_yards", "pass"),
            "Passing TDs": ("QB", "passing_tds", "pass"),
            "Rushing Yards": ("RB", "rushing_yards", "rush"),
            "Receiving Yards": ("WR/TE", "receiving_yards", "pass"),
            "Receptions": ("WR/TE", "receptions", "pass"),
        }

        selected_prop = st.selectbox("Prop Category", list(prop_options.keys()))
        pos_group, stat_col, kind = prop_options[selected_prop]

        if pos_group == "WR/TE":
            pos_df = p_reg[p_reg["position"].isin(["WR", "TE", "RB"])]
        else:
            pos_df = p_reg[p_reg["position"] == pos_group]

        rows = []
        for (pid, pname, pteam, ppos), grp in pos_df.groupby(["player_id", "player_display_name", team_col, "position"]):
            grp = grp.sort_values("week")
            vals = grp[stat_col].fillna(0)
            if len(vals) < 2 or vals.mean() < (15 if "yards" in stat_col else 0.5):
                continue
            season_avg = vals.mean()
            last4_avg = vals.tail(4).mean()
            base_proj = 0.60 * season_avg + 0.40 * last4_avg
            mult = get_mult(pteam, kind)
            proj = base_proj * mult
            rows.append({
                "Player": pname,
                "Team": pteam,
                "Pos": ppos,
                "Projection": round(proj, 1),
                "Season Avg": round(season_avg, 1),
                "Last 4 Avg": round(last4_avg, 1),
                "Matchup Adj": f"{(mult - 1) * 100:+.1f}%",
                "_history": vals.tolist(),
            })

        if rows:
            prop_df = pd.DataFrame(rows).sort_values("Projection", ascending=False)
            st.dataframe(
                prop_df[["Player", "Team", "Projection", "Last 4 Avg", "Matchup Adj"]],
                use_container_width=True,
                hide_index=True,
            )

            st.divider()
            st.markdown("#### 🎯 FanDuel / DraftKings Line Checker")
            check_player = st.selectbox("Select Player", prop_df["Player"].tolist())
            p_row = prop_df[prop_df["Player"] == check_player].iloc[0]
            book_line = st.number_input(
                f"Enter Sportsbook Line for {check_player} ({selected_prop})",
                min_value=0.0,
                value=float(round(p_row["Projection"] * 2) / 2),
                step=0.5,
            )
            edge = p_row["Projection"] - book_line
            hist = p_row["_history"]
            hit_over = sum(v > book_line for v in hist)
            hit_pct = (hit_over / len(hist)) * 100

            c1, c2, c3 = st.columns(3)
            c1.metric("Model Proj", f"{p_row['Projection']:.1f}")
            c2.metric("Edge", f"{edge:+.1f}", "OVER" if edge > 0 else "UNDER")
            c3.metric("2026 Over Rate", f"{hit_over}/{len(hist)}", f"{hit_pct:.0f}%")
        else:
            st.info("No qualifying players found for this category.")

# --- TAB 3: EPA MATCHUP BREAKDOWN ---
with tab3:
    st.subheader("Pass vs. Rush EPA Matchup")
    if not games_df.empty:
        epa_game = st.selectbox("Inspect Matchup", games_df["Matchup"].tolist(), key="epa_sel")
        g_info = games_df[games_df["Matchup"] == epa_game].iloc[0]
        h_tm, a_tm = g_info["home"], g_info["away"]
        h, a = team_epa.loc[h_tm], team_epa.loc[a_tm]

        st.caption("Positive Offensive EPA = Good Offense  •  Negative Defensive EPA = Good Defense")
        comp = pd.DataFrame({
            "Metric (EPA/Play)": ["Pass Offense", "Pass Defense Allowed", "Rush Offense", "Rush Defense Allowed", "Overall Offense", "Overall Defense Allowed"],
            a_tm: [
                round(a["off_pass_epa_blend"], 3), round(a["def_pass_epa_blend"], 3),
                round(a["off_rush_epa_blend"], 3), round(a["def_rush_epa_blend"], 3),
                round(a["off_epa_blend"], 3), round(a["def_epa_blend"], 3),
            ],
            h_tm: [
                round(h["off_pass_epa_blend"], 3), round(h["def_pass_epa_blend"], 3),
                round(h["off_rush_epa_blend"], 3), round(h["def_rush_epa_blend"], 3),
                round(h["off_epa_blend"], 3), round(h["def_epa_blend"], 3),
            ],
        })
        st.dataframe(comp, use_container_width=True, hide_index=True)
