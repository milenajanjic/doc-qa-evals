import json
from pathlib import Path

from docqa.retrieval import Retriever, load_pages

PDF_DIR = Path("data/financebench/pdfs")
KS = [3, 5, 10, 15, 20]

import sys  # add to the imports at the top

golden_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("evals/golden.jsonl")
golden = [json.loads(line) for line in golden_path.read_text().splitlines()]

CONFIGS = {
    "baseline (split, no expansion)": {"clean_tokens": False, "expand": False},
    "A: clean tokens": {"clean_tokens": True, "expand": False},
    "B: expansion": {"clean_tokens": False, "expand": True},
    "A+B: both": {"clean_tokens": True, "expand": True},
}
pages_by_doc = {g["document"]: load_pages(PDF_DIR / f"{g['document']}.pdf") for g in golden}

for name, options in CONFIGS.items():
    retrievers = {doc: Retriever(pages, **options) for doc, pages in pages_by_doc.items()}
    ranks: list[int | None] = []
    for g in golden:
        r = retrievers[g["document"]]
        ranked = [p.page for p in r.search(g["question"], k=len(r.pages))]
        positions = [ranked.index(p) + 1 for p in g["evidence_pages"] if p in ranked]
        ranks.append(min(positions) if positions else None)
    n = len(golden)
    scores = "  ".join(f"hit@{k}={sum(1 for x in ranks if x and x <= k)}/{n}" for k in KS)
    print(f"{name:32s} {scores}")
    print(f"{'':32s} ranks: {ranks}\n")