from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException

load_dotenv()

from docqa.agent import answer_question  # noqa: E402
from docqa.models import Answer, Question  # noqa: E402
from docqa.retrieval import Retriever, load_pages  # noqa: E402

PDF_DIR = Path("data/financebench/pdfs")

app = FastAPI(title="Doc Q&A")


@lru_cache(maxsize=16)
def get_retriever(document: str) -> Retriever:
    """Load and index a document once, then reuse it for later questions."""
    pdf = PDF_DIR / f"{document}.pdf"
    if not pdf.exists():
        raise FileNotFoundError(document)
    return Retriever(load_pages(pdf))


@app.post("/ask", response_model=Answer)
def ask(question: Question) -> Answer:
    try:
        retriever = get_retriever(question.document)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Unknown document: {question.document}") from None
    return answer_question(question.text, retriever)