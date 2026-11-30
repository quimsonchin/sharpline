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

```
implied prob  = 1 / sharp_odds
fair prob     = implied prob / sum of all implied probs   # removes the vig
EV per $100   = fair prob × 100 × (book_odds − 1) − (1 − fair prob) × 100
```

**Example:** the sharp line is 1.90 / 2.00, which is 51.3% / 48.7% once the margin is removed. If the sportsbook pays 2.10 on the underdog, that bet is worth **+$2.31 per $100**.

**Covers** soccer, basketball (incl. spreads), hockey, tennis and football.

## Quick start

```powershell
pip install -r odds_pipeline/requirements.txt
setx RAPIDAPI_KEY "your-key"
cd odds_pipeline
python unified/run_all_pipeline.py
python -m streamlit run unified/dashboard_master.py
```

Built with Python, pandas, Selenium, RapidFuzz and Streamlit. For research only; it doesn't place bets.
