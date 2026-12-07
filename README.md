# doc-qa-evals

An evaluation harness for a small document Q&A agent over company financial filings. I built it to learn, hands-on, how to evaluate a retrieval-augmented (RAG) agent: measuring retrieval and answers separately, building checks I can trust, testing an LLM judge before relying on it, tracing every question, and gating changes in CI.

The most useful thing it taught me: **an improvement measured on the data you tuned on can disappear on data you haven't seen.** Retrieval tuning raised hit@5 from 41% to 67% on my golden set, and a held-out check on three unseen companies showed no gain at all.

## Key findings

1. **The agent is safe but often silent.** At baseline it answered 52% of questions correctly, but 82% of the questions it chose to answer, with only one wrong answer and 100% of its quotes verified on the cited page. Most failures were "not found" refusals caused by retrieval missing the evidence.
2. **Retrieval was the main weakness, and finance vocabulary was the reason.** Questions say "capital expenditure"; reports say "purchases of property, plant and equipment." Keyword search found 0 of 6 metrics questions' evidence pages at baseline.
3. **My retrieval improvement didn't generalise.** Query expansion and clean tokenisation raised golden-set hit@5 from 41% to 67%. On held-out companies, expansion gave no gain and clean tokenisation made things worse (44% → 36%). I kept expansion (it never hurt), dropped clean tokenisation, and CI now blocks that kind of change.
4. **Every check I built produced false failures at first.** The number check read the "3" in "3M" as a number; the citation check failed on curly vs straight apostrophes; the judge flagged correct facts because it only saw short quotes. I validated each check against my own verdicts before trusting it.
5. **Single runs can mislead.** One question failed in the baseline and passed 4 of the next 5 runs with identical retrieval. Without rerunning it, I would have "fixed" something that wasn't broken.
6. **Averages hide the stories that matter.** After the retrieval change, one question went from a safe refusal to a wrong answer supported by a "quote" the model had assembled itself. Accuracy went up; that failure got riskier.

## Results

Golden set: 27 questions from FinanceBench (3M, PepsiCo, AMD). Model: Claude Haiku 5.5. Retrieval: BM25, top 5 pages. Judge: Claude Haiku 5.5, rubric version j3.

| Metric | Baseline (BM25) | BM25 + finance query expansion |
|---|---|---|
| Accuracy | 52% (14/27) | 63% (17/27) |
| Correct / partial / wrong / not answered | 14 / 2 / 1 / 10 | 16 / 3 / 2 / 6 |
| Retrieval hit@5 | 41% | 59% |
| Mean recall@5 | 39% | 52% |
| Citations verified on the cited page | 100% | 86% |
| Accuracy on metrics questions | 33% | 50% |
| Latency p50 | 7.3 s | 7.3 s |
| Cost to answer 27 questions | $0.16 | $0.16 |
| Cost to judge 27 answers | $0.12 | $0.12 |

**What the +11 points really mean.** Comparing the two runs question by question (with DuckDB), expansion fixed 3 questions, broke 1, and one apparent fix was randomness (its evidence was retrieved in both runs). The real gain from the retrieval change is about +2 questions, not +3. One question also changed from a refusal to a wrong answer.

**Retrieval sweep (free, no model calls):**

| Retrieval setup | Golden hit@5 | Held-out hit@5 |
|---|---|---|
| Baseline | 11/27 | 11/25 |
| Clean tokenisation | 12/27 | 9/25 |
| Query expansion | 16/27 | 11/25 |
| Both | 18/27 | 9/25 |

Sending more pages wasn't the answer: hit@10 was only 12/27, because many evidence pages ranked 100th or lower.

## How it works

```
question
   │
   ▼
retrieve  ──  BM25 over PDF pages (+ finance query expansion), top 5 pages
   │
   ▼
answer    ──  Claude answers only from the passages, cites [document p.N], or says "not found"
   │
   ▼
evaluate  ──  deterministic checks → retrieval metrics → LLM judge (only where checks can't decide)
   │
   ▼
trace     ──  every question is a Langfuse trace with retrieval, generation, cost and eval scores
   │
   ▼
gate      ──  CI: tests, retrieval gate (golden + held-out), eval-results gate
```

**Scoring an answer.** Deterministic checks come first because they're cheap and repeatable. For questions whose answer is a single figure, a number check decides (it normalises "$1,577 million" and "1577.00"). For everything else, the judge decides. Separately, every answer gets:

- **Citation checks:** a real answer must cite something, and every quoted passage must actually be on the cited page.
- **Retrieval metrics:** hit@5, recall@5, the rank of the first evidence page, and "grounded elsewhere" (the official page was missed, but the answer quotes a real passage from another page).
- **Unsupported claims:** the judge lists statements the cited passages don't support or contradict, including claims of absence like "no segment declined."

**Validating the judge.** I treated the judge as a system under test:

- **Calibration:** I labelled 10 real answers myself. The judge agreed on 10/10.
- **Planted answers:** 8 answers I wrote on purpose, including a subtle one using the previous year's figure (which appears in the passage) and a correct number with an invented reason. Rubric j2 passed 7/8: it called a contradicted answer wrong but didn't flag the contradicted claim. Rubric j3 ("do not support OR contradict") passes 8/8.
- I rerun both sets after every judge change.

## Repo layout

```
src/docqa/        the agent: retrieval, prompts, model calls, API (FastAPI /ask)
evals/            golden and held-out questions, checks, judge, run_evals, baselines
scripts/          run one question, run all, sweeps, gates, judge checks
analysis/         DuckDB views and queries across runs
tests/            unit tests (free: fakes, no model calls)
.github/          CI workflow
```

## How to run

**Setup**

```bash
uv sync
git clone --depth 1 https://github.com/patronus-ai/financebench.git data/financebench
cp .env.example .env   # then fill in your settings
```

**Model backend.** The default is the Anthropic API (`LLM_BACKEND=api`, needs `ANTHROPIC_API_KEY`). I developed with Claude Code in headless mode (`LLM_BACKEND=claude_cli`) on a subscription. Claude Code adds its own system prompt (about 29,000 input tokens per call), so its latency and token counts are higher than direct API calls, and its costs are estimates at API list prices.

**Tracing (optional).** Self-hosted Langfuse with Docker Compose, or Langfuse Cloud. Set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL`. Without them, tracing is skipped.

**Commands**

```bash
uv run python scripts/try_one.py 22                    # one question, printed step by step
uv run python scripts/run_all.py                       # all golden questions → results/run-<id>.jsonl
uv run python -m evals.run_evals results/run-<id>.jsonl  # checks + judge → scores and summary
uv run python scripts/compare_runs.py results/summary-<id>.json  # compare with the baseline
uv run python scripts/retrieval_sweep.py [evals/holdout.jsonl]   # free retrieval comparison
uv run python -m scripts.calibrate_judge               # judge vs my labels (paid)
uv run python -m scripts.check_judge                   # judge vs planted answers (paid)
uv run python analysis/run_queries.py                  # DuckDB analysis across runs
uv run fastapi dev src/docqa/api.py                    # API at http://127.0.0.1:8000/docs
uv run pytest -v                                       # unit tests (free)
```

Scripts that import from `evals` are run with `python -m` from the repo root, so Python can find the `evals` folder.

## CI quality gates

Three jobs run on every push to `main` and every pull request:

1. **Tests:** ruff and pytest. Unit tests use fakes, so they're free, fast and deterministic.
2. **Retrieval gate:** recomputes hit@5 on the golden and held-out sets and fails if either drops below `evals/retrieval_baseline.json`. Retrieval is deterministic, so this needs no model. To prove it works, I opened a pull request that turned clean tokenisation back on: the gate failed with held-out hit@5 dropping from 11 to 9.
3. **Eval gate:** compares `evals/latest_summary.json` (from an eval run I do locally) with `evals/baseline.json`. CI verifies these results rather than producing them, because it has no model credentials. With an API key, CI could run the evals itself.

**Thresholds, and why:**

- **Accuracy may drop at most 5 points,** because single runs vary by a question or two (about 4 points on 27 questions).
- **Wrong answers may rise by at most 1,** because wrong answers are the dangerous failure.
- **Citations verified must stay at or above 80%.**

The baseline is the last accepted version. After accepting expansion, I promoted its run to `evals/baseline.json` and kept the original as `evals/baseline_v1_bm25.json`.

![Retrieval gate failing on a pull request](docs/retrieval-gate-failed.png)

## Lessons learned

**About evaluation**

- **Measure retrieval and generation separately.** A wrong answer from a missing page and a wrong answer from a misread page need different fixes.
- **One metric can mislead.** hit@5 said retrieval failed on 16 questions, but 8 of those answers were grounded on a different page with the same figure. FinanceBench lists one evidence page; reports often show a number in several places.
- **Never trust an improvement measured on the data you tuned on.** Keep a held-out set, and don't look at it while tuning.
- **Test your checks like any other code.** Each one gave false failures until I compared it with my own verdicts. Regression tests now cover the bugs I found ("3M", "MMM26", curly apostrophes).
- **Test the judge on two independent sets:** real answers you've labelled, and planted wrong answers. Rerun both after every rubric change.
- **AI output isn't deterministic.** The same question gave different wording, and sometimes a different verdict. Important cases need repeated runs (pass^k), and small score differences may be noise.
- **Look at individual cases, not just averages.** The riskiest change in this project (refusal → wrong answer with a constructed quote) was invisible in the accuracy number.
- **Benchmarks have debatable answers.** One question asks what's "directly outlined in the income statements," while the expected answer comes from a note. A good evaluator flags that instead of counting it blindly as a model failure.
- **Strict prompts trade made-up answers for refusals.** "Only answer from the passages" kept wrong answers rare, but also stopped the model concluding on judgment questions.

**About building it**

- **Check the data before writing code.** FinanceBench's page numbers start at 0; PDFs as people read them start at 1. An off-by-one there would have silently broken every retrieval score.
- **Configuration can look like a product failure.** A placeholder API key in `.env` made Claude Code ignore my subscription login; the call failed with an unhelpful exit code until I surfaced stderr.
- **Keep paid work out of free tests.** pytest auto-collected a script named `test_judge.py` that makes paid model calls. I renamed it and set `testpaths`.
- **Create clients lazily.** Creating the API client at import time would have crashed tests and CI that have no key.
- **CI enforces what you skip locally.** The first CI run failed on ruff findings I'd been ignoring.

## What it misses

- **Small data:** 27 golden questions and 25 held-out questions. Trends, not proof.
- **Single runs** for the main comparisons, so a few points of noise.
- **The judge sees quoted passages, not full pages,** so it sometimes flags facts that are on the cited page but not in the quote.
- **The citation check is exact-match,** so it can't tell a reformatted table (harmless) from an invented quote (serious).
- **Keyword retrieval only:** no semantic search, and tables extract poorly from PDFs.
- **The expansion synonyms were written after seeing failures,** and their gain is specific to the golden set.
- **One model** (Haiku); no model comparison yet.

## What I'd do next

1. **Semantic or hybrid retrieval** (BM25 + embeddings), evaluated on the held-out set, since vocabulary mismatch is the main failure and synonyms don't generalise.
2. **A citation similarity score** instead of exact matching, to separate near-quotes from constructed quotes.
3. **Prompt v2** that allows a conclusion on judgment questions, compared with v1 on all questions and checked against the 9 questions that fail in every run.

Smaller items: give the judge the full cited pages, run key comparisons several times, compare Haiku with Sonnet on accuracy and cost.

## Cost

Answering the golden set costs about $0.16 per run, and judging it about $0.12, so evaluation costs roughly 70% as much as answering. These figures come from the Claude Code backend and are estimates at API list prices; direct API calls would cost less, without Claude Code's overhead.

## Credits

Questions and documents come from [FinanceBench](https://github.com/patronus-ai/financebench) by Patronus AI ([paper](https://arxiv.org/abs/2311.11944)), licensed CC BY-NC 4.0. The PDFs are not included in this repo.
