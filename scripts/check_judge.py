import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from evals.judge import JUDGE_MODEL, JUDGE_PROMPT_VERSION, judge_answer  # noqa: E402

cases = [json.loads(line) for line in Path("evals/judge_tests.jsonl").read_text().splitlines()]
passed, total_cost = 0, 0.0

for c in cases:
    verdict, cost = judge_answer(c["question"], c["expected_answer"], c["system_answer"], c["passages"])
    total_cost += cost
    got = verdict.verdict if verdict else "INVALID"
    flagged = bool(verdict and verdict.unsupported_claims)
    ok = got == c["expected_verdict"] and (flagged or not c["expect_unsupported"])
    passed += ok
    print(f"{'PASS' if ok else 'FAIL'}  {c['case']:26s} expected={c['expected_verdict']:18s} got={got:18s} flagged={flagged}")
    if not ok and verdict:
        print("      reason:", verdict.reason)

print(f"\n{passed}/{len(cases)} passed | judge={JUDGE_MODEL} {JUDGE_PROMPT_VERSION} | cost ${total_cost:.4f}")