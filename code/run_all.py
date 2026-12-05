"""Runs every analysis script in order (no data collection). Usage, from this folder:
    set IPO_PAPER_ROOT=C:\\research\\polymarket        (Windows; the default if unset)
    python run_all.py              all analysis steps
    python run_all.py --skip-v2    skip the steps that need data/anthropic_ladder_long.csv and data/spacex_ladder_long.csv
Results go to <root>/results; printed output of each step is saved there as <script>.log.
"""
import os, sys, subprocess
import paths

STEPS = [
    ("a1_forecast_vs_offer.py", []),         # offer benchmarks, main bracket sets
    ("headline.py", []),                     # Tables 1, 1c, 1d; Polymarket rows of 1b and 4
    ("tables_1b_1c_1d_4.py", []),                 # Table 1b benchmarks, Table 6
    ("calibration.py", []),                  # Table 1e
    ("event_study_v3.py", []),               # Table 2, Appendix B
    ("event_study_primary.py", []),          # focused tests (Sections 4.2, 5.2)
    ("figures_v3.py", []),                   # Figures 1-4
    ("cerebras_analysis.py", []),            # Section 5.3
    ("trades_concentration.py", []),         # Section 5.4, concentration and taker volumes
    ("trades_flows.py", []),                 # Section 5.4, Table 3
    ("skill_alt.py", []),                    # Section 5.4, alternative skill measures
    ("perps_vs_pm.py", []),                  # Section 5.5, Table 4, perpetual rows of Table 1b
    ("text_numbers.py", []),                 # numbers cited in the text that no table script prints
    ("event_study_v2.py", ["v2"]),           # needs the ladder files
    ("kalshi_vs_polymarket.py", ["v2", "--trades"]),   # Appendix A (trade prices)
    ("kalshi_vs_polymarket.py", ["v2"]),     # Appendix A (quote midpoints)
    ("cerebras_spillover_pm.py", ["v2"]),    # Appendix A
]

if __name__ == "__main__":
    skip_v2 = "--skip-v2" in sys.argv
    for script, tags in STEPS:
        if (skip_v2 and "v2" in tags):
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
