import json
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # must run BEFORE importing agent, which reads settings at import time

from docqa.agent import MODEL, build_context, call_model, cost_usd, parse_output  # noqa: E402
from docqa.retrieval import Retriever, load_pages  # noqa: E402

# 1. Pick a question by position (default: the first one)
index = int(sys.argv[1]) if len(sys.argv) > 1 else 0
golden = json.loads(Path("evals/golden.jsonl").read_text().splitlines()[index])
print("QUESTION:", golden["question"])
print("EXPECTED:", golden["expected_answer"], "| evidence pages:", golden["evidence_pages"])

# 2. Retrieve pages from that question's document
pdf = Path("data/financebench/pdfs") / f"{golden['document']}.pdf"
retriever = Retriever(load_pages(pdf))
pages = retriever.search(golden["question"])
print("RETRIEVED PAGES:", [p.page for p in pages])

# 3. Call the model
raw_text, latency_ms, input_tokens, output_tokens, reported_cost = call_model(
    build_context(pages), golden["question"]
)
print("\nRAW MODEL OUTPUT:\n", raw_text)

cost = reported_cost if reported_cost is not None else cost_usd(MODEL, input_tokens, output_tokens)
print(f"\n{MODEL} | {latency_ms} ms | {input_tokens} in / {output_tokens} out tokens | ${cost:.6f}")

# 4. Parse and validate the answer
parsed = parse_output(raw_text)
print("\nPARSED:", parsed)

from docqa.agent import answer_question  # noqa: E402

answer = answer_question(golden["question"], retriever)
print("\nANSWER OBJECT:", answer)

from langfuse import get_client  # noqa: E402

get_client().flush()