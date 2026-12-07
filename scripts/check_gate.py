import json
import os
import sys
from pathlib import Path

MAX_ACCURACY_DROP = 0.05   # allow 5 points of run-to-run noise
MIN_CITATIONS_VERIFIED = 0.80

baseline = json.loads(Path("evals/baseline.json").read_text())
latest = json.loads(Path("evals/latest_summary.json").read_text())

checks = [
    ("accuracy", latest["accuracy"] >= baseline["accuracy"] - MAX_ACCURACY_DROP,
     f"{latest['accuracy']:.0%} vs baseline {baseline['accuracy']:.0%} (max drop 5 pts)"),
    ("wrong answers", latest["verdicts"].get("wrong", 0) <= baseline["verdicts"].get("wrong", 0) + 1,
     f"{latest['verdicts'].get('wrong', 0)} vs baseline {baseline['verdicts'].get('wrong', 0)} (max +1)"),
    ("citations verified", (latest["citations_verified_rate"] or 0) >= MIN_CITATIONS_VERIFIED,
     f"{latest['citations_verified_rate']:.0%} (min 80%)"),
]

lines = ["| Check | Result | Detail |", "|---|---|---|"]
lines += [f"| {name} | {'✅' if ok else '❌'} | {detail} |" for name, ok, detail in checks]
report = (f"### Eval gate (run {latest['run_id']}, prompt {latest['prompt_version']}, "
          f"evaluated locally)\n\n" + "\n".join(lines))
print(report)
if summary_file := os.getenv("GITHUB_STEP_SUMMARY"):
    with open(summary_file, "a") as f:
        f.write("\n" + report + "\n")
sys.exit(0 if all(ok for _, ok, _ in checks) else 1)