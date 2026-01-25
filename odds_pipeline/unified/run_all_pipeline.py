#!/usr/bin/env python3
"""
Master Pipeline Runner
Runs all MoJ scrapers, Pinnacle API calls, and comparisons for all sports
Includes: Soccer, Basketball, Hockey, Tennis, and Football
"""
import sys
import subprocess
from pathlib import Path
from datetime import datetime

# Force unbuffered output for real-time logging
sys.stdout.reconfigure(line_buffering=True) if hasattr(sys.stdout, 'reconfigure') else None

def run_command(description, command, cwd=None):
    """Run a command and report status with real-time output"""
    print(f"\n{'='*70}", flush=True)
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {description}", flush=True)
    print(f"{'='*70}", flush=True)
    
    try:
        # Run process with real-time output
        process = subprocess.Popen(
            command,
            cwd=cwd,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        
        # Print output in real-time
        for line in process.stdout:
            print(line, end='', flush=True)
        
        process.wait()
        
        if process.returncode == 0:
            print(f"\n[SUCCESS] {description}", flush=True)
            return True
        else:
            print(f"\n[FAILED] {description} (exit code: {process.returncode})", flush=True)
            return False
    except Exception as e:
        print(f"\n[ERROR] {description} - {e}", flush=True)
        return False

def main():
    """Run the complete pipeline"""
    print(f"\n{'#'*70}")
    print(f"# MASTER PIPELINE - ALL SPORTS")
    print(f"# Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'#'*70}\n")
    
    # Get paths
    script_dir = Path(__file__).parent.resolve()
    pipeline_dir = script_dir.parent
    scrapers_dir = pipeline_dir / "core" / "moj_scrapers"
    
    success_count = 0
    total_count = 0
    
    # Step 1: Run all MoJ scrapers
    print("\n" + "="*70)
    print("STEP 1: SCRAPING MOJ DATA")
    print("="*70)
    
    moj_scrapers = [
        ("Soccer scraper", f"python fetch_moj_soccer.py"),
        ("Basketball scraper (moneyline)", f"python fetch_moj_basketball.py"),
        ("Basketball scraper (spreads)", f"python fetch_moj_basketball.py --spreads"),
        ("Hockey scraper", f"python fetch_moj_hockey.py"),
        ("Tennis scraper", f"python fetch_moj_tennis.py"),
        ("Football scraper", f"python fetch_moj_football.py --all"),
    ]
    
    for description, command in moj_scrapers:
        total_count += 1
        if run_command(description, command, cwd=scrapers_dir):
            success_count += 1
    
    # Step 2: Run all comparisons (includes Pinnacle API)
    print("\n" + "="*70)
    print("STEP 2: FETCHING PINNACLE & RUNNING COMPARISONS")
    print("="*70)
    
    comparisons = [
        ("Soccer comparison", "python compare_driver_soccer.py"),
        ("Basketball comparison", "python compare_driver_basketball.py"),
        ("Hockey comparison", "python compare_driver_hockey.py"),
        ("Tennis comparison", "python compare_driver_tennis.py"),
        ("Football comparison", "python compare_driver_football.py"),
    ]
    
    for description, command in comparisons:
        total_count += 1
        if run_command(description, command, cwd=pipeline_dir):
            success_count += 1
    
    # Final summary
    print(f"\n{'#'*70}")
    print(f"# PIPELINE COMPLETE")
    print(f"# Finished: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"# Success: {success_count}/{total_count} tasks")
    print(f"{'#'*70}\n")
    
    if success_count == total_count:
        print("[SUCCESS] All tasks completed successfully!", flush=True)
        print("\nData is ready! Dashboard will launch automatically...", flush=True)
        return 0
    else:
        print(f"[WARNING] {total_count - success_count} task(s) failed", flush=True)
        print("Check the output above for details", flush=True)
        return 1

if __name__ == "__main__":
    sys.exit(main())

