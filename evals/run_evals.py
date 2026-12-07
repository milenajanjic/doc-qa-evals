import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from langfuse import get_client

from dotenv import load_dotenv

load_dotenv()

from docqa.retrieval import load_pages  # noqa: E402
from evals.checks import (  # noqa: E402
    citations_verified,
    evidence_rank,
    grounded_elsewhere,
    has_citation,
    hit_at_k,
    number_matches,
    recall_at_k,
)
from evals.judge import JUDGE_MODEL, JUDGE_PROMPT_VERSION, judge_answer  # noqa: E402

PDF_DIR = Path("data/financebench/pdfs")
_pages: dict[str, list] = {}

langfuse = get_client()


def send_scores(trace_id: str, s: dict) -> None:
    """Attach eval results to the answer's Langfuse trace."""
    langfuse.create_score(name="correct", value=1.0 if s["correct"] else 0.0,
                          trace_id=trace_id, data_type="BOOLEAN")
    verdict = {"name": "judge_verdict", "value": s["judge_verdict"],
               "trace_id": trace_id, "data_type": "CATEGORICAL"}
    if s["unsupported_claims"]:
        verdict["comment"] = "Unsupported: " + "; ".join(s["unsupported_claims"])[:450]
    langfuse.create_score(**verdict)
    langfuse.create_score(name="retrieval_hit", value=1.0 if s["hit_at_5"] else 0.0,
                          trace_id=trace_id, data_type="BOOLEAN")
    if s["citations_verified"] is not None:
        langfuse.create_score(name="citations_verified", value=1.0 if s["citations_verified"] else 0.0,
                              trace_id=trace_id, data_type="BOOLEAN")


def get_page_text(doc: str, page: int) -> str:
    if doc not in _pages:
        _pages[doc] = load_pages(PDF_DIR / f"{doc}.pdf")
    pages = _pages[doc]
    return pages[page - 1].text if 1 <= page <= len(pages) else ""


def score(r: dict) -> dict:
    """Apply every check and the judge to one result."""
    ret, ev = r["retrieved_pages"], r["evidence_pages"]
    cites_ok = citations_verified(r["citations"], get_page_text)
    number_ok = number_matches(r["answer"], r["expected_answer"], r["question_type"])
    passages = [f"[{c['document']} p.{c['page']}] {c['passage']}" for c in r["citations"]]
    verdict, judge_cost = judge_answer(r["question"], r["expected_answer"], r["answer"], passages)
    judge = verdict.verdict if verdict else "INVALID"
    correct = number_ok if number_ok is not None else judge == "correct"
    return {
        "id": r["id"],
        "question_type": r["question_type"],
        "correct": correct,
        "number_match": number_ok,
        "judge_verdict": judge,
        "unsupported_claims": verdict.unsupported_claims if verdict else [],
        "has_citation": has_citation(r["answer"], r["citations"]),
        "citations_verified": cites_ok,
        "hit_at_5": hit_at_k(ret, ev),
        "recall_at_5": recall_at_k(ret, ev),
        "evidence_rank": evidence_rank(ret, ev),
        "grounded_elsewhere": grounded_elsewhere(ret, ev, r["answer"], cites_ok),
        "latency_ms": r["latency_ms"],
        "answer_cost_usd": r["cost_usd"],
        "judge_cost_usd": judge_cost,
    }


def summarize(scores: list[dict], run: dict) -> dict:
    n = len(scores)
    latencies = sorted(s["latency_ms"] for s in scores)
    by_type: dict[str, list[bool]] = defaultdict(list)
    for s in scores:
        by_type[s["question_type"]].append(s["correct"])
    cites = [s["citations_verified"] for s in scores if s["citations_verified"] is not None]
    return {
        "run_id": run["run_id"], "model": run["model"], "backend": run["backend"],
        "prompt_version": run["prompt_version"], "judge": f"{JUDGE_MODEL} {JUDGE_PROMPT_VERSION}",
        "questions": n,
        "accuracy": sum(s["correct"] for s in scores) / n,
        "verdicts": dict(Counter(s["judge_verdict"] for s in scores)),
        "accuracy_by_type": {t: sum(v) / len(v) for t, v in by_type.items()},
        "hit_at_5": sum(s["hit_at_5"] for s in scores) / n,
        "mean_recall_at_5": sum(s["recall_at_5"] for s in scores) / n,
        "grounded_elsewhere": sum(s["grounded_elsewhere"] for s in scores),
        "citations_verified_rate": sum(cites) / len(cites) if cites else None,
        "answers_with_unsupported_claims": sum(bool(s["unsupported_claims"]) for s in scores),
        "latency_p50_ms": statistics.median(latencies),
        "latency_p95_ms": latencies[min(n - 1, int(0.95 * n))],
        "answer_cost_usd": sum(s["answer_cost_usd"] for s in scores),
        "judge_cost_usd": sum(s["judge_cost_usd"] for s in scores),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a results file with all checks and the judge.")
    parser.add_argument("results", help="path to results/run-*.jsonl")
    parser.add_argument("--save-baseline", action="store_true", help="also save to evals/baseline.json")
    args = parser.parse_args()

    rows = [json.loads(line) for line in Path(args.results).read_text().splitlines()]
    scores = []
    for i, r in enumerate(rows, start=1):
        s = score(r)
        scores.append(s)
        if r.get("trace_id"):
            send_scores(r["trace_id"], s)
        print(f"[{i}/{len(rows)}] {s['id']}  correct={s['correct']}  judge={s['judge_verdict']}")

    summary = summarize(scores, rows[0])
    run_id = rows[0]["run_id"]
    Path(f"results/evals-{run_id}.jsonl").write_text("\n".join(json.dumps(s) for s in scores) + "\n")
    Path(f"results/summary-{run_id}.json").write_text(json.dumps(summary, indent=2))
    if args.save_baseline:
        Path("evals/baseline.json").write_text(json.dumps(summary, indent=2))

    print("\n" + json.dumps(summary, indent=2))
    langfuse.flush()