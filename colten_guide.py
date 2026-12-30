import html
import streamlit as st


def _clean_html(raw: str) -> str:
    """Strips blank lines and leading indentation so Streamlit never renders HTML as a code block."""
    return "\n".join(line.strip() for line in str(raw).splitlines() if line.strip())


# ==============================================================================
# 1. COMPLETE PLAIN-ENGLISH DICTIONARY (EVERY TERM, QUANT METRIC & BADGE)
# ==============================================================================
GLOSSARY_ENTRIES = [
    # --- BETTING, PERCENTAGES & ODDS ---
    {
        "term": "Win Chance % (Button Percentage)",
        "category": "Betting & Odds",
        "plain": "How often 4th & Edge expects this pick to win if the game were played 100 times.",
        "why": "A button showing (62%) is NOT a guarantee—it means the model expects the pick to hit 62 times and miss 38 times out of 100.",
        "example": "Over 64.5 Rec Yds (63%) means the receiver clears 64.5 yards about 63 out of 100 times.",
    },
    {
        "term": "Vegas Implied % (Break-Even %)",
        "category": "Betting & Odds",
        "plain": "How often you MUST win at the sportsbook's price just to break even.",
        "why": "Sportsbooks charge a built-in fee (vig). Standard -110 odds require winning 52.4% of the time just to break even, not 50%.",
        "example": "-110 = 52.4% break-even • -115 = 53.5% • -150 = 60.0% • +100 = 50.0% • +150 = 40.0%.",
    },
    {
        "term": "Edge % (Deal vs. Vegas)",
        "category": "Betting & Odds",
        "plain": "The gap between 4th & Edge's Win Chance and the sportsbook's Break-Even %.",
        "why": "This is how you spot a good deal. Positive Edge means 4th & Edge thinks a pick is more likely to hit than what FanDuel or DraftKings is charging.",
        "example": "4th & Edge says 60%, DraftKings -115 implies 53.5% → Your Edge is +6.5% over the sportsbook.",
    },
    {
        "term": "+EV (Expected Value)",
        "category": "Betting & Odds",
        "plain": "Your expected average profit per $100 bet if you placed that exact bet many times.",
        "why": "Even an underdog (+300) is a smart bet if it wins more often than its payout implies. Stacking +EV picks is how sharp bettors win long-term.",
        "example": "+8.5% EV means over a large sample of similar bets, you'd average about $8.50 profit per $100 risked.",
    },
    {
        "term": "Fair Odds (True Price)",
        "category": "Betting & Odds",
        "plain": "The exact odds 4th & Edge thinks a bet SHOULD pay if sportsbooks took zero cut.",
        "why": "Compare Fair Odds directly to FanDuel/DraftKings. If Fair Odds are -140 and the book gives you -110, you're getting a bargain.",
        "example": "A 60% Win Chance equals -150 Fair Odds. Getting that bet at -115 is great value.",
    },
    {
        "term": "Moneyline (ML), Spread (ATS) & Total (O/U)",
        "category": "Betting & Odds",
        "plain": "The three main game bets: who wins (ML), by how many points (Spread), and combined points scored (Over/Under).",
        "why": "Favorites (-3.5) must win by 4+. Underdogs (+3.5) win the bet if they win OR lose by 3 or fewer. Over/Under adds both teams' scores together.",
        "example": "A 24–21 final (45 pts) cashes Over 44.5, and a +3.5 underdog covers even in a 3-point loss.",
    },
    {
        "term": "Match FanDuel / DraftKings Slider",
        "category": "Betting & Odds",
        "plain": "A slider on every player prop so you can match the exact live line on your sportsbook app.",
        "why": "Prop lines shift all week. Dragging the slider immediately recalculates the Win %, updates the Last-5 bar chart, and syncs your Bet Slip and Parlays.",
        "example": "App shows 62.5 Rec Yds, FanDuel shows 66.5 → slide to 66.5 for the true Over/Under %.",
    },
    {
        "term": "Smart Bet Size (Quarter-Kelly)",
        "category": "Betting & Odds",
        "plain": "A math rule that suggests how many dollars of your budget to risk based on how big your Edge is.",
        "why": "Protects your budget from cold Sundays—it bets slightly more on big edges and tells you to pass ($0) when a sportsbook underpays.",
        "example": "With a $250 budget, a +4% edge might suggest $6.50, while a bad-value parlay suggests $0.",
    },

    # --- SIMULATOR & PARLAYS ---
    {
        "term": "1,000-Run True Consensus Sim (🎮 Sim)",
        "category": "Sim & Parlays",
        "plain": "Plays the entire NFL matchup snap-by-snap 1,000 times, then animates the single game that best matches the average of all 1,000 runs.",
        "why": "No sim can predict a fluke fumble, so the 1,000-run probabilities (Win %, Cover %, Over %, Prop Hit %) are the real superpower—the animated field shows the most realistic game script.",
        "example": "If Ja'Marr Chase clears 80 yards in 650 of 1,000 runs, the sim gives him a 65% chance to clear 80+.",
    },
    {
        "term": "Parlay Tiers (Safe • Balanced • Longshot)",
        "category": "Sim & Parlays",
        "plain": "Three auto-built ticket styles grouped by risk and payout size.",
        "why": "🛡️ Safe (+100 to +300) focuses on winning often; ⚖️ Balanced (+301 to +1,000) balances safety and payout; 🚀 Longshot (+1,000+) shoots for a big jackpot.",
        "example": "Inside Safe Picks, choose 'Most Likely to Hit', 'Best Deal vs. Vegas', or 'Players Only' depending on how you like to bet.",
    },
    {
        "term": "SGP Correlation & Gaussian Copula",
        "category": "Sim & Parlays",
        "plain": "Measures whether picks in the same game help each other win (positive) or fight each other (negative).",
        "why": "Basic calculators treat every leg like separate coin flips. In football, if a QB throws for 300 yards, his WR1 is way more likely to smash his yards too. The Copula prices that teamwork accurately.",
        "example": "Positive: Joe Burrow Over Pass Yds + Ja'Marr Chase Over Rec Yds. Negative: Star RB Over Rush Yds + His Team Losing Big.",
    },
    {
        "term": "FanDuel Safe Mode (SGP Rules)",
        "category": "Sim & Parlays",
        "plain": "Automatically avoids pairing stats that FanDuel won't let you combine in the same Same-Game Parlay (like Carries, Completions, Pass Attempts, or INTs).",
        "why": "Saves you from building a great parlay here only to find FanDuel rejects the combo when you try to place it.",
        "example": "Keeps restricted markets isolated to 1 leg per game while leaving Yards, Receptions, and TDs free to stack.",
    },

    # --- QUANT ENGINE & LAB (UNDER THE HOOD) ---
    {
        "term": "Ridge Split Pass / Rush EPA",
        "category": "Lab & Quant Math",
        "plain": "Grades all 32 teams at the same time—separating passing from rushing on offense and defense—while automatically adjusting for opponent strength.",
        "why": "Stops a team that beat up on weak defenses from looking elite, and shows whether a team's strength is through the air or on the ground.",
        "example": "Passing EPA usually predicts future NFL wins better than rushing EPA, so the engine weights passing higher (~72–88%).",
    },
    {
        "term": "Exponential Time-Decay",
        "category": "Lab & Quant Math",
        "plain": "Gives recent games more weight than games played two months ago.",
        "why": "NFL teams evolve all season—rookies break out, schemes click, and injuries pile up. Last week matters more than Week 1.",
        "example": "A team that started 1–3 but has dominated its last 4 games gets properly credited for its current form.",
    },
    {
        "term": "NFL Key Numbers (3, 7, 10, 14)",
        "category": "Lab & Quant Math",
        "plain": "Football scores land on 3, 7, 10, and 14 far more often than 2, 5, or 8 because of field goals and touchdowns.",
        "why": "Instead of using a generic smooth bell curve, 4th & Edge prices point spreads around exact NFL scoring clusters so a -2.5 vs. -3.5 spread is valued accurately.",
        "example": "Moving across the key number 3 is worth way more in win probability than moving from 5 to 6.",
    },
    {
        "term": "Market Shrinkage (Respecting Vegas)",
        "category": "Lab & Quant Math",
        "plain": "Blends 4th & Edge's raw math with the sportsbook's line to filter out blind spots.",
        "why": "Vegas lines absorb millions of dollars of sharp information (including subtle injury news). Blending keeps our model sharp without getting fooled by noise.",
        "example": "At 0.25 shrinkage, the final probability is 75% model math + 25% Vegas consensus.",
    },
    {
        "term": "Log-Loss & Brier Score (Optimizer)",
        "category": "Lab & Quant Math",
        "plain": "Two report-card grades that measure how honest a model's probabilities are on past games (lower is always better).",
        "why": "If a model says a team has a 90% chance to win and they lose, Log-Loss penalizes that overconfidence heavily. A coin flip scores 0.693; sharp Vegas closing lines sit around 0.58–0.60.",
        "example": "Clicking Auto-Optimize in the Lab tests settings on past weeks without peeking ahead to find the lowest Log-Loss.",
    },
    {
        "term": "Calibration Temperature (T)",
        "category": "Lab & Quant Math",
        "plain": "A fine-tuning dial that keeps win probabilities honest—neither too cocky nor too timid.",
        "why": "Values above 1.00 tone down extreme 90% predictions; values below 1.00 sharpen probabilities that are too close to 50/50.",
        "example": "Optimized automatically by the Log-Loss Optimizer so a '70% pick' actually wins right around 70% of the time.",
    },
    {
        "term": "Gamma & Negative Binomial Prop Curves",
        "category": "Lab & Quant Math",
        "plain": "Special 'football-shaped' probability curves built specifically for player yards (Gamma) and catches/TDs (Negative Binomial).",
        "why": "A receiver can't get -40 yards, and catches come in choppy whole numbers with boom-or-bust spikes. These curves fit real NFL player box scores much better than bell curves.",
        "example": "Accurately captures why a deep-threat WR can have 15 yards one week and 130 yards the next.",
    },
    {
        "term": "Vacated Target Redistribution",
        "category": "Lab & Quant Math",
        "plain": "When you hide or rule out an injured receiver, the engine automatically passes their missing targets along to healthy teammates.",
        "why": "If a WR1 sits out, the QB doesn't just throw 10 fewer passes—the WR2 and TE1 immediately get more opportunities.",
        "example": "Hiding a team's WR1 boosts the remaining healthy WRs and TEs on that roster.",
    },

    # --- TEAM, PLAYER & GAME-DAY STATS ---
    {
        "term": "EPA (Expected Points Added) & Success Rate",
        "category": "Team & Player Stats",
        "plain": "EPA measures how much each play actually helps a team score; Success Rate tracks how often plays stay 'on schedule.'",
        "why": "Way smarter than raw yards: a 4-yard run on 3rd-and-3 is huge (+EPA), while a 6-yard gain on 3rd-and-12 barely helps (-EPA).",
        "example": "+0.15 EPA/play is an elite offense; -0.10 EPA/play is a struggling unit.",
    },
    {
        "term": "PROE (Pass Rate Over Expected)",
        "category": "Team & Player Stats",
        "plain": "Measures how often a coach calls pass plays compared to the average NFL team in the exact same down-and-distance situation.",
        "why": "Pass-heavy coaches boost QB and WR volume AND drive play-calling inside the 1,000-run Game Sim.",
        "example": "+5.0% PROE means the coach throws 5% more often than average even when the score is tied.",
    },
    {
        "term": "Garbage-Time Filter",
        "category": "Team & Player Stats",
        "plain": "Ignores meaningless late-game stats when a game is already a blowout.",
        "why": "Stops empty 'prevent defense' yards in a 28-point blowout from making a bad offense look good.",
        "example": "Filters out kneels, spikes, and 4th-quarter plays where the outcome is already decided.",
    },
    {
        "term": "Trenches (O-Line vs. D-Line Pressure)",
        "category": "Team & Player Stats",
        "plain": "Compares how well an offensive line blocks against how often the opposing defensive line pressures the QB.",
        "why": "A shaky offensive line facing an elite pass rush drags down both team scoring and QB passing yards.",
        "example": "High pressure mismatches automatically show up in the Game Center point breakdown.",
    },
    {
        "term": "Turnover Luck Regression",
        "category": "Team & Player Stats",
        "plain": "Dials back teams riding lucky fumble bounces or fluke interception streaks.",
        "why": "Fumble recoveries are nearly 50/50 over time. Teams living off crazy turnover luck usually cool off; unlucky teams bounce back.",
        "example": "A team recovering 85% of loose fumbles gets trimmed slightly toward reality.",
    },
    {
        "term": "Next Gen Stats (CPOE, Separation, RYOE)",
        "category": "Team & Player Stats",
        "plain": "Player-tracking stats: QB accuracy on hard throws (CPOE), how open WRs get (Separation), and extra yards RBs create on their own (RYOE).",
        "why": "Shows true player talent instead of just who benefited from wide-open schemes or easy dump-offs.",
        "example": "A WR averaging 3.4 yards of separation consistently beats coverage even against tough defenses.",
    },
    {
        "term": "Live Stadium Weather, Travel & Altitude",
        "category": "Weather, Refs & Rosters",
        "plain": "Pulls real kickoff wind, rain, snow, and freezing temps for outdoor stadiums—plus cross-country jet lag and Denver's mile-high air.",
        "why": "Heavy wind (10+ mph), rain, snow, and cold lower totals and hurt passing games, while indoor dome teams often dip slightly in freezing outdoor games.",
        "example": "18 mph wind + 34°F lowers the projected total and trims QB/WR passing projections.",
    },
    {
        "term": "Referee Crew Tendencies",
        "category": "Weather, Refs & Rosters",
        "plain": "Tracks the assigned head referee's penalty rate and pass-interference calls.",
        "why": "Flag-heavy crews keep drives alive and push scoring up; 'let them play' crews keep the clock moving.",
        "example": "A high-flag crew nudges the projected total up compared to a low-flag crew.",
    },
    {
        "term": "Walk-Forward Backtest (2026 Report Card)",
        "category": "Lab & Quant Math",
        "plain": "Grades 4th & Edge on past 2026 games using ONLY information available BEFORE kickoff.",
        "why": "Zero cheating with hindsight. Proves whether the model is actually beating Vegas spreads and totals.",
        "example": "Grading Week 10 only uses stats from Weeks 1–9—never Week 10's result.",
    },
]


# ==============================================================================
# 2. INTERACTIVE ODDS & EDGE CALCULATOR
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
    """Interactive plain-English calculator showing Win Chance % vs Sportsbook Odds."""
    st.markdown(
        _clean_html(
            """
            <div class="sb-card" style="padding:14px 16px; border:1px solid #1E3A5F; background:linear-gradient(135deg, #0F172A 0%, #111C2D 100%);">
                <div style="font-weight:800; color:#F8FAFC; font-size:1.02rem;">🧮 Interactive "Is This a Good Deal?" Calculator</div>
                <div style="font-size:0.83rem; color:#94A3B8; margin-top:3px;">
                    Move the two sliders to see if a sportsbook price beats <b>4th &amp; Edge's Win Chance</b>.
                </div>
            </div>
            """
        ),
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
            "1️⃣ 4th & Edge Win Chance (%)",
            min_value=20,
            max_value=85,
            value=60,
            step=1,
            format="%d%%",
            key=f"{key_prefix}_dec_prob",
        )
    with c2:
        b_odds = st.select_slider(
            "2️⃣ Sportsbook Odds (FanDuel / DraftKings)",
            options=odds_choices,
            value=-115,
            format_func=lambda x: f"+{x}" if x > 0 else str(x),
            key=f"{key_prefix}_dec_odds",
        )

    res = _decoder_metrics(m_pct, b_odds)
    edge_c = "#00E676" if res["edge_pct"] >= 3.0 else ("#38BDF8" if res["edge_pct"] > 0 else "#F87171")
    ev_c = "#00E676" if res["ev_pct"] >= 5.0 else ("#38BDF8" if res["ev_pct"] > 0 else "#F87171")

    st.markdown(
        _clean_html(
            f"""
            <div style="display:grid; grid-template-columns:repeat(2, 1fr); gap:8px; margin:6px 0 10px 0;">
                <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                    <div style="font-size:0.74rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Book Break-Even %</div>
                    <div class="score-font" style="font-size:1.25rem; font-weight:800; color:#E2E8F0; margin-top:2px;">{res['imp_pct']:.1f}%</div>
                    <div style="font-size:0.73rem; color:#64748B;">Win rate needed to break even at {res['book_str']}</div>
                </div>
                <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                    <div style="font-size:0.74rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Your Edge vs. Book</div>
                    <div class="score-font" style="font-size:1.25rem; font-weight:800; color:{edge_c}; margin-top:2px;">{res['edge_pct']:+.1f}%</div>
                    <div style="font-size:0.73rem; color:#64748B;">Our {m_pct}% minus Book's {res['imp_pct']:.1f}%</div>
                </div>
                <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                    <div style="font-size:0.74rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Expected Profit (+EV)</div>
                    <div class="score-font" style="font-size:1.25rem; font-weight:800; color:{ev_c}; margin-top:2px;">{res['ev_pct']:+.1f}%</div>
                    <div style="font-size:0.73rem; color:#64748B;">Avg long-term return per $100 bet</div>
                </div>
                <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                    <div style="font-size:0.74rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">4th &amp; Edge Fair Odds</div>
                    <div class="score-font" style="font-size:1.25rem; font-weight:800; color:#FACC15; margin-top:2px;">{res['fair_str']}</div>
                    <div style="font-size:0.73rem; color:#64748B;">True fair price for a {m_pct}% chance</div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    if res["edge_pct"] >= 5.0:
        st.success(
            f"**🔥 Great Deal:** The sportsbook ({res['book_str']}) prices this like a **{res['imp_pct']:.1f}%** chance, "
            f"but 4th & Edge gives it **{m_pct}%** — a **+{res['edge_pct']:.1f}% edge** (Fair Price: **{res['fair_str']}**)."
        )
    elif res["edge_pct"] > 0.5:
        st.info(
            f"**✅ Good Value (+{res['edge_pct']:.1f}%):** Our **{m_pct}%** win chance beats the book's **{res['imp_pct']:.1f}%** break-even rate."
        )
    elif res["edge_pct"] >= -1.0:
        st.warning(
            f"**⚖️ Fair Price ({res['edge_pct']:+.1f}%):** 4th & Edge (**{m_pct}%**) and the sportsbook (**{res['imp_pct']:.1f}%**) basically agree."
        )
    else:
        st.error(
            f"**🚫 Pass ({res['edge_pct']:+.1f}%):** You'd need to win **{res['imp_pct']:.1f}%** of the time at **{res['book_str']}**, "
            f"but we only see a **{m_pct}%** chance. Look for a better price."
        )


# ==============================================================================
# 3. ULTRA-SIMPLE KICKOFF WELCOME PAGE (10-YEAR-OLD TEST)
# ==============================================================================
def render_welcome_home(on_enter_app, on_open_guide):
    st.markdown(
        _clean_html(
            """
            <div style="
                background:
                    repeating-linear-gradient(
                        90deg,
                        rgba(16, 85, 48, 0.45) 0px,
                        rgba(16, 85, 48, 0.45) 38px,
                        rgba(10, 62, 35, 0.45) 38px,
                        rgba(10, 62, 35, 0.45) 76px
                    ),
                    linear-gradient(135deg, #06301E 0%, #0B192C 65%, #0F172A 100%);
                border: 1px solid rgba(0, 230, 118, 0.45);
                border-top: 4px solid #00E676;
                border-bottom: 4px solid #FACC15;
                border-radius: 18px;
                padding: 24px 18px;
                margin-bottom: 14px;
                text-align: center;
                box-shadow: 0 12px 30px rgba(0, 0, 0, 0.45);
            ">
                <div style="display:inline-block; background:rgba(0,230,118,0.16); color:#00E676; border:1px solid rgba(0,230,118,0.45); border-radius:999px; padding:4px 13px; font-size:0.74rem; font-weight:900; letter-spacing:0.08em; text-transform:uppercase;">
                    🏈 2026 NFL Smart Picks &amp; Game Simulator
                </div>
                <h1 class="score-font" style="margin:10px 0 6px 0; font-size:2.35rem; font-weight:900; color:#FFFFFF; letter-spacing:0.04em; line-height:1.05;">
                    4TH &amp; EDGE
                </h1>
                <p style="margin:0 auto; max-width:520px; font-size:0.93rem; color:#E2E8F0; line-height:1.45;">
                    We simulate every NFL game <b>1,000 times</b> using real team stats, injuries, and live stadium weather—so you can see who has the real edge before kickoff.
                </p>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    # Big Primary CTA right at the top
    c_go, c_book = st.columns([1.4, 1.0])
    with c_go:
        st.button(
            "🏈 Kickoff — Jump Into Week's Games",
            key="wel_skip_games",
            type="primary",
            use_container_width=True,
            on_click=on_enter_app,
        )
    with c_book:
        st.button(
            "📖 Open Full Playbook",
            key="wel_open_guide",
            type="secondary",
            use_container_width=True,
            on_click=on_open_guide,
        )

    st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)

    # 3 Dead-Simple Visual Steps
    st.markdown(
        _clean_html(
            """
            <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:10px; margin-bottom:12px;">
                <div class="sb-card" style="padding:14px 13px; margin:0; border-top:3px solid #00E676;">
                    <div style="font-size:1.35rem;">🏈</div>
                    <div style="font-weight:900; color:#F8FAFC; font-size:0.94rem; margin-top:4px;">1. Check the Matchup</div>
                    <div style="color:#CBD5E1; font-size:0.80rem; margin-top:4px; line-height:1.4;">
                        See our projected score, live stadium weather, and green badges wherever we think Vegas is off.
                    </div>
                </div>
                <div class="sb-card" style="padding:14px 13px; margin:0; border-top:3px solid #38BDF8;">
                    <div style="font-size:1.35rem;">🎮</div>
                    <div style="font-weight:900; color:#F8FAFC; font-size:0.94rem; margin-top:4px;">2. Watch the Sim</div>
                    <div style="color:#CBD5E1; font-size:0.80rem; margin-top:4px; line-height:1.4;">
                        Tap <b>Sim</b> to play the matchup 1,000 times, watch the animated field, and see player hit rates.
                    </div>
                </div>
                <div class="sb-card" style="padding:14px 13px; margin:0; border-top:3px solid #FACC15;">
                    <div style="font-size:1.35rem;">🎫</div>
                    <div style="font-weight:900; color:#F8FAFC; font-size:0.94rem; margin-top:4px;">3. Build Your Ticket</div>
                    <div style="color:#CBD5E1; font-size:0.80rem; margin-top:4px; line-height:1.4;">
                        Tap any pick or auto-parlay to check if FanDuel or DraftKings is paying you a fair price.
                    </div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    # 10-Second Button Decoder (The only thing a beginner needs to know)
    st.markdown(
        _clean_html(
            """
            <div class="sb-card" style="padding:15px 16px; border:1px solid #24384E; border-left:4px solid #FACC15;">
                <div style="font-weight:900; color:#F8FAFC; font-size:0.96rem;">👀 How to Read Any Pick Button (Takes 10 Seconds)</div>
                <div style="margin:10px 0; display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
                    <span style="background:#064E3B; color:#34D399; border:1px solid #00E676; padding:6px 12px; border-radius:9px; font-weight:900; font-size:0.86rem;">
                        Over 64.5 Rec Yds &nbsp;-115 &nbsp;(62%)
                    </span>
                    <span style="color:#94A3B8; font-size:0.80rem;">← Tap any button like this to add it to your Bet Slip</span>
                </div>
                <div style="color:#CBD5E1; font-size:0.83rem; line-height:1.55;">
                    • <b>64.5 Rec Yds</b> = The number the player needs to beat.<br/>
                    • <b>(62%)</b> = How often 4th &amp; Edge expects it to hit (62 times out of 100 — strong odds, never a 100% guarantee).<br/>
                    • <b>Green Bars on Props</b> = Recent games where that player beat the yellow dotted line.
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    st.caption("Want the deep math, Quant Engine breakdown, or full A–Z dictionary? Tap **📖 Playbook** anytime from the top bar.")


# ==============================================================================
# 4. FULL PLAYBOOK PAGE (PLAIN-ENGLISH GUIDE + UNDER THE HOOD + DICTIONARY)
# ==============================================================================
def render_field_guide(on_back_to_games, on_start_tour):
    st.markdown("### 📖 4th & Edge Playbook")
    st.caption("Everything in the app explained in plain English—from basic buttons all the way down to the Quant Engine inside the Lab.")

    top1, top2 = st.columns(2)
    with top1:
        st.button("◀ Back to Live Games", key="guide_back_btn", type="primary", use_container_width=True, on_click=on_back_to_games)
    with top2:
        st.button("🏠 Back to Kickoff Screen", key="guide_tour_btn", type="secondary", use_container_width=True, on_click=on_start_tour)

    t_start, t_calc, t_quant, t_dict = st.tabs(
        ["🏈 Start Here", "🧮 Odds Calculator", "🧠 Inside the Lab", "🔍 A–Z Dictionary"]
    )

    # ---- TAB 1: PLAIN-ENGLISH START HERE GUIDE ----
    with t_start:
        st.markdown(
            _clean_html(
                """
                <div class="sb-card" style="padding:14px 16px; border-left:4px solid #00E676;">
                    <div style="font-weight:900; color:#00E676; font-size:0.98rem;">🏈 Games Tab — Who Wins &amp; By How Much</div>
                    <div style="color:#CBD5E1; font-size:0.84rem; margin-top:5px; line-height:1.5;">
                        Every game card compares <b>4th &amp; Edge's Win Chance</b> (green bar) against <b>Vegas's Implied Chance</b> (blue bar).
                        When you see a green <b>STRONG EDGE</b> badge, our math thinks Vegas is off by 3+ points. Tap <b>📊 Game Center</b> to see the exact reasons (weather, pass rush, rest, refs).
                    </div>
                </div>
                <div class="sb-card" style="padding:14px 16px; border-left:4px solid #38BDF8;">
                    <div style="font-weight:900; color:#38BDF8; font-size:0.98rem;">🎮 Game Sim Tab — How Accurate Is It?</div>
                    <div style="color:#CBD5E1; font-size:0.84rem; margin-top:5px; line-height:1.5;">
                        No simulator is a crystal ball for exact scores—nobody can predict a freak fumble or tipped interception.
                        Where the Sim shines is <b>probabilities</b>: it plays the matchup out <b>1,000 times</b> using real team pass/rush strengths and play-calling habits, then shows you how often each team wins, covers, or a player hits their props.
                        The animated field you watch is simply the single most realistic "average" game out of those 1,000 runs.
                    </div>
                </div>
                <div class="sb-card" style="padding:14px 16px; border-left:4px solid #FACC15;">
                    <div style="font-weight:900; color:#FACC15; font-size:0.98rem;">🎯 Props Tab — Last-5 Bars &amp; Live Line Sliders</div>
                    <div style="color:#CBD5E1; font-size:0.84rem; margin-top:5px; line-height:1.5;">
                        Green bars = games where the player beat the yellow dotted line. Red bars = games where they fell short.
                        If FanDuel or DraftKings has a slightly different number than our default, drag the <b>🎚️ Match FanDuel/DK Line</b> slider—the dotted line, bar colors, and Win % update on the spot.
                    </div>
                </div>
                <div class="sb-card" style="padding:14px 16px; border-left:4px solid #C084FC;">
                    <div style="font-weight:900; color:#C084FC; font-size:0.98rem;">⚡ Parlays Tab — What Do the 3 Tiers &amp; Tabs Mean?</div>
                    <div style="color:#CBD5E1; font-size:0.84rem; margin-top:5px; line-height:1.5;">
                        • <b>🛡️ Safe Picks (+100 to +300):</b> Built to cash steadily. Choose <i>Most Likely to Hit</i> (highest win %), <i>Best Deal vs. Vegas</i> (best value), or <i>Players Only</i>.<br/>
                        • <b>⚖️ Balanced (+301 to +1,000):</b> Medium risk for 4x–10x payouts. Choose <i>Best All-Around</i>, <i>Weather &amp; Matchups</i>, or <i>Big Play &amp; TDs</i>.<br/>
                        • <b>🚀 Big Payout Longshot (+1,000+):</b> Stacks our best value picks into one high-upside jackpot ticket.<br/>
                        • Don't like one pick in a parlay? Expand <b>🎚️ Adjust Lines or Swap Out a Pick</b> and tap <b>✕ Swap</b> to auto-replace it.
                    </div>
                </div>
                <div class="sb-card" style="padding:14px 16px; border-left:4px solid #94A3B8;">
                    <div style="font-weight:900; color:#F8FAFC; font-size:0.98rem;">🎫 Bet Slip — Checking FanDuel vs. DraftKings</div>
                    <div style="color:#CBD5E1; font-size:0.84rem; margin-top:5px; line-height:1.5;">
                        Type in the odds FanDuel and DraftKings are offering on your ticket. We tell you which book gives the better payout, warn you if two picks in the same game fight each other, and suggest a safe dollar bet size for your budget.
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    # ---- TAB 2: INTERACTIVE ODDS CALCULATOR ----
    with t_calc:
        render_edge_decoder("guide")

    # ---- TAB 3: INSIDE THE LAB (QUANT ENGINE IN PLAIN ENGLISH) ----
    with t_quant:
        st.markdown(
            _clean_html(
                """
                <div class="chalkboard-box">
                    <b>Why does the Lab have "Quant" tools?</b> Just like Wall Street analysts use probability math to spot mispriced stocks, 4th &amp; Edge uses pro-level probability math to spot mispriced NFL lines. You never have to touch the Lab dials—they already run automatically behind the scenes—but here is what each piece does in plain English:
                </div>
                <div class="sb-card" style="padding:13px 15px;">
                    <div style="font-weight:900; color:#00E676; font-size:0.94rem;">1. Grading Teams on Who They Played (Ridge Split EPA + Time-Decay)</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        Raw stats lie when a team beats up on weak opponents. Our engine grades all 32 teams at once—separating passing from rushing on both offense and defense—so every rating automatically adjusts for schedule strength. Recent weeks count more than early-season games, and cross-country travel plus Denver's altitude are baked in.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px;">
                    <div style="font-weight:900; color:#38BDF8; font-size:0.94rem;">2. "Football-Shaped" Math (Key Numbers &amp; Skewed Prop Curves)</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        NFL games land on <b>3, 7, 10, and 14</b> way more often than 2, 5, or 8. Instead of generic bell curves, spreads are priced around those exact NFL key numbers. Player props use specialized curves (Gamma for yards, Negative Binomial for catches/TDs) built for boom-or-bust box scores.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px;">
                    <div style="font-weight:900; color:#FACC15; font-size:0.94rem;">3. Real Football Context (PROE, Game Script, Deep/Short &amp; Injuries)</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        Adjusts every player for how pass-happy their coach is (PROE), whether their team is projected to trail and throw more, whether their deep or short routes match the opposing defense's weakness, and automatically hands an injured teammate's missing targets to healthy WRs and TEs.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px;">
                    <div style="font-weight:900; color:#C084FC; font-size:0.94rem;">4. Linked Same-Game Parlay Pricing (Gaussian Copula)</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        Basic calculators pretend a QB's passing yards and his WR1's receiving yards are unrelated coin flips. Inside the Lab's Copula tab, your Bet Slip legs are linked mathematically so you see the true correlated probability of your Same-Game Parlay.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px;">
                    <div style="font-weight:900; color:#F8FAFC; font-size:0.94rem;">5. Respecting Vegas &amp; Grading Its Own Homework (Log-Loss Optimizer)</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        Sportsbooks absorb millions of dollars of sharp information, so <b>Market Shrinkage</b> blends our math with Vegas lines to filter out noise. The <b>Log-Loss Optimizer</b> acts like an automated pit crew—testing settings across past weeks without peeking ahead to find the sharpest possible probabilities (lower Log-Loss and Brier Score = closer to reality).
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    # ---- TAB 4: SEARCHABLE A-Z DICTIONARY ----
    with t_dict:
        st.markdown("#### 🔍 Searchable A–Z Dictionary")
        query = st.text_input(
            "Search any term, stat, or Lab knob",
            placeholder="Type EPA, Edge, Sim, Copula, Log-Loss, PROE, Kelly, Weather...",
            key="glossary_search_q",
            label_visibility="collapsed",
        ).strip().lower()

        categories = [
            "All",
            "Betting & Odds",
            "Sim & Parlays",
            "Lab & Quant Math",
            "Team & Player Stats",
            "Weather, Refs & Rosters",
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
            st.info("No matching terms found. Try a shorter word like `EPA`, `Sim`, `Edge`, or `Odds`.")
        else:
            for item in filtered:
                st.markdown(
                    _clean_html(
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
                        """
                    ),
                    unsafe_allow_html=True,
                )


# ==============================================================================
# 5. ONE-LINE PLAIN-ENGLISH VIEW TIPS (SHOWN AT TOP OF EACH MAIN TAB)
# ==============================================================================
def render_view_tip(view_name: str):
    tips = {
        "🏈 Games": "💡 **Quick Tip:** Numbers in parentheses like `(62%)` = our estimated win chance. Tap **📊 Game Center** for the breakdown or **🎮 Watch Game Sim** to see it play out.",
        "🎮 Sim": "💡 **Quick Tip:** Plays the matchup **1,000 times** using real pass/rush edges & coaching tendencies, then animates the most realistic average game.",
        "🎯 Props": "💡 **Quick Tip:** Green bars beat the yellow dotted line in the last 5 games. Slide **🎚️ Match FanDuel/DK Line** to match your sportsbook live.",
        "⚡ Parlays": "💡 **Quick Tip:** Pick your risk level (Safe, Balanced, or Longshot). Expand **🎚️ Adjust Lines or Swap Out a Pick** under any ticket to customize it.",
        "🎫 Bet Slip": "💡 **Quick Tip:** Enter FanDuel & DraftKings odds below to see which book pays better and how much of your budget is safe to risk.",
        "🧪 Lab": "💡 **Quick Tip:** Top section = simple 2026 accuracy report card. Heavy math controls are tucked safely inside the **Advanced** drawers below.",
    }
    msg = tips.get(view_name)
    if msg:
        st.caption(msg)