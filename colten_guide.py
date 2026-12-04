import html
import streamlit as st


# ==============================================================================
# 1. COMPLETE PLAIN-ENGLISH DICTIONARY (EVERY TERM, ACRONYM & BADGE IN THE APP)
# ==============================================================================
GLOSSARY_ENTRIES = [
    # --- BETTING, PERCENTAGES & ODDS ---
    {
        "term": "Model % (Win % / Hit %)",
        "category": "Betting & Odds",
        "plain": "How often The Colten Model expects this bet to win if the game were played 100 times.",
        "why": "Every button shows a percentage like (62%). That is NOT a guarantee—it means the model thinks the pick hits 62% of the time and misses 38% of the time.",
        "example": "Over 64.5 Rec Yds (63%) means the model projects the receiver clears 64.5 yards roughly 63 out of 100 times.",
    },
    {
        "term": "Implied Probability (Break-Even %)",
        "category": "Betting & Odds",
        "plain": "The win rate baked into the sportsbook's odds—how often you MUST win just to break even.",
        "why": "Sportsbooks charge a built-in fee (the 'vig'). Standard -110 odds require winning 52.4% of the time just to break even, not 50%.",
        "example": "-110 = 52.4% break-even • -115 = 53.5% • -150 = 60.0% • +100 = 50.0% • +150 = 40.0%.",
    },
    {
        "term": "Edge % (Edge Over the Sportsbook)",
        "category": "Betting & Odds",
        "plain": "The gap between The Colten Model's Win % and the sportsbook's Break-Even %.",
        "why": "This is the single most important number for finding value. Positive Edge means the model thinks a bet is more likely to hit than the price DraftKings or FanDuel is charging.",
        "example": "Model says 60% chance, DraftKings -115 implies 53.5% → Your Edge is +6.5% over the book.",
    },
    {
        "term": "+EV (Expected Value / Expected ROI)",
        "category": "Betting & Odds",
        "plain": "Your projected average profit per $100 bet if you placed this exact wager many times.",
        "why": "Even a longshot (+300) can be +EV if it wins more often than its price implies. Chasing +EV bets is how sharp bettors profit long-term.",
        "example": "+8.5% EV means over a large sample of similar bets, you'd expect to profit about $8.50 for every $100 risked.",
    },
    {
        "term": "Fair Odds (No-Vig Price)",
        "category": "Betting & Odds",
        "plain": "The true odds The Colten Model thinks a bet SHOULD cost if the sportsbook took zero cut.",
        "why": "Compare Fair Odds directly to DraftKings/FanDuel. If Fair Odds are -140 and the book offers -110, you're getting a discount.",
        "example": "A 60% Model Win % equals -150 Fair Odds. Finding that bet at -115 is a bargain.",
    },
    {
        "term": "Vig / Juice",
        "category": "Betting & Odds",
        "plain": "The sportsbook's built-in commission on every bet.",
        "why": "It's why both sides of a coin-flip prop are priced at -110 or -115 instead of +100. Your model's edge has to beat the vig to be profitable.",
        "example": "Betting $115 to win $100 at -115 includes the sportsbook's ~6.5% hold.",
    },
    {
        "term": "Moneyline (ML)",
        "category": "Betting & Odds",
        "plain": "A straight bet on which team wins the game—margin of victory does not matter.",
        "why": "Minus (-) marks the favorite (risk more to win $100). Plus (+) marks the underdog (risk $100 to win more).",
        "example": "Bengals -145 means risk $145 to win $100. Browns +125 means risk $100 to win $125.",
    },
    {
        "term": "Point Spread (ATS — Against the Spread)",
        "category": "Betting & Odds",
        "plain": "A handicap added to or subtracted from a team's final score to level the matchup.",
        "why": "Favorites (-3.5) must win by 4+ points. Underdogs (+3.5) win the bet if they win outright OR lose by 3 or fewer.",
        "example": "If the model projects Team A by 6.0 points and the spread is -3.5, the model sees a 2.5-point edge on Team A.",
    },
    {
        "term": "Game Total (Over / Under)",
        "category": "Betting & Odds",
        "plain": "The combined points scored by BOTH teams in the game.",
        "why": "Heavily influenced in this model by live weather (wind/rain/cold), neutral pace, and referee flag rates.",
        "example": "Total 44.5: A 24–21 final (45 pts) cashes the Over; 24–20 (44 pts) cashes the Under.",
    },
    {
        "term": "DK/FD Line Slider",
        "category": "Betting & Odds",
        "plain": "An interactive slider on every prop and parlay so you can match the exact live line on DraftKings or FanDuel.",
        "why": "Sportsbook prop lines move constantly. Sliding the line immediately recalculates the model's Over/Under %, Fair Odds, Last-5 chart, and auto-parlays.",
        "example": "Model defaults to 62.5 Rec Yds, DraftKings has 66.5 → slide to 66.5 to see the true Over/Under % at DK's exact number.",
    },
    {
        "term": "SGP Correlation (Same Game Parlay)",
        "category": "Betting & Odds",
        "plain": "Measures whether two legs from the same game help each other hit (Positive) or fight each other (Negative).",
        "why": "The Bet Slip flags combinations automatically: stacking a QB's passing yards with his WR1's receiving yards works together; pairing a QB's Over with his team's Under fights itself.",
        "example": "Positive: Joe Burrow Over Pass Yds + Ja'Marr Chase Over Rec Yds. Negative: Team A -6.5 + Team B QB Over Pass Yds? Actually can correlate if trailing—the slip evaluates every pair.",
    },
    {
        "term": "Quarter-Kelly Bankroll Sizing",
        "category": "Betting & Odds",
        "plain": "A math formula that recommends how many dollars of your bankroll to risk based on how big your Edge is.",
        "why": "Using 1/4 of full Kelly protects you from cold streaks while still scaling up your bet size on stronger edges—and telling you to bet $0 when there is no edge.",
        "example": "With a $250 bankroll, a +4% edge might suggest $6.50, while a negative-EV parlay recommends $0.",
    },
    {
        "term": "Walk-Forward Backtest (🧪 Lab)",
        "category": "Betting & Odds",
        "plain": "An honest historical test across the 2026 season using ONLY data available BEFORE each week kicked off.",
        "why": "Prevents 'cheating with hindsight.' Lets you verify whether tweaking model weights in the Lab actually improved accuracy across earlier 2026 weeks.",
        "example": "Testing Week 9 only uses stats from Weeks 1–8—never Week 9's final score.",
    },

    # --- TEAM & GAME MODEL FACTORS ---
    {
        "term": "EPA (Expected Points Added)",
        "category": "Team & Game Stats",
        "plain": "Measures how much every single play actually improved a team's chances of scoring.",
        "why": "Way smarter than raw yards: a 4-yard run on 3rd-and-3 is huge (+EPA), while a 6-yard pass on 3rd-and-12 is almost useless (-EPA).",
        "example": "+0.15 EPA/play is an elite offense; -0.10 EPA/play is a struggling unit.",
    },
    {
        "term": "SOS-Adjusted EPA (Strength of Schedule)",
        "category": "Team & Game Stats",
        "plain": "EPA adjusted for how tough or weak each team's opponents have been so far.",
        "why": "Stops the model from overrating a team that racked up easy stats against bottom-5 defenses.",
        "example": "Putting up +0.10 EPA against top-5 defenses scores higher than +0.12 EPA against bottom-5 defenses.",
    },
    {
        "term": "Success Rate",
        "category": "Team & Game Stats",
        "plain": "The percentage of plays that stay 'on schedule' and keep a drive moving forward.",
        "why": "Smooths out fluke 75-yard busted-coverage touchdowns so the model measures steady, repeatable drive efficiency.",
        "example": "Gaining 40% of needed yards on 1st down, 60% on 2nd down, or converting 3rd/4th down counts as a successful play.",
    },
    {
        "term": "Garbage-Time Filter",
        "category": "Team & Game Stats",
        "plain": "Removes meaningless late-game plays when one team is already up big in the 4th quarter.",
        "why": "Prevents 'prevent defense' yards in a 28-point blowout from fooling the model into thinking a bad offense is good.",
        "example": "Filters out kneels, spikes, and 4th-quarter snaps where win probability is below 5% or above 95%.",
    },
    {
        "term": "Trenches (OL Pass Protection vs. DL Pressure)",
        "category": "Team & Game Stats",
        "plain": "Compares how often an offensive line allows QB pressure against how often the opposing defensive line generates it.",
        "why": "Blends play-by-play sacks/QB hits with Pro Football Reference (PFR) pressure % to spot mismatches that wreck passing games.",
        "example": "A shaky OL facing an elite pass rush shifts both the game spread and the QB's passing projection down.",
    },
    {
        "term": "Turnover Luck Regression",
        "category": "Team & Game Stats",
        "plain": "Gently dials back teams riding unsustainable fumble recoveries or lucky interception streaks.",
        "why": "Turnovers bounce wildly from week to week. Teams living off +12 turnover luck tend to cool off; unlucky teams tend to bounce back.",
        "example": "If a team has recovered 85% of loose fumbles (league average is ~50%), the model shaves off part of that fluke margin.",
    },
    {
        "term": "Rest & Short-Week Fatigue",
        "category": "Team & Game Stats",
        "plain": "Adjusts for extra rest coming off a Bye Week or Thursday game versus short rest on Thursday Night Football.",
        "why": "Well-rested teams (10–14 days) consistently outperform opponents playing on 4 days' rest.",
        "example": "Team A off a Bye (14 days) vs. Team B on regular rest (7 days) grants Team A a built-in spread boost.",
    },
    {
        "term": "Special Teams & Field Position EPA",
        "category": "Team & Game Stats",
        "plain": "Tracks points gained or lost on kickoffs, punts, returns, and field goals.",
        "why": "Hidden yards from great punting and reliable kickers quietly swing close NFL spreads by 1–2 points.",
        "example": "Starting drives at the 34-yard line instead of the 22 gives an offense a major scoring advantage.",
    },
    {
        "term": "Neutral Pace",
        "category": "Team & Game Stats",
        "plain": "How fast a team snaps the ball when the score is close (not hurrying up or bleeding clock).",
        "why": "Two fast-paced offenses run more total plays, pushing Game Totals and player volume props upward.",
        "example": "High-tempo matchups add extra drives and bump both teams' projected scores.",
    },
    {
        "term": "Divisional Tightener",
        "category": "Team & Game Stats",
        "plain": "Slightly trims lopsided spreads when two division rivals play each other.",
        "why": "Division opponents face each other twice a year and know each other's playbooks, historically keeping games closer than raw power ratings suggest.",
        "example": "A projected 10-point margin tightens by ~10% to 9.0 points in a divisional matchup.",
    },
    {
        "term": "Dome-to-Cold Grass Split",
        "category": "Team & Game Stats",
        "plain": "Applies a small penalty to indoor dome teams traveling outdoors into freezing winter weather.",
        "why": "Teams built for fast turf in climate-controlled domes historically lose offensive efficiency in sub-40°F outdoor games.",
        "example": "A dome offense visiting Buffalo or Cleveland in 30°F wind takes a slight scoring hit.",
    },

    # --- PLAYER PROPS & NEXT GEN METRICS ---
    {
        "term": "Projected Stat (Colten Proj)",
        "category": "Player Props & Next Gen",
        "plain": "The exact yardage, catch, carry, or touchdown average The Colten Model projects for a player this week.",
        "why": "Starts with the player's season & recent form, then adjusts for opponent defense, game script, trenches, weather, snaps, Next Gen Stats, and expected yards.",
        "example": "Proj 74.2 Rec Yds against a 66.5 sportsbook line leans Over.",
    },
    {
        "term": "Matchup Adjustment (Colten +/-%)",
        "category": "Player Props & Next Gen",
        "plain": "Shows how much the model boosted (+) or lowered (-) a player's baseline average for THIS specific matchup.",
        "why": "Instantly tells you whether the matchup, weather, and trends are helping or hurting the player compared to their normal average.",
        "example": "+8.5% means a favorable defense, rising snaps, or strong Next Gen efficiency is boosting their projection.",
    },
    {
        "term": "Last 4 Avg & Last 5 Hit Chart",
        "category": "Player Props & Next Gen",
        "plain": "The player's recent 4-game average plus a visual 5-game bar chart compared directly to the active line.",
        "why": "Green bars cleared the current line; red bars fell short. When you drag the DK/FD slider, the dashed line and bar colors update immediately.",
        "example": "4/5 green bars at 58.5 yards tells you the player has been clearing that number consistently.",
    },
    {
        "term": "CPOE (Completion % Over Expected — Next Gen Stats)",
        "category": "Player Props & Next Gen",
        "plain": "Measures how accurate a QB is after accounting for throw difficulty (distance, tight coverage, sideline throws).",
        "why": "Separates genuinely sharp passers from QBs padding completion % with easy 2-yard checkdowns.",
        "example": "+4.5% CPOE means the QB completes 4.5% more passes than an average NFL QB throwing the exact same passes.",
    },
    {
        "term": "WR Separation & YAC Over Expected (Next Gen Stats)",
        "category": "Player Props & Next Gen",
        "plain": "Average yards of space a receiver creates from defenders at the catch point, plus extra yards gained after the catch.",
        "why": "Receivers consistently getting open (high separation) or breaking tackles (+YAC) keep producing even against tougher defenses.",
        "example": "3.4 yards of average separation signals a route runner constantly winning his matchups.",
    },
    {
        "term": "RYOE (Rush Yards Over Expected — Next Gen Stats)",
        "category": "Player Props & Next Gen",
        "plain": "How many extra rushing yards per carry a running back creates beyond what his offensive line's blocking gave him.",
        "why": "Identifies explosive RBs creating yards on their own versus RBs purely benefiting from wide-open holes.",
        "example": "+0.9 RYOE/att means the RB earns nearly a full extra yard per carry above what blocking alone expected.",
    },
    {
        "term": "Snap Count Trends",
        "category": "Player Props & Next Gen",
        "plain": "Compares a player's recent percentage of offensive snaps played against their earlier-season workload.",
        "why": "Spots breakout players gaining playing time (or veterans losing snaps) before sportsbooks fully adjust their lines.",
        "example": "Jumping from 48% snaps to 78% snaps over the last 3 weeks triggers a positive usage boost.",
    },
    {
        "term": "xYds / xTDs (Expected Yards & Touchdowns — ff_opp)",
        "category": "Player Props & Next Gen",
        "plain": "Estimates how many yards and TDs a player SHOULD have scored based on their target depth, air yards, and red-zone touches.",
        "why": "Finds 'Buy-Low' players getting elite opportunity who just haven't cashed in yet—and flags 'Sell-High' players running unsustainably hot.",
        "example": "A WR with 5.2 expected TDs but only 2 actual TDs is a classic positive-regression Buy-Low candidate.",
    },
    {
        "term": "1st Drive Props (Opening Drive)",
        "category": "Player Props & Next Gen",
        "plain": "Props covering ONLY the offense's scripted opening possession of the game (team score, 1+ catch, or QB opening-drive yards).",
        "why": "Coaches script their first 10–15 plays specifically to attack opponent weaknesses, creating sharp, repeatable early-game tendencies.",
        "example": "WR1 1+ Catch on 1st Drive (64%) tracks how often the team targets their top playmaker on the opening script.",
    },
    {
        "term": "Anytime TD (ATD) & 2+ TDs",
        "category": "Player Props & Next Gen",
        "plain": "Betting a player scores at least 1 touchdown (ATD) or at least 2 touchdowns (2+ TD) rushing or receiving.",
        "why": "Calculated using a Poisson probability curve built from red-zone share, expected TDs, and projected team points.",
        "example": "A projected 0.65 TDs translates to a ~48% Anytime TD probability and ~14% chance of 2+ TDs.",
    },

    # --- WEATHER, REFS & ROSTERS ---
    {
        "term": "Live Stadium Weather (Colten Wx)",
        "category": "Weather, Refs & Rosters",
        "plain": "Real hourly kickoff forecasts pulled for every outdoor stadium (temperature, wind speed, rain, snow, and storms).",
        "why": "Wind over 10 mph, rain/snow, and cold under 42°F lower scoring totals, drag down passing props, and slightly favor running backs.",
        "example": "💨 Windy • 34°F • 18 mph • Colten Wx: -3.2 pts lowers the game total and trims QB/WR passing projections.",
    },
    {
        "term": "Referee Crew Tendencies",
        "category": "Weather, Refs & Rosters",
        "plain": "Tracks the assigned head referee's 2026 penalty flags per game and Defensive Pass Interference (DPI) rate.",
        "why": "Flag-heavy crews extend drives and add scoring/passing volume; 'let them play' crews keep the clock moving and lean toward Unders.",
        "example": "A crew averaging 16.5 flags/game bumps the projected total slightly upward compared to a 12-flag crew.",
    },
    {
        "term": "Active Roster / Injury / QB1 Lock",
        "category": "Weather, Refs & Rosters",
        "plain": "Automatically removes Out/Doubtful/IR players and locks each team's current Depth Chart QB1.",
        "why": "Keeps injured or benched players out of your props and parlays—and you can manually tap '✕ Hide' on any questionable player you don't trust.",
        "example": "If a starting QB is ruled Out, the model automatically elevates the active Depth Chart starter.",
    },

    # --- APP FEATURES & BADGES ---
    {
        "term": "Parlay Tiers (🛡️ Conservative • ⚖️ Middle • 🚀 Juiced)",
        "category": "App Features & Badges",
        "plain": "Three auto-built parlay styles sorted by risk and payout range.",
        "why": "🛡️ Conservative (+100 to +300) focuses on safest hit rates; ⚖️ Middle (+301 to +1,000) balances upside & EV; 🚀 Juiced (+1,000+) builds longshot lottos.",
        "example": "Tap 'Load into Bet Slip' on any parlay, or expand '🎚️ Tune Prop Lines' inside the card to match DraftKings.",
    },
    {
        "term": "🧪 Lab (Weight Tuner & Health Check)",
        "category": "App Features & Badges",
        "plain": "Your control room to test custom parameter weights, run the 2026 Backtest, and verify every live data feed.",
        "why": "Let you see live green/yellow status on all 18 data feeds and test how turning Weather, Trenches, or Refs up/down changes results.",
        "example": "Hit 'Reset to Colten Defaults' anytime to snap every slider back to 1.00x.",
    },
    {
        "term": "🔄 Refresh Button (Top Week Bar)",
        "category": "App Features & Badges",
        "plain": "Clears cached weather, referee assignments, and live ESPN/DraftKings game lines to pull fresh updates.",
        "why": "Tap once on Sunday morning right before kickoff to grab final weather forecasts and line moves.",
        "example": "Useful if wind forecasts shift or a late injury moves a spread.",
    },
]


# ==============================================================================
# 2. INTERACTIVE ODDS & EDGE DECODER HELPER MATH
# ==============================================================================
def _decoder_metrics(model_pct: float, book_odds: int) -> dict:
    p = max(0.01, min(0.99, float(model_pct) / 100.0))
    if book_odds < 0:
        imp = (-book_odds) / (-book_odds + 100.0)
        dec = 1.0 + (100.0 / (-book_odds))
    else:
        imp = 100.0 / (book_odds + 100.0)
        dec = 1.0 + (book_odds / 100.0)

    edge_pct = (p - imp) * 100.0
    ev_pct = (p * dec - 1.0) * 100.0
    fair_odds = -int(round(100.0 * p / (1.0 - p))) if p >= 0.5 else int(round(100.0 * (1.0 - p) / p))
    fair_str = f"+{fair_odds}" if fair_odds > 0 else str(fair_odds)
    book_str = f"+{book_odds}" if book_odds > 0 else str(book_odds)

    return {
        "imp_pct": imp * 100.0,
        "edge_pct": edge_pct,
        "ev_pct": ev_pct,
        "fair_str": fair_str,
        "book_str": book_str,
    }


def render_edge_decoder(key_prefix: str = "guide"):
    """Interactive plain-English calculator showing Model % vs Sportsbook Odds."""
    st.markdown(
        """
        <div class="sb-card" style="padding:14px 16px; border:1px solid #1E3A5F; background:linear-gradient(135deg, #0F172A 0%, #111C2D 100%);">
            <div style="font-weight:800; color:#F8FAFC; font-size:1.02rem;">🧮 Interactive Odds & Edge Decoder</div>
            <div style="font-size:0.83rem; color:#94A3B8; margin-top:3px;">
                Drag the two sliders below to see exactly what <b>Model %</b>, <b>Edge %</b>, <b>+EV</b>, and <b>Fair Odds</b> mean in plain English.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    odds_choices = [
        -300, -250, -220, -200, -180, -165, -150, -140, -135, -130,
        -125, -120, -115, -110, -105, 100, 105, 110, 115, 120, 125,
        130, 140, 150, 165, 180, 200, 250, 300, 400,
    ]
    c1, c2 = st.columns(2)
    with c1:
        m_pct = st.slider(
            "1️⃣ Colten Model Win / Hit %",
            min_value=20,
            max_value=85,
            value=60,
            step=1,
            format="%d%%",
            key=f"{key_prefix}_dec_prob",
        )
    with c2:
        b_odds = st.select_slider(
            "2️⃣ Sportsbook Odds (DraftKings / FanDuel)",
            options=odds_choices,
            value=-115,
            format_func=lambda x: f"+{x}" if x > 0 else str(x),
            key=f"{key_prefix}_dec_odds",
        )

    res = _decoder_metrics(m_pct, b_odds)
    edge_c = "#00E676" if res["edge_pct"] >= 3.0 else ("#38BDF8" if res["edge_pct"] > 0 else "#F87171")
    ev_c = "#00E676" if res["ev_pct"] >= 5.0 else ("#38BDF8" if res["ev_pct"] > 0 else "#F87171")

    st.markdown(
        f"""
        <div style="display:grid; grid-template-columns:repeat(2, 1fr); gap:8px; margin:6px 0 10px 0;">
            <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                <div style="font-size:0.74rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Book Break-Even %</div>
                <div class="score-font" style="font-size:1.25rem; font-weight:800; color:#E2E8F0; margin-top:2px;">{res['imp_pct']:.1f}%</div>
                <div style="font-size:0.73rem; color:#64748B;">What {res['book_str']} requires to break even</div>
            </div>
            <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                <div style="font-size:0.74rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Your Edge vs. Book</div>
                <div class="score-font" style="font-size:1.25rem; font-weight:800; color:{edge_c}; margin-top:2px;">{res['edge_pct']:+.1f}%</div>
                <div style="font-size:0.73rem; color:#64748B;">Model ({m_pct}%) minus Book ({res['imp_pct']:.1f}%)</div>
            </div>
            <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                <div style="font-size:0.74rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Expected Profit (EV)</div>
                <div class="score-font" style="font-size:1.25rem; font-weight:800; color:{ev_c}; margin-top:2px;">{res['ev_pct']:+.1f}%</div>
                <div style="font-size:0.73rem; color:#64748B;">Avg long-term ROI per $100 risked</div>
            </div>
            <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                <div style="font-size:0.74rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Colten Fair Odds</div>
                <div class="score-font" style="font-size:1.25rem; font-weight:800; color:#FACC15; margin-top:2px;">{res['fair_str']}</div>
                <div style="font-size:0.73rem; color:#64748B;">True no-fee price for a {m_pct}% pick</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if res["edge_pct"] >= 5.0:
        st.success(
            f"**🔥 Strong Value Bet:** DraftKings/FanDuel ({res['book_str']}) prices this like a **{res['imp_pct']:.1f}%** chance, "
            f"but The Colten Model gives it **{m_pct}%** — a **+{res['edge_pct']:.1f}% edge** (Fair Price: **{res['fair_str']}**)."
        )
    elif res["edge_pct"] > 0.5:
        st.info(
            f"**✅ Slight Edge (+{res['edge_pct']:.1f}%):** Model (**{m_pct}%**) beats the sportsbook's **{res['imp_pct']:.1f}%** break-even rate. "
            f"Good value, especially if you find an even better line."
        )
    elif res["edge_pct"] >= -1.0:
        st.warning(
            f"**⚖️ Fairly Priced ({res['edge_pct']:+.1f}%):** The model (**{m_pct}%**) and sportsbook (**{res['imp_pct']:.1f}%**) basically agree. No clear edge here."
        )
    else:
        st.error(
            f"**🚫 Overpriced ({res['edge_pct']:+.1f}%):** You'd need to win **{res['imp_pct']:.1f}%** of the time to break even at **{res['book_str']}**, "
            f"but the model only sees a **{m_pct}%** chance. Pass or look at the other side."
        )


# ==============================================================================
# 3. WELCOME HOME PAGE & 5-STEP INTERACTIVE WALKTHROUGH
# ==============================================================================
def render_welcome_home(on_enter_app, on_open_guide):
    if "tour_step" not in st.session_state:
        st.session_state.tour_step = 0

    step = int(st.session_state.tour_step)
    total_steps = 5

    def set_step(s: int):
        st.session_state.tour_step = max(0, min(total_steps - 1, s))

    # Hero Welcome Banner
    st.markdown(
        """
        <div style="
            background: linear-gradient(135deg, #064E3B 0%, #0F172A 60%, #1E293B 100%);
            border: 1px solid #10B981;
            border-radius: 16px;
            padding: 20px 18px;
            margin-bottom: 12px;
            text-align: center;
        ">
            <div style="display:inline-block; background:rgba(16,185,129,0.18); color:#34D399; border:1px solid rgba(52,211,153,0.4); border-radius:999px; padding:3px 12px; font-size:0.74rem; font-weight:800; letter-spacing:0.06em; text-transform:uppercase;">
                2026 NFL Analytics & Betting Engine
            </div>
            <h1 style="margin:10px 0 6px 0; font-size:1.75rem; font-weight:900; color:#F8FAFC; letter-spacing:-0.02em;">
                🏈 Welcome to The Colten Model
            </h1>
            <p style="margin:0 auto; max-width:560px; font-size:0.90rem; color:#CBD5E1; line-height:1.45;">
                Built to turn 15+ live NFL data feeds—efficiency, trenches, live stadium weather, referees, injuries, and Next Gen Stats—into clear win probabilities and sportsbook edges anyone can understand.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Quick Action Buttons (Never traps returning users)
    qa1, qa2 = st.columns(2)
    with qa1:
        st.button(
            "🚀 Jump Straight to Games",
            key="wel_skip_games",
            type="primary",
            use_container_width=True,
            on_click=on_enter_app,
        )
    with qa2:
        st.button(
            "📖 Full Dictionary & Guide",
            key="wel_open_guide",
            type="secondary",
            use_container_width=True,
            on_click=on_open_guide,
        )

    st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)

    # Interactive Step Selector & Progress Bar
    step_names = [
        "1. Big Picture",
        "2. Percentages",
        "3. Edge vs. Book",
        "4. DK/FD & Parlays",
        "5. App Map",
    ]
    st.progress((step + 1) / total_steps, text=f"Interactive Walkthrough • Step {step + 1} of {total_steps}: {step_names[step]}")

    p_cols = st.columns(5)
    for idx, short_lbl in enumerate(["1", "2", "3", "4", "5"]):
        with p_cols[idx]:
            st.button(
                f"{'● ' if idx == step else ''}{short_lbl}",
                key=f"tour_dot_{idx}",
                type="primary" if idx == step else "secondary",
                use_container_width=True,
                on_click=set_step,
                args=(idx,),
            )

    # --- STEP CONTENT CARDS ---
    if step == 0:
        st.markdown(
            """
            <div class="sb-card" style="padding:18px; border:1px solid #334155;">
                <div style="font-size:0.78rem; color:#34D399; font-weight:800; text-transform:uppercase;">Step 1 of 5 • How The Model Thinks</div>
                <h3 style="margin:4px 0 10px 0; color:#F8FAFC;">What Is The Colten Model?</h3>
                <p style="color:#CBD5E1; font-size:0.90rem; line-height:1.5;">
                    Instead of guessing based on win-loss records or last week's highlights, the model grades every NFL team and player from the ground up using <b>real play-by-play data</b>, then adjusts for this week's exact conditions:
                </p>
                <div style="display:grid; grid-template-columns:repeat(2, 1fr); gap:8px; margin-top:10px;">
                    <div style="background:#0B1220; border:1px solid #1E293B; border-radius:10px; padding:10px;">
                        <div style="font-weight:800; color:#00E676; font-size:0.86rem;">📊 Play-by-Play Efficiency</div>
                        <div style="color:#94A3B8; font-size:0.79rem; margin-top:3px;">Measures how well teams move the ball (EPA & Success Rate), adjusted for opponent strength and garbage time removed.</div>
                    </div>
                    <div style="background:#0B1220; border:1px solid #1E293B; border-radius:10px; padding:10px;">
                        <div style="font-weight:800; color:#38BDF8; font-size:0.86rem;">🌦️ Live Weather & Refs</div>
                        <div style="color:#94A3B8; font-size:0.79rem; margin-top:3px;">Pulls real hourly kickoff wind, rain, snow, and cold forecasts plus each assigned referee crew's flag rate.</div>
                    </div>
                    <div style="background:#0B1220; border:1px solid #1E293B; border-radius:10px; padding:10px;">
                        <div style="font-weight:800; color:#FACC15; font-size:0.86rem;">⚔️ Trenches & Fatigue</div>
                        <div style="color:#94A3B8; font-size:0.79rem; margin-top:3px;">Grades OL pass protection vs. DL pressure, short-week fatigue, turnover luck regression, and special teams.</div>
                    </div>
                    <div style="background:#0B1220; border:1px solid #1E293B; border-radius:10px; padding:10px;">
                        <div style="font-weight:800; color:#C084FC; font-size:0.86rem;">🎯 Live Rosters & Next Gen</div>
                        <div style="color:#94A3B8; font-size:0.79rem; margin-top:3px;">Removes injured players automatically and blends snap trends, WR separation, QB accuracy, and expected yards.</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    elif step == 1:
        st.markdown(
            """
            <div class="sb-card" style="padding:18px; border:1px solid #334155;">
                <div style="font-size:0.78rem; color:#38BDF8; font-weight:800; text-transform:uppercase;">Step 2 of 5 • Reading The Numbers</div>
                <h3 style="margin:4px 0 10px 0; color:#F8FAFC;">What Do All Those Percentages Mean?</h3>
                <p style="color:#CBD5E1; font-size:0.90rem; line-height:1.5;">
                    Every bet button in the app shows a percentage in parentheses—like <b>Over 64.5 Rec Yds -115 (62%)</b>. Here is how to read it in 5 seconds:
                </p>
                <div style="background:#0B1220; border:1px solid #1E3A5F; border-radius:12px; padding:12px 14px; margin:10px 0;">
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                        <span style="background:#064E3B; color:#34D399; padding:5px 10px; border-radius:8px; font-weight:800; font-size:0.86rem;">
                            Over 64.5 Yds • -115 • (62%)
                        </span>
                        <span style="color:#94A3B8; font-size:0.80rem;">← Example Button</span>
                    </div>
                    <ul style="color:#CBD5E1; font-size:0.84rem; margin:10px 0 0 0; padding-left:18px; line-height:1.55;">
                        <li><b>64.5 Yds:</b> The target line the player must beat.</li>
                        <li><b>-115:</b> The sportsbook price (risk $115 to win $100). To break even at -115, you only need to win <b>53.5%</b> of the time.</li>
                        <li><b>(62%):</b> <b>The Colten Model's Hit Probability.</b> If we simulated this game 100 times, the model expects this bet to cash <b>62 times</b>.</li>
                    </ul>
                </div>
                <p style="color:#94A3B8; font-size:0.83rem; margin-bottom:0;">
                    💡 <b>Remember:</b> A 62% pick is <i>strong</i>—not a lock. It will still miss ~38% of the time, just like a great poker hand. What matters is beating the sportsbook's break-even price.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    elif step == 2:
        st.markdown(
            """
            <div class="sb-card" style="padding:18px; border:1px solid #334155;">
                <div style="font-size:0.78rem; color:#00E676; font-weight:800; text-transform:uppercase;">Step 3 of 5 • Beating The Sportsbook</div>
                <h3 style="margin:4px 0 10px 0; color:#F8FAFC;">What Does "+% Edge" Over the Book Mean?</h3>
                <p style="color:#CBD5E1; font-size:0.90rem; line-height:1.5;">
                    Sportsbooks build a fee (<b>vig</b>) into every line. Your <b>Edge %</b> simply compares what <b>The Colten Model</b> expects against what <b>DraftKings/FanDuel</b> requires to break even:
                </p>
                <div style="background:#0B1220; border:1px solid #065F46; border-radius:12px; padding:12px 14px; margin:10px 0; text-align:center;">
                    <div style="font-size:0.92rem; font-weight:800; color:#F8FAFC;">
                        Model Hit % <span style="color:#94A3B8;">−</span> Sportsbook Break-Even % <span style="color:#94A3B8;">=</span> <span style="color:#00E676;">Your Edge %</span>
                    </div>
                    <div style="font-size:0.83rem; color:#CBD5E1; margin-top:6px;">
                        Example: <b>62.0%</b> (Model) − <b>53.5%</b> (-115 Book) = <b style="color:#00E676;">+8.5% Edge</b>
                    </div>
                </div>
                <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:6px; margin-top:8px; text-align:center;">
                    <div style="background:rgba(0,230,118,0.12); border:1px solid rgba(0,230,118,0.35); border-radius:8px; padding:8px 6px;">
                        <div style="font-weight:800; color:#00E676; font-size:0.82rem;">+5% or Higher</div>
                        <div style="color:#CBD5E1; font-size:0.74rem; margin-top:2px;">🔥 Strong Value</div>
                    </div>
                    <div style="background:rgba(56,189,248,0.12); border:1px solid rgba(56,189,248,0.35); border-radius:8px; padding:8px 6px;">
                        <div style="font-weight:800; color:#38BDF8; font-size:0.82rem;">+1% to +4.9%</div>
                        <div style="color:#CBD5E1; font-size:0.74rem; margin-top:2px;">✅ Solid Lean</div>
                    </div>
                    <div style="background:rgba(248,113,113,0.12); border:1px solid rgba(248,113,113,0.35); border-radius:8px; padding:8px 6px;">
                        <div style="font-weight:800; color:#F87171; font-size:0.82rem;">0% or Negative</div>
                        <div style="color:#CBD5E1; font-size:0.74rem; margin-top:2px;">🚫 Overpriced</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    elif step == 3:
        st.markdown(
            """
            <div class="sb-card" style="padding:18px; border:1px solid #334155;">
                <div style="font-size:0.78rem; color:#FACC15; font-weight:800; text-transform:uppercase;">Step 4 of 5 • Placing Real Bets</div>
                <h3 style="margin:4px 0 10px 0; color:#F8FAFC;">Match DraftKings / FanDuel Lines in 3 Seconds</h3>
                <p style="color:#CBD5E1; font-size:0.90rem; line-height:1.5;">
                    Game spreads and totals sync automatically from live ESPN/DraftKings feeds. For <b>Player Props</b>, sportsbook lines move constantly—so every prop card and auto-parlay includes a live slider:
                </p>
                <ol style="color:#CBD5E1; font-size:0.86rem; line-height:1.65; padding-left:20px; margin:8px 0;">
                    <li><b>Open DraftKings or FanDuel</b> side-by-side with The Colten Model.</li>
                    <li><b>Slide the 🎚️ Match DK/FD Line slider</b> on any player prop (or inside an Auto-Parlay) to match the exact number on your sportsbook.</li>
                    <li><b>Watch everything update live:</b> The model recalculates the true Over/Under %, shifts the Last-5 bar chart, updates your Bet Slip, and re-optimizes Auto-Parlays.</li>
                    <li><b>Check your 🎫 Bet Slip:</b> It automatically flags correlated Same-Game Parlay legs and calculates a safe <b>Quarter-Kelly</b> dollar stake for your bankroll.</li>
                </ol>
            </div>
            """,
            unsafe_allow_html=True,
        )

    else:
        st.markdown(
            """
            <div class="sb-card" style="padding:18px; border:1px solid #334155;">
                <div style="font-size:0.78rem; color:#C084FC; font-weight:800; text-transform:uppercase;">Step 5 of 5 • Quick Navigation Map</div>
                <h3 style="margin:4px 0 10px 0; color:#F8FAFC;">You're Ready to Roll!</h3>
                <div style="display:grid; grid-template-columns:1fr; gap:7px; margin-top:8px;">
                    <div style="background:#0B1220; border-radius:9px; padding:9px 12px; border-left:3px solid #00E676;">
                        <b style="color:#F8FAFC;">🏈 Games:</b> <span style="color:#CBD5E1; font-size:0.84rem;">Projected scores, live weather, spreads, totals, moneylines & Game Center deep dives.</span>
                    </div>
                    <div style="background:#0B1220; border-radius:9px; padding:9px 12px; border-left:3px solid #38BDF8;">
                        <b style="color:#F8FAFC;">🎯 Props:</b> <span style="color:#CBD5E1; font-size:0.84rem;">Player projections, Last-5 hit charts, TDs, 1st-Drive props & live DK/FD line sliders.</span>
                    </div>
                    <div style="background:#0B1220; border-radius:9px; padding:9px 12px; border-left:3px solid #FACC15;">
                        <b style="color:#F8FAFC;">⚡ Parlays:</b> <span style="color:#CBD5E1; font-size:0.84rem;">Auto-built Conservative, Middle Ground & Juiced parlays (Full Week, Single Game, or Single Team).</span>
                    </div>
                    <div style="background:#0B1220; border-radius:9px; padding:9px 12px; border-left:3px solid #C084FC;">
                        <b style="color:#F8FAFC;">🎫 Bet Slip:</b> <span style="color:#CBD5E1; font-size:0.84rem;">Your custom ticket, SGP correlation warnings, true combined hit %, and Quarter-Kelly bet sizing.</span>
                    </div>
                    <div style="background:#0B1220; border-radius:9px; padding:9px 12px; border-left:3px solid #94A3B8;">
                        <b style="color:#F8FAFC;">🧪 Lab & 📖 Dictionary:</b> <span style="color:#CBD5E1; font-size:0.84rem;">Tune model weights, inspect the 2026 Backtest, check live feed health, or look up any term anytime.</span>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Bottom Walkthrough Navigation Row
    nav1, nav2 = st.columns(2)
    with nav1:
        st.button(
            "◀ Previous Step",
            key="tour_prev_btn",
            use_container_width=True,
            disabled=(step == 0),
            on_click=set_step,
            args=(step - 1,),
        )
    with nav2:
        if step < total_steps - 1:
            st.button(
                "Next Step ▶",
                key="tour_next_btn",
                type="primary",
                use_container_width=True,
                on_click=set_step,
                args=(step + 1,),
            )
        else:
            st.button(
                "🚀 Launch The Colten Model",
                key="tour_finish_btn",
                type="primary",
                use_container_width=True,
                on_click=on_enter_app,
            )


# ==============================================================================
# 4. FULL SEARCHABLE DICTIONARY & FIELD GUIDE PAGE
# ==============================================================================
def render_field_guide(on_back_to_games, on_start_tour):
    st.markdown("### 📖 Field Guide & Plain-English Dictionary")
    st.caption("Everything in The Colten Model translated into plain English—no sports-betting or analytics jargon required.")

    top1, top2 = st.columns(2)
    with top1:
        st.button("◀ Back to Live Games", key="guide_back_btn", type="primary", use_container_width=True, on_click=on_back_to_games)
    with top2:
        st.button("🏠 Replay 5-Step Tour", key="guide_tour_btn", type="secondary", use_container_width=True, on_click=on_start_tour)

    st.divider()

    # 1. Interactive Odds & Edge Decoder
    render_edge_decoder("guide")

    st.divider()

    # 2. 10-Second Card Cheat Sheet
    with st.expander("👀 How to Read Any Game or Player Prop Card (10-Second Cheat Sheet)", expanded=False):
        st.markdown(
            """
            * **Projected Score / Projected Stat:** What the model predicts on average after factoring in matchup, weather, trenches, and refs.
            * **Percentage inside a button — e.g., `(61%)`:** The model's estimated chance that exact pick wins.
            * **Matchup Adj (`+6.5%` / `-4.2%`):** How much *this week's* opponent, weather, and trends boosted or lowered a player's baseline stats.
            * **Last 4 Avg & Last 5 Bar Chart:** Recent form compared directly to the active line (green bars cleared the line; red bars missed).
            * **Line (`DK/FD` in yellow):** Means you moved the slider to match your sportsbook—every Hit % and Auto-Parlay automatically updated to that exact number.
            * **📊 Game Center Deep Dive:** Tap under any game to see the exact point-by-point breakdown (Home Field, Rest, Trenches, Weather, Turnover Luck, Special Teams, Pace, and Referee Crew).
            """
        )

    # 3. Searchable & Filterable A–Z Dictionary
    st.markdown("#### 🔍 Searchable Model Dictionary")
    query = st.text_input(
        "Search any term, acronym, or badge",
        placeholder="Type EPA, Edge, EV, CPOE, RYOE, Kelly, SGP, Weather, Ref...",
        key="glossary_search_q",
        label_visibility="collapsed",
    ).strip().lower()

    categories = [
        "All",
        "Betting & Odds",
        "Team & Game Stats",
        "Player Props & Next Gen",
        "Weather, Refs & Rosters",
        "App Features & Badges",
    ]
    sel_cat = st.pills(
        "Category",
        options=categories,
        default="All",
        selection_mode="single",
        key="glossary_cat_pill",
        label_visibility="collapsed",
    ) or "All"

    filtered = []
    for item in GLOSSARY_ENTRIES:
        if sel_cat != "All" and item["category"] != sel_cat:
            continue
        if query:
            haystack = f"{item['term']} {item['category']} {item['plain']} {item['why']} {item['example']}".lower()
            if query not in haystack:
                continue
        filtered.append(item)

    st.caption(f"Showing **{len(filtered)}** of {len(GLOSSARY_ENTRIES)} terms")

    if not filtered:
        st.info("No matching terms found. Try searching a shorter keyword like `EPA`, `Edge`, `Odds`, or `Weather`.")
    else:
        for item in filtered:
            st.markdown(
                f"""
                <div class="sb-card" style="padding:12px 14px; margin-bottom:8px;">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
                        <div style="font-weight:800; color:#F8FAFC; font-size:0.96rem;">{html.escape(item['term'])}</div>
                        <span style="background:rgba(56,189,248,0.14); color:#38BDF8; border:1px solid rgba(56,189,248,0.3); border-radius:999px; padding:2px 8px; font-size:0.70rem; font-weight:700;">
                            {html.escape(item['category'])}
                        </span>
                    </div>
                    <div style="color:#E2E8F0; font-size:0.86rem; margin-top:6px; line-height:1.45;">
                        <b>In Plain English:</b> {html.escape(item['plain'])}
                    </div>
                    <div style="color:#94A3B8; font-size:0.82rem; margin-top:4px; line-height:1.45;">
                        <b>Why it matters:</b> {html.escape(item['why'])}
                    </div>
                    <div style="background:#0B1220; border-radius:8px; padding:7px 10px; margin-top:7px; font-size:0.79rem; color:#34D399;">
                        <b>Example:</b> {html.escape(item['example'])}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


# ==============================================================================
# 5. ONE-LINE PLAIN-ENGLISH VIEW TIPS (SHOWN AT TOP OF EACH MAIN TAB)
# ==============================================================================
def render_view_tip(view_name: str):
    tips = {
        "🏈 Games": "💡 **Quick Read:** Percentages inside buttons = **Model Win %**. Tap **📊 Game Center** on any game to see why the model likes that side (weather, trenches, refs, rest).",
        "🎯 Props": "💡 **Quick Read:** Slide **🎚️ Match DK/FD Line** to match your sportsbook. Green bars cleared that line in the last 5 games; button % = **Model Hit %**.",
        "⚡ Parlays": "💡 **Quick Read:** Auto-built from the highest-value picks. Expand **🎚️ Tune Prop Lines** under any parlay to match live DraftKings/FanDuel numbers.",
        "🎫 Bet Slip": "💡 **Quick Read:** Shows your true combined Hit %, Fair Odds, Same-Game Correlation warnings, and a recommended **Quarter-Kelly** stake based on your edge.",
        "🧪 Lab": "💡 **Quick Read:** Test how changing weights impacts the 2026 Backtest, and verify all 18 live data feeds at the bottom. Tap **📖 Dictionary** anytime for definitions.",
    }
    msg = tips.get(view_name)
    if msg:
        st.caption(msg)