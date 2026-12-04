from fastapi import FastAPI

from docqa.models import Answer, Citation, Question

app = FastAPI(title="Doc Q&A")


@app.post("/ask", response_model=Answer)
def ask(question: Question) -> Answer:
    return Answer(
        text="Placeholder answer",
        citations=[Citation(document="example.pdf", page=1, passage="...")],
        model="none",
        latency_ms=0,
        cost_usd=0.0,
    )
