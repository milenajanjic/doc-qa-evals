from fastapi.testclient import TestClient

from docqa.api import app

client = TestClient(app)


def test_ask_returns_answer_shape():
    response = client.post("/ask", json={"text": "What was 3M's capex in 2018?"})
    assert response.status_code == 200
    body = response.json()
    assert body["citations"][0]["page"] >= 1
    assert "cost_usd" in body


def test_missing_text_is_rejected():
    response = client.post("/ask", json={})
    assert response.status_code == 422


def test_too_short_question_is_rejected():
    response = client.post("/ask", json={"text": "hi"})
    assert response.status_code == 422
