# sharpline

**Sports odds analytics pipeline that prices bets against the sharpest line in the market to find positive expected value.**

Pinnacle is the sharpest sportsbook in the world: low margins, high limits, and lines that move with professional money. Its odds are the closest thing betting has to a fair price. sharpline pulls Pinnacle's odds, strips out the bookmaker margin to get the true win probability, then scans Mise-o-jeu (Loto-Québec) for bets that pay more than they should.

<!-- add a dashboard screenshot here: save it as docs/dashboard.png, then replace this line with ![Dashboard](docs/dashboard.png) -->

## How it works

```mermaid
flowchart LR
    A[Pinnacle odds API] --> C[Normalize + fuzzy match games]
    B[Mise-o-jeu scrapers<br/>Selenium] --> C
    C --> D[No-vig fair odds<br/>+ EV per $100]
    D --> E[Comparison CSVs]
    E --> F[Streamlit dashboard]
    G[Scheduler] -.reruns every N min.-> A
    G -.-> B
```

1. **Collect:** Pinnacle odds come from its API (via RapidAPI). Mise-o-jeu has no public API, so headless Selenium scrapers pull every league for each sport.
2. **Match:** team names never line up exactly between books (`Montreal Canadiens` vs `MTL Canadiens`), so names are normalized and paired with fuzzy matching. It also handles flipped home/away orders and tennis, which has no home side.
3. **Price:** each matched game is run through the EV model below.
4. **Display:** a Streamlit dashboard ranks opportunities, color-codes them by EV and lets you filter by sport, odds range and match quality.

## The math

Bookmakers build a margin (the "vig") into their odds, so implied probabilities add up to more than 100%. Removing it gives the fair probability:

| Step | Formula |
|---|---|
| Implied probability | `p_implied = 1 / pinnacle_odds` |
| Remove the vig | `p_fair = p_implied / sum(all p_implied)` |
| Profit per $100 | `won = 100 × (moj_odds − 1)` |
| Expected value | `EV = p_fair × won − (1 − p_fair) × 100` |

**Example:** Pinnacle has a game at **1.90 / 2.00**. Implied probabilities are 52.6% + 50.0% = 102.6%, so the no-vig fair probabilities are **51.3% / 48.7%**. If Mise-o-jeu offers **2.10** on the underdog:

`EV = 0.487 × 110 − 0.513 × 100 = +$2.31 per $100 bet`

That's a +2.3% edge, and it would show up highlighted on the dashboard.

## Coverage

| Sport | Markets |
|---|---|
| Soccer | Moneyline (1X2), all leagues |
| Basketball | Moneyline + point spreads |
| Hockey | Moneyline |
| Tennis | Moneyline (ATP / WTA) |
| Football | Moneyline (NFL, CFL, NCAAF) |

## Getting started

Needs Python 3.10+, Google Chrome and a [Pinnacle Odds API key on RapidAPI](https://rapidapi.com/).

```powershell
# install dependencies
pip install -r odds_pipeline/requirements.txt

# save your api key (open a new terminal after)
setx RAPIDAPI_KEY "your-key"

# run the full pipeline, then open the dashboard
cd odds_pipeline
python unified/run_all_pipeline.py
python -m streamlit run unified/dashboard_master.py
```

To keep it refreshing automatically:

```powershell
# rerun the pipeline every 15 minutes
python unified/scheduler.py --interval 15
```

On Windows you can also double-click `odds_pipeline/unified/RUN_PIPELINE_AND_DASHBOARD.bat` to do everything in one go.

## Project structure

```
odds_pipeline/
├── core/
│   ├── fetch_pinnacle.py      # Pinnacle API client
│   ├── moj_scrapers/          # Selenium scrapers, one per sport
│   ├── normalize.py           # team name cleanup
│   ├── matcher.py             # fuzzy game matching
│   └── ev.py                  # no-vig + expected value
├── compare_driver_*.py        # per-sport compare step
├── dashboards/                # per-sport dashboards
├── unified/                   # full pipeline, scheduler, master dashboard
└── sports_data/               # output CSVs
```

## Tech stack

Python · pandas · Selenium · RapidFuzz · Streamlit · REST APIs

## Disclaimer

Built for learning and research into market pricing. It doesn't place bets. Positive EV is a long-run edge, not a guarantee on any single bet. Check each site's terms of use before scraping.
