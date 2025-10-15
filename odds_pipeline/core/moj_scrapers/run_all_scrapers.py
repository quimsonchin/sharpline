"""
Run All MoJ Scrapers at Once

This script runs all MoJ scrapers (soccer, basketball, hockey, tennis) sequentially.
Each scraper will discover available leagues/tournaments and fetch all odds data.
"""

import time
from datetime import datetime

# Import all scraper modules
try:
    from .fetch_moj_soccer import load_all_soccer_leagues
    from .fetch_moj_basketball import load_all_basketball_leagues
    from .fetch_moj_hockey import load_all_hockey_leagues
    from .fetch_moj_tennis import load_all_tennis_tournaments
except ImportError:
    # Fallback for direct script execution
    import sys
    from pathlib import Path
    sys.path.append(str(Path(__file__).resolve().parent))
    
    from fetch_moj_soccer import load_all_soccer_leagues
    from fetch_moj_basketball import load_all_basketball_leagues
    from fetch_moj_hockey import load_all_hockey_leagues
    from fetch_moj_tennis import load_all_tennis_tournaments


def run_all_scrapers(headless: bool = True):
    """
    Run all MoJ scrapers sequentially.
    
    Args:
        headless: Run browsers in headless mode (default: True)
    
    Returns:
        Dictionary with results from each scraper
    """
    print("\n" + "="*80)
    print("RUNNING ALL MOJ SCRAPERS")
    print("="*80)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    results = {}
    start_time = time.time()
    
    # 1. SOCCER SCRAPER
    print("\n\n" + "#"*80)
    print("# 1/4 - SOCCER SCRAPER")
    print("#"*80)
    try:
        soccer_start = time.time()
        df_soccer = load_all_soccer_leagues(headless=headless)
        soccer_time = time.time() - soccer_start
        
        results['soccer'] = {
            'success': not df_soccer.empty,
            'matches': len(df_soccer) if not df_soccer.empty else 0,
            'time_seconds': soccer_time
        }
        print(f"\n✓ Soccer completed in {soccer_time:.1f} seconds")
    except Exception as e:
        print(f"\n✗ Soccer failed: {e}")
        results['soccer'] = {'success': False, 'error': str(e)}
    
    # 2. BASKETBALL SCRAPER
    print("\n\n" + "#"*80)
    print("# 2/4 - BASKETBALL SCRAPER")
    print("#"*80)
    try:
        basketball_start = time.time()
        df_basketball = load_all_basketball_leagues(headless=headless)
        basketball_time = time.time() - basketball_start
        
        results['basketball'] = {
            'success': not df_basketball.empty,
            'matches': len(df_basketball) if not df_basketball.empty else 0,
            'time_seconds': basketball_time
        }
        print(f"\n✓ Basketball completed in {basketball_time:.1f} seconds")
    except Exception as e:
        print(f"\n✗ Basketball failed: {e}")
        results['basketball'] = {'success': False, 'error': str(e)}
    
    # 3. HOCKEY SCRAPER
    print("\n\n" + "#"*80)
    print("# 3/4 - HOCKEY SCRAPER")
    print("#"*80)
    try:
        hockey_start = time.time()
        df_hockey = load_all_hockey_leagues(headless=headless)
        hockey_time = time.time() - hockey_start
        
        results['hockey'] = {
            'success': not df_hockey.empty,
            'matches': len(df_hockey) if not df_hockey.empty else 0,
            'time_seconds': hockey_time
        }
        print(f"\n✓ Hockey completed in {hockey_time:.1f} seconds")
    except Exception as e:
        print(f"\n✗ Hockey failed: {e}")
        results['hockey'] = {'success': False, 'error': str(e)}
    
    # 4. TENNIS SCRAPER
    print("\n\n" + "#"*80)
    print("# 4/4 - TENNIS SCRAPER")
    print("#"*80)
    try:
        tennis_start = time.time()
        df_tennis = load_all_tennis_tournaments(headless=headless)
        tennis_time = time.time() - tennis_start
        
        results['tennis'] = {
            'success': not df_tennis.empty,
            'matches': len(df_tennis) if not df_tennis.empty else 0,
            'time_seconds': tennis_time
        }
        print(f"\n✓ Tennis completed in {tennis_time:.1f} seconds")
    except Exception as e:
        print(f"\n✗ Tennis failed: {e}")
        results['tennis'] = {'success': False, 'error': str(e)}
    
    # SUMMARY
    total_time = time.time() - start_time
    print("\n\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    
    total_matches = 0
    successful_scrapers = 0
    
    for sport, result in results.items():
        if result.get('success', False):
            matches = result.get('matches', 0)
            elapsed = result.get('time_seconds', 0)
            print(f"✓ {sport.upper():12} - {matches:4} matches in {elapsed:6.1f}s")
            total_matches += matches
            successful_scrapers += 1
        else:
            error = result.get('error', 'Unknown error')
            print(f"✗ {sport.upper():12} - FAILED ({error})")
    
    print("="*80)
    print(f"Total matches:        {total_matches}")
    print(f"Successful scrapers:  {successful_scrapers}/4")
    print(f"Total time:           {total_time:.1f} seconds")
    print(f"Completed at:         {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    return results


if __name__ == "__main__":
    import sys
    
    # Check for --headful flag (run with visible browser)
    headless = True
    if len(sys.argv) > 1 and sys.argv[1] in ["--headful", "--no-headless", "--visible"]:
        headless = False
        print("\n[INFO] Running with VISIBLE browsers (--headful mode)")
    
    # Run all scrapers
    results = run_all_scrapers(headless=headless)
    
    # Exit with error code if any scraper failed
    failed = sum(1 for r in results.values() if not r.get('success', False))
    if failed > 0:
        print(f"\n[WARNING] {failed} scraper(s) failed")
        sys.exit(1)
    else:
        print("\n[SUCCESS] All scrapers completed successfully!")
        sys.exit(0)

