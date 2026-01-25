#!/usr/bin/env python3
"""
Automated Pipeline Scheduler
Runs the complete pipeline every 5 minutes continuously
"""
import sys
import time
import subprocess
from pathlib import Path
from datetime import datetime
import signal
import threading

# Force unbuffered output for real-time logging
sys.stdout.reconfigure(line_buffering=True) if hasattr(sys.stdout, 'reconfigure') else None

class PipelineScheduler:
    def __init__(self, interval_minutes=5):
        self.interval_seconds = interval_minutes * 60
        self.script_dir = Path(__file__).parent.resolve()
        self.pipeline_script = self.script_dir / "run_all_pipeline.py"
        self.running = True
        self.current_run = None
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Received signal {signum}. Shutting down gracefully...")
        self.running = False
        
        # If there's a current pipeline running, wait for it to finish
        if self.current_run and self.current_run.poll() is None:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Waiting for current pipeline to finish...")
            try:
                self.current_run.wait(timeout=30)  # Wait up to 30 seconds
            except subprocess.TimeoutExpired:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Pipeline taking too long, terminating...")
                self.current_run.terminate()
        
        sys.exit(0)
    
    def _run_pipeline(self):
        """Run a single pipeline execution"""
        print(f"\n{'='*80}")
        print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] STARTING PIPELINE RUN")
        print(f"{'='*80}")
        
        start_time = time.time()
        
        try:
            # Run the pipeline script
            self.current_run = subprocess.Popen(
                [sys.executable, str(self.pipeline_script)],
                cwd=self.script_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Print output in real-time
            for line in self.current_run.stdout:
                print(line, end='', flush=True)
            
            self.current_run.wait()
            
            end_time = time.time()
            duration = end_time - start_time
            
            if self.current_run.returncode == 0:
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] [SUCCESS] Pipeline completed in {duration:.1f} seconds")
            else:
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] [FAILED] Pipeline failed (exit code: {self.current_run.returncode}) after {duration:.1f} seconds")
                
        except Exception as e:
            end_time = time.time()
            duration = end_time - start_time
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] [ERROR] Pipeline crashed after {duration:.1f} seconds: {e}")
        
        finally:
            self.current_run = None
    
    def run(self):
        """Main scheduler loop"""
        print(f"\n{'#'*80}")
        print(f"# AUTOMATED PIPELINE SCHEDULER")
        print(f"# Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"# Interval: {self.interval_seconds // 60} minutes")
        print(f"# Pipeline Script: {self.pipeline_script}")
        print(f"{'#'*80}\n")
        
        run_count = 0
        
        while self.running:
            try:
                run_count += 1
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] ===== RUN #{run_count} =====")
                
                # Run the pipeline
                self._run_pipeline()
                
                if not self.running:
                    break
                
                # Calculate next run time
                next_run = datetime.now().timestamp() + self.interval_seconds
                next_run_str = datetime.fromtimestamp(next_run).strftime('%H:%M:%S')
                
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Waiting {self.interval_seconds // 60} minutes until next run at {next_run_str}")
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Press Ctrl+C to stop the scheduler")
                
                # Wait for the interval, but check every second if we should stop
                for _ in range(self.interval_seconds):
                    if not self.running:
                        break
                    time.sleep(1)
                
            except KeyboardInterrupt:
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Keyboard interrupt received. Stopping scheduler...")
                break
            except Exception as e:
                print(f"\n[{datetime.now().strftime('%H:%M:%S')}] [ERROR] Scheduler error: {e}")
                print(f"[{datetime.now().strftime('%H:%M:%S')}] Continuing with next run in 1 minute...")
                time.sleep(60)  # Wait 1 minute before retrying
        
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Scheduler stopped after {run_count} runs")

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Run pipeline scheduler')
    parser.add_argument('--interval', type=int, default=5, 
                       help='Interval between runs in minutes (default: 5)')
    parser.add_argument('--once', action='store_true',
                       help='Run pipeline once and exit (for testing)')
    
    args = parser.parse_args()
    
    scheduler = PipelineScheduler(interval_minutes=args.interval)
    
    if args.once:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Running pipeline once for testing...")
        scheduler._run_pipeline()
    else:
        scheduler.run()

if __name__ == "__main__":
    main()
