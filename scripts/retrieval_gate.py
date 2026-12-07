import json
import os
import sys
from pathlib import Path

from docqa.retrieval import Retriever, load_pages

PDF_DIR = Path("data/financebench/pdfs")
BASELINE = json.loads(Path("evals/retrieval_baseline.json").read_text())
SETS = {"golden": "evals/golden.jsonl", "holdout": "evals/holdout.jsonl"}


def hits_at_5(path: str) -> int:
    questions = [json.loads(line) for line in Path(path).read_text().splitlines()]
    retrievers: dict[str, Retriever] = {}
    hits = 0
    for q in questions:
        doc = q["document"]
        if doc not in retrievers:
            retrievers[doc] = Retriever(load_pages(PDF_DIR / f"{doc}.pdf"))
        found = [p.page for p in retrievers[doc].search(q["question"], k=5)]
        hits += any(p in found for p in q["evidence_pages"])
    return hits


failed = False
lines = ["| Set | Baseline hit@5 | Now | Result |", "|---|---|---|---|"]
for name, path in SETS.items():
    now = hits_at_5(path)
    ok = now >= BASELINE[name]
    failed |= not ok
    lines.append(f"| {name} | {BASELINE[name]} | {now} | {'✅' if ok else '❌ dropped'} |")

report = "### Retrieval gate\n\n" + "\n".join(lines)
print(report)
if summary_file := os.getenv("GITHUB_STEP_SUMMARY"):  # shows the table on the GitHub run page
    Path(summary_file).write_text(report + "\n")
sys.exit(1 if failed else 0)