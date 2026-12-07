import json
import os
import subprocess
import time

import anthropic
from langfuse import get_client
from pydantic import BaseModel, ValidationError

from docqa.models import Answer, Citation
from docqa.prompts import PROMPT_VERSION, SYSTEM_PROMPT
from docqa.retrieval import Page, Retriever

# --- Settings ---
MODEL = os.getenv("MODEL", "claude-haiku-5-5")
BACKEND = os.getenv("LLM_BACKEND", "api")  # "api" or "claude_cli"

# USD per million tokens, from Anthropic's pricing page (checked Dec 2026).
# Haiku 5.5 has two tiers depending on prompt size; Sonnet 5.5 has one.
PRICES = {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50, "long_input": 0.50, "long_output": 2.50},
    "claude-sonnet-5-5": {"input": 2.00, "output": 10.00},
}
LONG_PROMPT_TOKENS = 100_000

_client: anthropic.Anthropic | None = None
langfuse = get_client()  # tracing; does nothing harmful if Langfuse keys aren't set


def get_client_api() -> anthropic.Anthropic:
    """Create the Anthropic API client on first use, so importing this module never needs a key."""
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


# --- Helpers ---
def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """Cost in USD at API list prices, using the long-prompt tier when it applies."""
    p = PRICES[model]
    is_long = input_tokens > LONG_PROMPT_TOKENS and "long_input" in p
    in_price = p["long_input"] if is_long else p["input"]
    out_price = p["long_output"] if is_long else p["output"]
    return (input_tokens * in_price + output_tokens * out_price) / 1_000_000


def build_context(pages: list[Page]) -> str:
    """Label each page so the model can cite it, e.g. [3M_2018_10K p.49]."""
    return "\n\n".join(f"[{p.document} p.{p.page}]\n{p.text}" for p in pages)


# --- Model call ---
def call_llm(
    system: str, user_message: str, model: str = MODEL
) -> tuple[str, int, int, int, float | None]:
    """Send one message to a model; return (text, latency ms, input tokens, output tokens, reported cost)."""
    start = time.perf_counter()

    if BACKEND == "claude_cli":
        # Remove any API key so Claude Code uses the subscription login
        cli_env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        result = subprocess.run(
            ["claude", "-p", "--output-format", "json", "--model", model,
             "--append-system-prompt", system,
             "--permission-mode", "dontAsk", "--no-session-persistence"],
             check=False, input=user_message, capture_output=True, text=True, env=cli_env,
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"claude -p failed (exit {result.returncode})\n"
                f"stderr: {result.stderr.strip()}\nstdout: {result.stdout.strip()[:500]}"
            )
        data = json.loads(result.stdout)
        text = data["result"]
        usage = data["usage"]
        input_tokens = (
            usage["input_tokens"]
            + usage["cache_creation_input_tokens"]
            + usage["cache_read_input_tokens"]
        )
        output_tokens = usage["output_tokens"]
        reported_cost = data["total_cost_usd"]  # Claude Code's own estimate at API list prices
    else:
        response = get_client_api().messages.create(
            model=model,
            max_tokens=1500,
            system=system,
            messages=[{"role": "user", "content": user_message}],
        )
        text = response.content[0].text
        input_tokens = response.usage.input_tokens
        output_tokens = response.usage.output_tokens
        reported_cost = None  # calculated with cost_usd() instead

    latency_ms = int((time.perf_counter() - start) * 1000)
    return text, latency_ms, input_tokens, output_tokens, reported_cost


def call_model(context: str, question: str) -> tuple[str, int, int, int, float | None]:
    """The agent's call: its own prompt, with the retrieved passages and the question."""
    return call_llm(SYSTEM_PROMPT, f"Passages:\n{context}\n\nQuestion: {question}")


# --- Parsing ---
class ModelOutput(BaseModel):
    """What the prompt asks the model to return."""

    answer: str
    citations: list[Citation]


def parse_output(raw_text: str) -> ModelOutput | None:
    """Turn the model's reply into validated data; None if it isn't valid JSON in our shape."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    try:
        return ModelOutput.model_validate_json(text)
    except ValidationError:
        return None


# --- Main entry point ---
def answer_question(question: str, retriever: Retriever, k: int = 5) -> Answer:
    """Retrieve pages, ask the model, and return a validated Answer. Each call is one Langfuse trace."""
    with langfuse.start_as_current_observation(
        as_type="span", name="answer-question", input={"question": question, "k": k}
    ) as root:
        with langfuse.start_as_current_observation(as_type="span", name="retrieve", input=question) as step:
            pages = retriever.search(question, k=k)
            retrieved_pages = [p.page for p in pages]
            step.update(output={"pages": retrieved_pages})

        with langfuse.start_as_current_observation(
            as_type="generation", name="generate", model=MODEL, input=question
        ) as generation:
            raw_text, latency_ms, input_tokens, output_tokens, reported_cost = call_model(
                build_context(pages), question
            )
            cost = reported_cost if reported_cost is not None else cost_usd(MODEL, input_tokens, output_tokens)
            generation.update(
                output=raw_text,
                usage_details={"input": input_tokens, "output": output_tokens},
                cost_details={"total": cost},
            )

        parsed = parse_output(raw_text)
        text = parsed.answer if parsed else "INVALID_MODEL_OUTPUT"
        root.update(
            output=text,
            metadata={"prompt_version": PROMPT_VERSION, "backend": BACKEND, "retrieved_pages": retrieved_pages},
        )

        return Answer(
            text=text,
            citations=parsed.citations if parsed else [],
            model=MODEL,
            latency_ms=latency_ms,
            cost_usd=cost,
            retrieved_pages=retrieved_pages,
            trace_id=root.trace_id,
        )