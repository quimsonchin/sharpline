# sharpline

**Finds positive expected value sports bets by pricing Mise-o-jeu odds against Pinnacle's no-vig fair line.**

Pinnacle is the sharpest sportsbook, so its odds are the best estimate of the true price. sharpline removes Pinnacle's margin to get fair win probabilities, then flags Mise-o-jeu bets that pay more than they should.

<!-- add a dashboard screenshot here: docs/dashboard.png -->

```mermaid
flowchart LR
    A[Pinnacle API] --> C[Match games] --> D[Calculate EV] --> E[Streamlit dashboard]
    B[Mise-o-jeu scrapers] --> C
```

**Example:** Pinnacle prices a game at 1.90 / 2.00, which is 51.3% / 48.7% once the margin is removed. If Mise-o-jeu pays 2.10 on the underdog, that bet is worth **+$2.31 per $100**.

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
