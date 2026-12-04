# doc-qa-evals
Eval harness for a document Q&amp;A agent over financial filings: retrieval + cited answers, deterministic checks, retrieval metrics (hit@5, recall@5), a tested LLM judge, Langfuse tracing, DuckDB analysis of accuracy, latency and cost, and a CI quality gate. Python, FastAPI, uv.

# using claude-code subscription or api key?
Development runs used Claude Code headless (claude -p) on a subscription; the default backend is the Anthropic API. Latency and token figures from Claude Code include its own system prompt, so they're higher than direct API calls, and costs are estimated at API list prices