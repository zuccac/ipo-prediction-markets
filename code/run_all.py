"""Runs every analysis script in order (no data collection). Usage, from this folder:
    set IPO_PAPER_ROOT=C:\\research\\polymarket        (Windows; the default if unset)
    python run_all.py              all analysis steps
    python run_all.py --skip-ladders    skip the steps that need data/anthropic_ladder_long.csv and data/spacex_ladder_long.csv
Results go to <root>/results; printed output of each step is saved there as <script>.log.
"""
import os, sys, subprocess
import paths

STEPS = [
    ("build_data_pack.py", []),           # data_pack/pm_hourly_*.csv from the raw hourly prices
    ("a1_forecast_vs_offer.py", []),         # offer benchmarks, main bracket sets
    ("headline.py", []),                     # Tables 3, 4, B2; Polymarket rows of B1 and B4
    ("benchmark_tables.py", []),            # benchmark rows of Table B1, Table B6
    ("calibration.py", []),                  # Table B3
    ("event_study.py", []),            # Table C1, Appendix C.3
    ("check_bloomberg_1420.py", []), # Bloomberg event at 14:20 (Appendix C.2)
    ("event_study_primary.py", []),          # focused tests (Appendix C)
    ("figures.py", []),                   # Figures 1, 2, B1, C1
    ("cerebras_analysis.py", []),            # Appendix B.4
    ("trades_concentration.py", []),         # Appendix D, concentration and taker volumes
    ("trades_flows.py", []),                 # Appendix D, Table D1
    ("skill_alt.py", []),                    # Appendix D, alternative skill measures
    ("perps_vs_pm.py", []),                  # Appendix B.3, Table B4, perpetual rows of Table B1
    ("text_numbers.py", []),                 # numbers cited in the text that no table script prints
    ("event_study_ladders.py", ["ladders"]),           # needs the ladder files
    ("kalshi_vs_polymarket.py", ["ladders", "--trades"]),   # Appendix E (trade prices)
    ("kalshi_vs_polymarket.py", ["ladders"]),     # Appendix E (quote midpoints)
    ("cerebras_spillover_pm.py", ["ladders"]),    # Appendix E.3
]

if __name__ == "__main__":
    skip_ladders = "--skip-ladders" in sys.argv
    for script, tags in STEPS:
        if (skip_ladders and "ladders" in tags):
            print("skipped", script)
            continue
        args = [a for a in tags if a.startswith("--")]
        log = paths.out(script.replace(".py", "".join(args).replace("--", "_") + ".log"))
        print("running", script, "...", flush=True)
        with open(log, "w", encoding="utf-8") as f:
            r = subprocess.run([sys.executable, os.path.join(paths.HERE, script)] + args, cwd=paths.HERE, stdout=f, stderr=subprocess.STDOUT)
        if r.returncode:
            print("  FAILED, see", log)
            sys.exit(1)
    print("done; results in", paths.OUT)
