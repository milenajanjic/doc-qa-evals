import json
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # must run BEFORE importing agent, which reads settings at import time

from docqa.agent import BACKEND, MODEL, answer_question  # noqa: E402
from docqa.prompts import PROMPT_VERSION  # noqa: E402
from docqa.retrieval import Retriever, load_pages  # noqa: E402

PDF_DIR = Path("data/financebench/pdfs")
golden = [json.loads(line) for line in Path("evals/golden.jsonl").read_text().splitlines()]

run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
out_path = Path("results") / f"run-{run_id}.jsonl"
out_path.parent.mkdir(exist_ok=True)

retrievers: dict[str, Retriever] = {}  # load each PDF only once
start = time.perf_counter()

with out_path.open("w") as out:
    for i, g in enumerate(golden, start=1):
        doc = g["document"]
        if doc not in retrievers:
            retrievers[doc] = Retriever(load_pages(PDF_DIR / f"{doc}.pdf"))

        answer = answer_question(g["question"], retrievers[doc])
        hit = any(p in answer.retrieved_pages for p in g["evidence_pages"])

        record = {
            "run_id": run_id,
            "model": MODEL,
            "backend": BACKEND,
            "prompt_version": PROMPT_VERSION,
            **g,
            "answer": answer.text,
            "citations": [c.model_dump() for c in answer.citations],
            "retrieved_pages": answer.retrieved_pages,
            "retrieval_hit": hit,
            "latency_ms": answer.latency_ms,
            "cost_usd": answer.cost_usd,
            "retrieval": "bm25+expansion",
            "trace_id": answer.trace_id,
        }
        out.write(json.dumps(record) + "\n")
        print(f"[{i}/{len(golden)}] {g['id']}  hit={hit}  {answer.latency_ms} ms  ${answer.cost_usd:.4f}")

rows = [json.loads(line) for line in out_path.read_text().splitlines()]
print(f"\nSaved {len(rows)} results to {out_path}")
print(f"Retrieval hit@5: {sum(r['retrieval_hit'] for r in rows)}/{len(rows)}")
print(f"Total cost: ${sum(r['cost_usd'] for r in rows):.4f} | wall time: {time.perf_counter() - start:.0f} s")

from langfuse import get_client  # noqa: E402

get_client().flush()