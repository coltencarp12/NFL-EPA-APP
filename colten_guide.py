import html
import streamlit as st


def _clean_html(raw: str) -> str:
    """Strips blank lines and leading indentation so Streamlit never renders HTML as a code block."""
    return "\n".join(line.strip() for line in str(raw).splitlines() if line.strip())


# ==============================================================================
# 1. COMPLETE PLAIN-ENGLISH DICTIONARY (EMOJI-FREE)
# ==============================================================================
GLOSSARY_ENTRIES = [
    {
        "term": "Win Chance % (Button Percentage)",
        "category": "Betting & Odds",
        "plain": "How often 4th & Edge expects this pick to win if the game were played 100 times.",
        "why": "A button showing (62%) is not a guarantee — it means the model expects the pick to hit 62 times and miss 38 times out of 100.",
        "example": "Over 64.5 Rec Yds (63%) means the receiver clears 64.5 yards roughly 63 out of 100 times.",
    },
    {
        "term": "Vegas Implied % (Break-Even %)",
        "category": "Betting & Odds",
        "plain": "How often you must win at the sportsbook's price just to break even.",
        "why": "Sportsbooks charge a built-in fee (vig). Standard -110 odds require winning 52.4% of the time to break even, not 50%.",
        "example": "-110 = 52.4% break-even | -115 = 53.5% | -150 = 60.0% | +100 = 50.0% | +150 = 40.0%.",
    },
    {
        "term": "Edge % (Deal vs. Vegas)",
        "category": "Betting & Odds",
        "plain": "The gap between 4th & Edge's Win Chance and the sportsbook's Break-Even %.",
        "why": "Positive Edge means 4th & Edge thinks a pick is more likely to hit than what your sportsbook is pricing in.",
        "example": "Model says 60%, sportsbook -115 implies 53.5% -> Your Edge is +6.5%.",
    },
    {
        "term": "+EV (Expected Value)",
        "category": "Betting & Odds",
        "plain": "Your expected average profit per $100 bet over a large number of similar bets.",
        "why": "Even an underdog (+300) is a smart play if it wins more often than its payout implies.",
        "example": "+8.5% EV means averaging roughly $8.50 in long-term profit per $100 risked.",
    },
    {
        "term": "Fair Odds (True Price)",
        "category": "Betting & Odds",
        "plain": "The exact odds 4th & Edge thinks a bet should pay with zero sportsbook fee.",
        "why": "If Fair Odds are -140 and your sportsbook gives you -110, you are getting a bargain.",
        "example": "A 60% Win Chance equals -150 Fair Odds.",
    },
    {
        "term": "Moneyline (ML), Spread (ATS) & Total (O/U)",
        "category": "Betting & Odds",
        "plain": "Who wins outright (ML), winning margin handicap (Spread), and combined points by both teams (Over/Under).",
        "why": "Favorites (-3.5) must win by 4+. Underdogs (+3.5) cover if they win OR lose by 3 or fewer.",
        "example": "A 24-21 final (45 pts) cashes Over 44.5 and covers +3.5 for the underdog.",
    },
    {
        "term": "Smart Bet Size (Quarter-Kelly)",
        "category": "Betting & Odds",
        "plain": "A formula suggesting how much of your budget to risk based on how big your Edge is.",
        "why": "Protects your budget on cold Sundays — risks slightly more on big edges and suggests $0 when a book underpays.",
        "example": "On a $250 budget, a +4% edge might suggest $6.50, while a negative-edge ticket suggests $0.",
    },
    {
        "term": "1,000-Game Consensus Sim",
        "category": "Sim & Parlays",
        "plain": "Plays the matchup snap-by-snap 1,000 times, then animates the single game closest to the average of all 1,000 runs.",
        "why": "The 1,000-run probabilities (Win %, Cover %, Prop Hit %) are the real engine; the animated field shows the most realistic average script.",
        "example": "Clearing 80 yards in 650 of 1,000 runs gives a 65% hit rate.",
    },
    {
        "term": "SGP Correlation & Gaussian Copula",
        "category": "Sim & Parlays",
        "plain": "Measures whether picks in the same game help each other win (positive) or fight each other (negative).",
        "why": "If a QB throws for 300 yards, his WR1 is much more likely to hit his yards too. The Copula prices that teamwork accurately.",
        "example": "Positive: QB Over Pass Yds + WR1 Over Rec Yds. Negative: RB Over Rush Yds + Team Losing Big.",
    },
    {
        "term": "Ridge Split Pass / Rush EPA",
        "category": "Lab & Quant Math",
        "plain": "Grades all 32 teams at once — separating passing from rushing on offense and defense — adjusted for schedule strength.",
        "why": "Stops a team that beat up on weak defenses from looking elite, and weights passing efficiency appropriately.",
        "example": "Passing EPA predicts future NFL wins more strongly than rushing EPA.",
    },
    {
        "term": "Log-Loss & Brier Score (Auto-Optimizer)",
        "category": "Lab & Quant Math",
        "plain": "Report-card grades measuring how honest a model's probabilities are on past games (lower is better).",
        "why": "A coin flip scores 0.693; sharp closing lines sit around 0.58-0.60. Running the Auto-Optimizer in the Lab dials in the sharpest weights for the current season without peeking ahead.",
        "example": "Tap Lab -> Auto-Optimize Weights -> Apply Optimal Settings to tune the live model.",
    },
    {
        "term": "Market Shrinkage (Anchor)",
        "category": "Lab & Quant Math",
        "plain": "Blends 4th & Edge's raw math with sportsbook lines to filter out blind spots.",
        "why": "Vegas lines absorb huge amounts of sharp injury and matchup info; blending keeps projections grounded.",
        "example": "At 0.25 shrinkage, the final probability blends 75% model math with 25% market consensus.",
    },
    {
        "term": "NFL Key Numbers (3, 7, 10, 14)",
        "category": "Lab & Quant Math",
        "plain": "NFL margins cluster heavily around 3, 7, 10, and 14 because of field goals and touchdowns.",
        "why": "Spreads are priced around exact NFL scoring clusters rather than a generic bell curve.",
        "example": "Crossing the number 3 changes win probability far more than moving from 5 to 6.",
    },
    {
        "term": "PROE (Pass Rate Over Expected)",
        "category": "Team & Player Stats",
        "plain": "How often a coach calls pass plays compared to the NFL average in the same down-and-distance.",
        "why": "Pass-heavy coaches boost QB/WR volume and drive play-calling inside the 1,000-run Game Sim.",
        "example": "+5.0% PROE means the offense throws 5% more often than league average in neutral situations.",
    },
    {
        "term": "Special Teams (ST) & Field Position",
        "category": "Team & Player Stats",
        "plain": "Points gained or lost on kickoffs, punts, returns, and field goals.",
        "why": "Hidden yards from great punting and reliable kickers quietly swing close NFL spreads by 1-2 points.",
        "example": "ST +1.2 means one team's kicking/punting unit adds roughly 1.2 points of spread value.",
    },
    {
        "term": "Trenches (O-Line vs. D-Line Pressure)",
        "category": "Team & Player Stats",
        "plain": "Compares how well an offensive line protects the QB against how often the opposing defensive line generates pressure.",
        "why": "A shaky offensive line facing an elite pass rush lowers scoring and passing projections.",
        "example": "A +1.5 Trench edge means a clear pass-rush or blocking advantage.",
    },
    {
        "term": "Neutral Pace (Tempo)",
        "category": "Team & Player Stats",
        "plain": "How fast teams snap the ball when the score is close.",
        "why": "Two fast-paced offenses run more total plays, pushing the projected Game Total upward.",
        "example": "Pace +0.7 TOT means the combined tempo adds 0.7 points to the projected game total.",
    },
    {
        "term": "Turnover Luck Regression (TO Luck)",
        "category": "Team & Player Stats",
        "plain": "Dials back teams riding lucky fumble bounces or unsustainable interception streaks.",
        "why": "Loose-ball recoveries average roughly 50/50 over time, so lucky teams tend to cool off.",
        "example": "A team recovering 85% of fumbles gets slightly regressed toward league average.",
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
    st.markdown(
        _clean_html(
            """
            <div class="sb-card" style="padding:14px 16px; border:1px solid #1E3A5F; background:linear-gradient(135deg, #0F172A 0%, #111C2D 100%);">
                <div style="font-weight:800; color:#F8FAFC; font-size:1.00rem;">Interactive Value Calculator</div>
                <div style="font-size:0.82rem; color:#94A3B8; margin-top:3px;">
                    Adjust the sliders below to compare <b>4th &amp; Edge Win Chance</b> against your sportsbook's odds.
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
            "4th & Edge Win Chance (%)",
            min_value=20,
            max_value=85,
            value=60,
            step=1,
            format="%d%%",
            key=f"{key_prefix}_dec_prob",
        )
    with c2:
        b_odds = st.select_slider(
            "Your Sportsbook's Odds",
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
                    <div style="font-size:0.72rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Book Break-Even</div>
                    <div class="score-font" style="font-size:1.25rem; font-weight:800; color:#E2E8F0; margin-top:2px;">{res['imp_pct']:.1f}%</div>
                    <div style="font-size:0.72rem; color:#64748B;">Needed to break even at {res['book_str']}</div>
                </div>
                <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                    <div style="font-size:0.72rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Your Edge</div>
                    <div class="score-font" style="font-size:1.25rem; font-weight:800; color:{edge_c}; margin-top:2px;">{res['edge_pct']:+.1f}%</div>
                    <div style="font-size:0.72rem; color:#64748B;">Model ({m_pct}%) minus Book ({res['imp_pct']:.1f}%)</div>
                </div>
                <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                    <div style="font-size:0.72rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Expected Return (EV)</div>
                    <div class="score-font" style="font-size:1.25rem; font-weight:800; color:{ev_c}; margin-top:2px;">{res['ev_pct']:+.1f}%</div>
                    <div style="font-size:0.72rem; color:#64748B;">Avg return per $100 risked</div>
                </div>
                <div class="sb-card" style="padding:10px 12px; margin:0; text-align:center;">
                    <div style="font-size:0.72rem; color:#94A3B8; text-transform:uppercase; font-weight:700;">Fair Odds</div>
                    <div class="score-font" style="font-size:1.25rem; font-weight:800; color:#FACC15; margin-top:2px;">{res['fair_str']}</div>
                    <div style="font-size:0.72rem; color:#64748B;">True fair price for {m_pct}%</div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    if res["edge_pct"] >= 5.0:
        st.success(f"**Strong Value:** Book ({res['book_str']}) implies {res['imp_pct']:.1f}%, while 4th & Edge sees {m_pct}% (+{res['edge_pct']:.1f}% edge).")
    elif res["edge_pct"] > 0.5:
        st.info(f"**Good Value (+{res['edge_pct']:.1f}%):** Model ({m_pct}%) beats the sportsbook's {res['imp_pct']:.1f}% break-even rate.")
    elif res["edge_pct"] >= -1.0:
        st.warning(f"**Fair Price ({res['edge_pct']:+.1f}%):** Model ({m_pct}%) and sportsbook ({res['imp_pct']:.1f}%) basically agree.")
    else:
        st.error(f"**Overpriced ({res['edge_pct']:+.1f}%):** You need {res['imp_pct']:.1f}% to break even at {res['book_str']}, above our {m_pct}% estimate.")


# ==============================================================================
# 3. CLEAN, MINIMAL WELCOME PAGE (ZERO EMOJIS + LAB OPTIMIZER NOTICE)
# ==============================================================================
def render_welcome_home(on_enter_app, on_open_guide, on_open_lab=None):
    st.markdown(
        _clean_html(
            """
            <div style="
                background:
                    repeating-linear-gradient(
                        90deg,
                        rgba(16, 85, 48, 0.42) 0px,
                        rgba(16, 85, 48, 0.42) 36px,
                        rgba(10, 62, 35, 0.42) 36px,
                        rgba(10, 62, 35, 0.42) 72px
                    ),
                    linear-gradient(135deg, #062E1D 0%, #0B192C 62%, #0F172A 100%);
                border: 1px solid rgba(0, 230, 118, 0.45);
                border-top: 4px solid #00E676;
                border-radius: 18px;
                padding: 26px 18px 22px 18px;
                margin-bottom: 14px;
                text-align: center;
                box-shadow: 0 12px 30px rgba(0, 0, 0, 0.45);
            ">
                <div style="display:inline-flex; align-items:center; justify-content:center; width:54px; height:54px; border-radius:14px; background:rgba(0,230,118,0.14); border:2px solid #00E676; margin-bottom:10px;">
                    <svg viewBox="0 0 24 24" width="30" height="30" fill="#00E676">
                        <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm5.61 13.78c-1.15 1.15-2.96 1.72-4.88 1.72-1.26 0-2.55-.25-3.66-.76l-.86.86-1.41-1.41.86-.86c-.51-1.11-.76-2.4-.76-3.66 0-1.92.57-3.73 1.72-4.88C9.77 5.64 11.58 5.07 13.5 5.07c1.26 0 2.55.25 3.66.76l.86-.86 1.41 1.41-.86.86c.51 1.11.76 2.4.76 3.66 0 1.92-.57 3.73-1.72 4.88zM13.5 7.07c-1.25 0-2.47.37-3.32 1.22-.85.85-1.22 2.07-1.22 3.32 0 .79.16 1.6.48 2.29l5.35-5.35c-.69-.32-1.5-.48-2.29-.48zm1.82 6.82l-5.35 5.35c.69.32 1.5.48 2.29.48 1.25 0 2.47-.37 3.32-1.22.85-.85 1.22-2.07 1.22-3.32 0-.79-.16-1.6-.48-2.29z"/>
                    </svg>
                </div>
                <div class="score-font" style="font-size:2.45rem; font-weight:900; color:#FFFFFF; letter-spacing:0.06em; line-height:1.0;">
                    4TH &amp; EDGE
                </div>
                <div style="font-size:0.78rem; font-weight:800; letter-spacing:0.12em; color:#00E676; text-transform:uppercase; margin-top:4px;">
                    2026 NFL Analytics &amp; Game Simulator
                </div>
                <p style="margin:10px auto 0 auto; max-width:440px; font-size:0.90rem; color:#CBD5E1; line-height:1.45;">
                    Pick smarter NFL winners, simulate every matchup 1,000 times, and compare fair odds against your sportsbook.
                </p>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    c_go, c_book = st.columns([1.45, 1.0])
    with c_go:
        st.button(
            "Enter 4th & Edge",
            icon=":material/sports_football:",
            key="wel_skip_games",
            type="primary",
            use_container_width=True,
            on_click=on_enter_app,
        )
    with c_book:
        st.button(
            "Open Playbook",
            icon=":material/menu_book:",
            key="wel_open_guide",
            type="secondary",
            use_container_width=True,
            on_click=on_open_guide,
        )

    st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

    # Compact 3-Step Visual Strip (Minimal text, easy to scan in 5 seconds)
    st.markdown(
        _clean_html(
            """
            <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; margin-bottom:12px;">
                <div class="sb-card" style="padding:12px; margin:0; border-top:3px solid #00E676; text-align:center;">
                    <div style="font-size:0.70rem; font-weight:900; color:#00E676; letter-spacing:0.08em;">STEP 1</div>
                    <div style="font-weight:800; color:#F8FAFC; font-size:0.92rem; margin-top:3px;">Check Games</div>
                    <div style="color:#94A3B8; font-size:0.76rem; margin-top:3px;">Scores, weather &amp; win odds</div>
                </div>
                <div class="sb-card" style="padding:12px; margin:0; border-top:3px solid #38BDF8; text-align:center;">
                    <div style="font-size:0.70rem; font-weight:900; color:#38BDF8; letter-spacing:0.08em;">STEP 2</div>
                    <div style="font-weight:800; color:#F8FAFC; font-size:0.92rem; margin-top:3px;">Watch the Sim</div>
                    <div style="color:#94A3B8; font-size:0.76rem; margin-top:3px;">1,000 simulated games &amp; props</div>
                </div>
                <div class="sb-card" style="padding:12px; margin:0; border-top:3px solid #FACC15; text-align:center;">
                    <div style="font-size:0.70rem; font-weight:900; color:#FACC15; letter-spacing:0.08em;">STEP 3</div>
                    <div style="font-weight:800; color:#F8FAFC; font-size:0.92rem; margin-top:3px;">Build Tickets</div>
                    <div style="color:#94A3B8; font-size:0.76rem; margin-top:3px;">Check fair odds vs. your book</div>
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    # Prominent, Optional Lab Optimizer Recommendation Card
    st.markdown(
        _clean_html(
            """
            <div class="sb-card" style="padding:14px 15px; border:1px solid rgba(56,189,248,0.45); border-left:4px solid #38BDF8; background:linear-gradient(135deg, rgba(14,32,54,0.85) 0%, rgba(15,23,42,0.95) 100%);">
                <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;">
                    <div style="font-weight:900; color:#F8FAFC; font-size:0.94rem;">
                        Recommended First Step: Tune the Engine in the Lab
                    </div>
                    <span style="background:rgba(56,189,248,0.16); color:#38BDF8; border:1px solid rgba(56,189,248,0.45); border-radius:999px; padding:2px 9px; font-size:0.68rem; font-weight:800; letter-spacing:0.04em;">
                        OPTIONAL
                    </span>
                </div>
                <div style="color:#CBD5E1; font-size:0.81rem; margin-top:5px; line-height:1.45;">
                    4th &amp; Edge starts on general baseline weights. Open the <b>Lab</b> tab and run the <b>Auto Log-Loss Optimizer</b> to test the engine against this season's real games and apply the sharpest probabilities across Games, Props, and Sim.
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )

    if on_open_lab is not None:
        st.button(
            "Go to Lab & Auto-Optimize Now",
            icon=":material/science:",
            key="wel_open_lab_btn",
            type="secondary",
            use_container_width=True,
            on_click=on_open_lab,
        )


# ==============================================================================
# 4. FULL PLAYBOOK PAGE (EMOJI-FREE, 4 TABS)
# ==============================================================================
def render_field_guide(on_back_to_games, on_start_tour):
    st.markdown("### 4th & Edge Playbook")
    st.caption("Plain-English explanations for every feature, badge, and Lab setting.")

    top1, top2 = st.columns(2)
    with top1:
        st.button("Back to Games", icon=":material/arrow_back:", key="guide_back_btn", type="primary", use_container_width=True, on_click=on_back_to_games)
    with top2:
        st.button("Welcome Screen", icon=":material/home:", key="guide_tour_btn", type="secondary", use_container_width=True, on_click=on_start_tour)

    t_start, t_calc, t_quant, t_dict = st.tabs([
        ":material/sports_football: Quick Start",
        ":material/calculate: Odds Calculator",
        ":material/science: Inside the Lab",
        ":material/search: Dictionary",
    ])

    with t_start:
        st.markdown(
            _clean_html(
                """
                <div class="sb-card" style="padding:13px 15px; border-left:4px solid #00E676;">
                    <div style="font-weight:900; color:#00E676; font-size:0.95rem;">Games — Chronological Slate &amp; Edges</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        Games appear in the order they kick off. Compare 4th &amp; Edge's green Win Chance bar against Vegas's blue bar, expand any game for lines and matchup factors, or tap <b>Game Center</b> and <b>Watch Game Sim</b> directly.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px; border-left:4px solid #38BDF8;">
                    <div style="font-weight:900; color:#38BDF8; font-size:0.95rem;">Game Sim — How Accurate Is It?</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        No sim predicts fluke bounces or exact final scores. Its real power is playing the matchup <b>1,000 times</b> using real pass/rush edges and coaching tendencies to show true win, spread, and player-prop hit rates.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px; border-left:4px solid #FACC15;">
                    <div style="font-weight:900; color:#FACC15; font-size:0.95rem;">Props &amp; Parlays — Match Any Sportsbook</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        Green bars cleared the yellow line in the last 5 games. Slide or type your sportsbook's exact number to recalculate odds live, and hide or swap out any parlay pick you don't like.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px; border-left:4px solid #C084FC;">
                    <div style="font-weight:900; color:#C084FC; font-size:0.95rem;">Bet Slip — Check Payout Value</div>
                    <div style="color:#CBD5E1; font-size:0.83rem; margin-top:4px; line-height:1.48;">
                        Enter the odds your sportsbook offers to see if the payout beats fair value, check same-game correlations, and get a safe Quarter-Kelly bet size.
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    with t_calc:
        render_edge_decoder("guide")

    with t_quant:
        st.markdown(
            _clean_html(
                """
                <div class="chalkboard-box">
                    <b>Why tune the Lab?</b> Just like Wall Street analysts calibrate probability models against real market history, running the <b>Log-Loss Optimizer</b> in the Lab tests 4th &amp; Edge across past weeks (without peeking ahead) to lock in the sharpest settings for the current season.
                </div>
                <div class="sb-card" style="padding:13px 15px;">
                    <div style="font-weight:900; color:#00E676; font-size:0.93rem;">1. Ridge Split Pass &amp; Rush EPA</div>
                    <div style="color:#CBD5E1; font-size:0.82rem; margin-top:4px; line-height:1.48;">
                        Grades all 32 offenses and defenses simultaneously for passing and rushing, automatically adjusting for schedule strength, recent weeks, travel, and Denver's altitude.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px;">
                    <div style="font-weight:900; color:#38BDF8; font-size:0.93rem;">2. NFL Key Numbers &amp; Skewed Prop Curves</div>
                    <div style="color:#CBD5E1; font-size:0.82rem; margin-top:4px; line-height:1.48;">
                        Prices spreads around real NFL scoring clusters (3, 7, 10, 14) and uses Gamma / Negative Binomial curves built for boom-or-bust player stats.
                    </div>
                </div>
                <div class="sb-card" style="padding:13px 15px;">
                    <div style="font-weight:900; color:#FACC15; font-size:0.93rem;">3. Gaussian Copula SGP Pricing</div>
                    <div style="color:#CBD5E1; font-size:0.82rem; margin-top:4px; line-height:1.48;">
                        Links correlated picks in the same game (like a QB and his top receiver) instead of treating them like unrelated coin flips.
                    </div>
                </div>
                """
            ),
            unsafe_allow_html=True,
        )

    with t_dict:
        st.markdown("#### Searchable Dictionary")
        query = st.text_input(
            "Search any term or stat",
            placeholder="Type EPA, Edge, Sim, ST, Pace, Copula, Log-Loss, PROE...",
            key="glossary_search_q",
            label_visibility="collapsed",
        ).strip().lower()

        categories = ["All", "Betting & Odds", "Sim & Parlays", "Lab & Quant Math", "Team & Player Stats"]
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
            st.info("No matching terms found. Try a shorter keyword like EPA, Sim, Edge, or ST.")
        else:
            for item in filtered:
                st.markdown(
                    _clean_html(
                        f"""
                        <div class="sb-card" style="padding:12px 14px; margin-bottom:8px;">
                            <div style="display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap;">
                                <div style="font-weight:800; color:#F8FAFC; font-size:0.95rem;">{html.escape(item['term'])}</div>
                                <span style="background:rgba(56,189,248,0.14); color:#38BDF8; border:1px solid rgba(56,189,248,0.3); border-radius:999px; padding:2px 8px; font-size:0.69rem; font-weight:700;">
                                    {html.escape(item['category'])}
                                </span>
                            </div>
                            <div style="color:#E2E8F0; font-size:0.85rem; margin-top:5px; line-height:1.45;">
                                <b>Plain English:</b> {html.escape(item['plain'])}
                            </div>
                            <div style="color:#94A3B8; font-size:0.81rem; margin-top:4px; line-height:1.45;">
                                <b>Why it matters:</b> {html.escape(item['why'])}
                            </div>
                            <div style="background:#0B1220; border-radius:8px; padding:7px 10px; margin-top:7px; font-size:0.78rem; color:#34D399;">
                                <b>Example:</b> {html.escape(item['example'])}
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )


# ==============================================================================
# 5. COMPACT CLICKABLE "TIPS" POPOVER BUTTON (REPLACES PERMANENT TEXT)
# ==============================================================================
def render_view_tip(view_name: str):
    tips_map = {
        "🏈 Games": [
            "**Chronological Order:** Games are listed in kickoff order so the next game up is always on top.",
            "**Expand for Lines & Factors:** Tap the dropdown on any matchup to view betting lines and tap any factor tag (Trenches, ST, Pace) to see what it means.",
            "**Whole vs. Decimal Scores:** Use the score toggle above the slate to switch between exact decimals and rounded football scores.",
            "**Button Percentages:** Numbers like (62%) show 4th & Edge's estimated win chance out of 100 runs.",
        ],
        "🎮 Sim": [
            "**Pre-Game Lobby:** Select any matchup first, then tap Kickoff to run all 1,000 simulated games.",
            "**Skip Controls:** Use Event buttons to jump straight between TDs, Field Goals, and Turnovers, or 1 Play to step snap-by-snap.",
            "**Check Every Prop:** Scroll below the field to rank every player by 1,000-sim hit rate and type in your sportsbook's exact line.",
        ],
        "🎯 Props": [
            "**Last-5 Bars:** Green bars beat the yellow dotted line; red bars fell short.",
            "**Match Your Book:** Drag the line slider on any card to match your sportsbook — probabilities and bar colors update immediately.",
            "**Hide Injured Players:** Tap Hide on any player to remove them and automatically redistribute their targets.",
        ],
        "⚡ Parlays": [
            "**Pick Your Risk Tier:** Safe (+100 to +300), Balanced (+301 to +1,000), or Big Payout (+1,000+).",
            "**Swap Any Pick:** Expand Adjust Lines or Swap Out a Pick under any ticket to replace a leg you don't like.",
            "**Same-Game Rules:** Keep Safe Mode toggled on to avoid stat combos sportsbooks won't let you combine.",
        ],
        "🎫 Bet Slip": [
            "**Compare Payouts:** Type in your sportsbook's odds to check whether they are paying above or below fair value.",
            "**Correlation Check:** Watch for positive stacks (picks that help each other) and warnings (picks that fight each other).",
            "**Bet Sizing:** Use the Smart Bet Size calculator to keep single-game risk disciplined.",
        ],
        "🧪 Lab": [
            "**Auto-Optimize:** Open the Quant Engine drawer and run Auto-Optimize Weights to tune the model to this season's real games.",
            "**No Peeking Ahead:** The 2026 Report Card grades every week strictly using data available before kickoff.",
            "**Safe Sandbox:** Any custom slider changes can be reset to standard defaults with one tap.",
        ],
    }
    items = tips_map.get(view_name)
    if not items:
        return
    with st.popover("Tips", icon=":material/lightbulb:"):
        for tip in items:
            st.markdown(f"- {tip}")