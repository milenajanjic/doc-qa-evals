import json
from pathlib import Path

SOURCE = Path("data/financebench/data/financebench_open_source.jsonl")
import sys  # add to the imports at the top

TARGET = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("evals/golden.jsonl")
COMPANIES = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else {"3M", "PepsiCo", "AMD"}  # keep your 3 here
rows = [json.loads(line) for line in SOURCE.open()]

with TARGET.open("w") as out:
    for r in rows:
        if r["company"] not in COMPANIES:
            continue
        golden = {
            "id": str(r["financebench_id"]),
            "question": r["question"],
            "expected_answer": r["answer"],
            "document": r["doc_name"],
            # FinanceBench pages are 0-based PDF positions; we use 1-based pages
            "evidence_pages": sorted({e["evidence_page_num"] + 1 for e in r["evidence"]}),
            "question_type": r["question_type"],
        }
        out.write(json.dumps(golden) + "\n")

print(f"Wrote {sum(1 for _ in TARGET.open())} questions to {TARGET}")