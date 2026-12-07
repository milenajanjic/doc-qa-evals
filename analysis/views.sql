-- One row per answer, from every run file. union_by_name handles older runs with fewer columns.
CREATE OR REPLACE VIEW answers AS
SELECT *
FROM read_json_auto('results/run-*.jsonl', union_by_name = true);

-- One row per scored answer; the run id comes from the file name (evals-<run_id>.jsonl).
CREATE OR REPLACE VIEW evals AS
SELECT *, regexp_extract(filename, 'evals-(.*)\.jsonl', 1) AS run_id
FROM read_json_auto('results/evals-*.jsonl', filename = true, union_by_name = true);

-- Answers joined with their scores, only for runs that were scored.
CREATE OR REPLACE VIEW scored AS
SELECT
    a.run_id,
    a.model,
    a.prompt_version,
    coalesce(a.retrieval, 'bm25') AS retrieval,
    a.id,
    a.question_type,
    e.correct,
    e.judge_verdict,
    e.hit_at_5,
    e.citations_verified,
    a.latency_ms,
    a.cost_usd
FROM answers a
JOIN evals e ON a.run_id = e.run_id AND a.id = e.id;