# sharpline

**Finds positive expected value sports bets by pricing a sportsbook's odds against the sharp market's fair line.**

Sharp books run thin margins and move with professional money, so their odds are the best estimate of the true price. sharpline removes the sharp book's margin to get fair win probabilities, then flags bets at a regular sportsbook that pay more than they should.

<!-- add a dashboard screenshot here: docs/dashboard.png -->

```mermaid
flowchart LR
    A[Sharp book odds API] --> C[Match games] --> D[Calculate EV] --> E[Streamlit dashboard]
    B[Sportsbook scrapers] --> C
```

## The math

Uses implied probability, no-vig (fair) probability and expected value per $100 staked to rank every bet.

**Covers** soccer, basketball (incl. spreads), hockey, tennis and football.

## Quick start

```powershell
pip install -r requirements.txt
setx RAPIDAPI_KEY "your-key"
python run.py                     # scrape + compare every sport
python run.py --sports hockey     # just one sport
python run.py --dashboard         # open the dashboard
```

Built with Python, pandas, Selenium, RapidFuzz and Streamlit. For research only; it doesn't place bets.
