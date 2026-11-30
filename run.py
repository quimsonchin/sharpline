"""
sharpline - runs the whole pipeline from one place.

  python run.py                         scrape + compare every sport
  python run.py --sports hockey,tennis  only those sports
  python run.py --compare-only          skip scraping, just redo the comparisons
  python run.py --loop 15               keep rerunning every 15 minutes
  python run.py --dashboard             open the dashboard
"""
import argparse
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# what to run for each sport: the scraper(s) for the sportsbook, then the compare step
SPORTS = {
    "soccer": [["sharpline.sources.moj.fetch_moj_soccer"]],
    "basketball": [
        ["sharpline.sources.moj.fetch_moj_basketball"],
        ["sharpline.sources.moj.fetch_moj_basketball", "--spreads"],
    ],
    "hockey": [["sharpline.sources.moj.fetch_moj_hockey"]],
    "tennis": [["sharpline.sources.moj.fetch_moj_tennis"]],
    "football": [["sharpline.sources.moj.fetch_moj_football", "--all"]],
}


def step(label, module_and_args):
    """Runs one module with python -m from the repo root. Returns True if it worked."""
    print(f"\n[{datetime.now():%H:%M:%S}] {label}", flush=True)
    result = subprocess.run([sys.executable, "-m", *module_and_args], cwd=ROOT)
    if result.returncode != 0:
        print(f"  -> failed (exit code {result.returncode})")
    return result.returncode == 0


def run_once(sports, compare_only=False):
    failed = []
    for sport in sports:
        ok = True
        if not compare_only:
            for scraper in SPORTS[sport]:
                ok = step(f"{sport}: scraping {' '.join(scraper[1:]) or 'moneylines'}", scraper) and ok
        # still try the compare even if a scraper had issues, it uses whatever csv is there
        ok = step(f"{sport}: comparing odds", [f"sharpline.compare.{sport}"]) and ok
        if not ok:
            failed.append(sport)

    print(f"\n[{datetime.now():%H:%M:%S}] done. ", end="")
    print(f"problems with: {', '.join(failed)}" if failed else "all sports ok")
    return not failed


def main():
    parser = argparse.ArgumentParser(description="sharpline odds pipeline")
    parser.add_argument("--sports", default=",".join(SPORTS),
                        help=f"comma separated, any of: {', '.join(SPORTS)} (default: all)")
    parser.add_argument("--compare-only", action="store_true", help="skip scraping, reuse the last scraped data")
    parser.add_argument("--loop", type=int, metavar="MIN", help="rerun every MIN minutes until you press Ctrl+C")
    parser.add_argument("--dashboard", action="store_true", help="open the streamlit dashboard")
    args = parser.parse_args()

    if args.dashboard:
        # Ctrl+C stops streamlit, no need for a big traceback
        try:
            subprocess.run([sys.executable, "-m", "streamlit", "run", str(ROOT / "sharpline" / "dashboard" / "app.py")], cwd=ROOT)
        except KeyboardInterrupt:
            print("\ndashboard stopped")
        return

    sports = [s.strip().lower() for s in args.sports.split(",") if s.strip()]
    unknown = [s for s in sports if s not in SPORTS]
    if unknown:
        parser.error(f"unknown sport(s): {', '.join(unknown)}. pick from: {', '.join(SPORTS)}")

    if not args.loop:
        sys.exit(0 if run_once(sports, args.compare_only) else 1)

    # loop mode, careful this uses api credits every run
    try:
        while True:
            run_once(sports, args.compare_only)
            print(f"next run in {args.loop} min (Ctrl+C to stop)")
            time.sleep(args.loop * 60)
    except KeyboardInterrupt:
        print("\nstopped")


if __name__ == "__main__":
    main()
