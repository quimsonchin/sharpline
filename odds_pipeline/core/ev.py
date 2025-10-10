# core/ev.py
import math
import pandas as pd

def _safe_inv_odds(o: float) -> float:
    """Return 1/o safely, avoiding division errors."""
    try:
        o = float(o)
        return 0.0 if (not math.isfinite(o) or o <= 0.0) else 1.0 / o
    except Exception:
        return 0.0

def implied_probs_from_odds(odds_dict: dict) -> dict:
    """Step 1: Pinnacle implied probability = 1 / Pinnacle odds"""
    return {k: _safe_inv_odds(v) for k, v in odds_dict.items()}

def total_implied_probability(ip: dict) -> float:
    """Step 2: Total implied probability (sum of all outcomes)."""
    return float(sum(ip.values()))

def no_vig_probs(ip: dict) -> dict:
    """Step 3: No-vig (fair) win % = implied / total implied."""
    tot = total_implied_probability(ip)
    if tot <= 0:
        return {k: 0.0 for k in ip}
    return {k: (v / tot) for k, v in ip.items()}

def amount_won_per_100(odds: float) -> float:
    """Step 4: Amount won per $100 bet = (100 * odds) - 100"""
    try:
        odds = float(odds)
        if not math.isfinite(odds) or odds <= 0:
            return 0.0
        return 100.0 * (odds - 1.0)
    except Exception:
        return 0.0

def ev_per_100(p_win: float, moj_odds: float) -> float:
    """
    Step 5: EV per $100 bet using your Excel formula.
      EV = (p_win * AmountWon) - (p_lose * 100)
          = p_win * (100*(odds - 1)) - (1 - p_win) * 100
    """
    p_win = max(0.0, min(1.0, float(p_win) if math.isfinite(p_win) else 0.0))
    won = amount_won_per_100(moj_odds)
    lost = 100.0
    return p_win * won - (1.0 - p_win) * lost

def ev_rate(p_win: float, moj_odds: float) -> float:
    """Return EV per $1 stake (divide EV_per_100 by 100)."""
    return ev_per_100(p_win, moj_odds) / 100.0
