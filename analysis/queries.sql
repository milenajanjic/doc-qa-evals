-- Accuracy per run
SELECT run_id, model, prompt_version, retrieval,
       count(*) AS questions,
       round(avg(correct::INT) * 100, 1) AS accuracy_pct,
       round(avg(hit_at_5::INT) * 100, 1) AS hit_at_5_pct
FROM scored
GROUP BY ALL
ORDER BY run_id;

-- Latency per run (p50 = typical, p95 = slow tail)
SELECT run_id, retrieval,
       quantile_cont(latency_ms, 0.5)::INT AS p50_ms,
       quantile_cont(latency_ms, 0.95)::INT AS p95_ms
FROM scored
GROUP BY ALL
ORDER BY run_id;

-- Cost per question and per run
SELECT run_id, retrieval,
       round(avg(cost_usd), 4) AS cost_per_question,
       round(sum(cost_usd), 3) AS cost_per_run
FROM scored
GROUP BY ALL
ORDER BY run_id;

-- Failure types per run
SELECT run_id, retrieval, judge_verdict, count(*) AS answers
FROM scored
GROUP BY ALL
ORDER BY run_id, answers DESC;

-- Accuracy by question type per run
SELECT question_type, run_id, retrieval,
       round(avg(correct::INT) * 100, 1) AS accuracy_pct
FROM scored
GROUP BY ALL
ORDER BY question_type, run_id;

-- Questions that changed between runs (fixed or broken)
SELECT id, question_type,
       list(retrieval || ': ' || judge_verdict ORDER BY run_id) AS verdicts_per_run
FROM scored
GROUP BY id, question_type
HAVING count(DISTINCT judge_verdict) > 1;

-- Questions that fail in every run (hardest cases)
SELECT id, question_type, count(*) AS runs,
       list(judge_verdict ORDER BY run_id) AS verdicts
FROM scored
GROUP BY id, question_type
HAVING bool_and(NOT correct)
ORDER BY question_type;