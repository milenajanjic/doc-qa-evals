import json
from pathlib import Path

SOURCE = Path("data/financebench/data/financebench_open_source.jsonl")
TARGET = Path("evals/golden.jsonl")
COMPANIES = {"3M", "PepsiCo", "AMD"}  # replace with your 3 companies, spelled exactly as in the data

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