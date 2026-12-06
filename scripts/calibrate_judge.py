import glob
import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from evals.judge import JUDGE_MODEL, judge_answer  # noqa: E402

labels = {
    r["id"]: r["human_verdict"]
    for r in map(json.loads, Path("evals/manual_labels.jsonl").read_text().splitlines())
}
path = sorted(glob.glob("results/run-*.jsonl"))[-1]
rows = [json.loads(line) for line in open(path) if json.loads(line)["id"] in labels]

agree, total_cost = 0, 0.0
for r in rows:
    passages = [f"[{c['document']} p.{c['page']}] {c['passage']}" for c in r["citations"]]
    verdict, cost = judge_answer(r["question"], r["expected_answer"], r["answer"], passages)
    total_cost += cost
    judge = verdict.verdict if verdict else "INVALID"
    same = judge == labels[r["id"]]
    agree += same
    print(f"{r['id']}  human={labels[r['id']]:18s} judge={judge:18s} {'✓' if same else '✗'}")
    if verdict and verdict.unsupported_claims:
        print("    unsupported:", verdict.unsupported_claims)
print(f"\nAgreement with my labels: {agree}/{len(rows)} | judge={JUDGE_MODEL} | cost ${total_cost:.4f}")