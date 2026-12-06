import json
from pathlib import Path

from docqa.retrieval import Retriever, load_pages

PDF_DIR = Path("data/financebench/pdfs")
KS = [3, 5, 10, 15, 20]

golden = [json.loads(line) for line in Path("evals/golden.jsonl").read_text().splitlines()]
CONFIGS = {
    "baseline (split, no expansion)": dict(clean_tokens=False, expand=False),
    "A: clean tokens": dict(clean_tokens=True, expand=False),
    "B: expansion": dict(clean_tokens=False, expand=True),
    "A+B: both": dict(clean_tokens=True, expand=True),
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