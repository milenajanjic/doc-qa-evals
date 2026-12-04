from fastapi.testclient import TestClient

import docqa.api as api
from docqa.models import Answer, Citation

client = TestClient(api.app)


def fake_answer(question: str, retriever: object, k: int = 5) -> Answer:
    return Answer(
        text="$1,577 million",
        citations=[Citation(document="3M_2018_10K", page=49, passage="(1,577)")],
        model="fake",
        latency_ms=1,
        cost_usd=0.0,
    )


def test_ask_returns_answer(monkeypatch):
    monkeypatch.setattr(api, "get_retriever", lambda document: object())
    monkeypatch.setattr(api, "answer_question", fake_answer)
    response = client.post("/ask", json={"text": "What was 3M's capex?", "document": "3M_2018_10K"})
    assert response.status_code == 200
    body = response.json()
    assert body["citations"][0]["page"] == 49
    assert body["model"] == "fake"


def test_unknown_document_returns_404(monkeypatch):
    def missing(document: str):
        raise FileNotFoundError(document)

    monkeypatch.setattr(api, "get_retriever", missing)
    response = client.post("/ask", json={"text": "What was 3M's capex?", "document": "NOPE"})
    assert response.status_code == 404


def test_missing_text_is_rejected():
    response = client.post("/ask", json={"document": "3M_2018_10K"})
    assert response.status_code == 422


def test_too_short_question_is_rejected():
    response = client.post("/ask", json={"text": "hi", "document": "3M_2018_10K"})
    assert response.status_code == 422