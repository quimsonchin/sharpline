"""
MoJ Scrapers Package
Contains all MoJ (Mise-o-jeu) web scrapers for different sports
"""

from .fetch_moj_basketball import load_all_basketball_leagues
from .fetch_moj_hockey import load_all_hockey_leagues
from .fetch_moj_soccer import load_all_soccer_leagues
from .fetch_moj_tennis import load_all_tennis_tournaments

__all__ = [
    'load_all_basketball_leagues',
    'load_all_hockey_leagues',
    'load_all_soccer_leagues',
    'load_all_tennis_tournaments',
]

