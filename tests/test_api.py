"""Integration tests for FastAPI application (/chat and /health endpoints)."""

from pathlib import Path
import json
import httpx
import pytest
from fastapi.testclient import TestClient

from app.api import create_app
from app.pipeline import ChatbotPipeline
from app.llm_client import LLMClient
from app.retriever import HaystackBM25Retriever
from app.intent_router import IntentRouter
from app.rate_limiter import RateLimiter

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

@pytest.fixture
def client():
    # Mock LLM Client transport
    def mock_handler(request: httpx.Request):
        body = json.loads(request.content)
        user_msg = body["messages"][-1]["content"]
        if "Ericsson" in user_msg:
            ans = '{"answer": "Abdelalim worked at Ericsson on RAN automation.", "section": "experience"}'
        elif "compétences" in user_msg.lower():
            ans = '{"answer": "Il maîtrise Python, FastAPI et Docker.", "section": "skills"}'
        elif "hire" in user_msg.lower() or "upwork" in user_msg.lower():
            ans = '{"answer": "You can hire Abdelalim on Upwork and freelance platforms.", "section": "contact"}'
        else:
            ans = '{"answer": "Abdelalim is a full-stack AI engineer.", "section": "about"}'
        return httpx.Response(200, json={"choices": [{"message": {"content": ans}}]})

    transport = httpx.MockTransport(mock_handler)
    mock_llm = LLMClient(api_key="mock-test-key", transport=transport)
    retriever = HaystackBM25Retriever(data_dir=DATA_DIR)
    router = IntentRouter()

    pipeline = ChatbotPipeline(
        retriever=retriever,
        llm_client=mock_llm,
        intent_router=router
    )
    limiter = RateLimiter(requests_per_minute=5, daily_cap=20)
    app = create_app(pipeline=pipeline, rate_limiter=limiter)
    return TestClient(app)

def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["index_size"] >= 18
    assert data["llm_configured"] is True

def test_chat_successful_query(client):
    payload = {
        "message": "What did Abdelalim do at Ericsson?",
        "history": [],
        "language_hint": "en"
    }
    resp = client.post("/chat", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert "Ericsson" in data["answer"]
    assert data["section"] == "experience"
    assert data["language"] == "en"
    assert data["error"] is None

def test_chat_french_query(client):
    payload = {
        "message": "Quelles sont ses compétences ?",
        "history": [],
        "language_hint": "fr"
    }
    resp = client.post("/chat", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["section"] == "skills"
    assert data["language"] == "fr"

def test_chat_message_length_validation(client):
    # Message > 500 characters should return 422
    payload = {
        "message": "x" * 501,
        "history": []
    }
    resp = client.post("/chat", json=payload)
    assert resp.status_code == 422

def test_chat_empty_message_validation(client):
    payload = {
        "message": "",
        "history": []
    }
    resp = client.post("/chat", json=payload)
    assert resp.status_code == 422

def test_chat_rate_limiting_per_ip(client):
    # Rate limit is set to 5 per minute in fixture
    client_headers = {"X-Forwarded-For": "198.51.100.42"}
    payload = {"message": "Hello", "language_hint": "en"}

    # First 5 requests succeed
    for _ in range(5):
        resp = client.post("/chat", json=payload, headers=client_headers)
        assert resp.status_code == 200
        assert resp.json()["error"] is None

    # 6th request is rate limited
    resp_limit = client.post("/chat", json=payload, headers=client_headers)
    assert resp_limit.status_code == 200
    data = resp_limit.json()
    assert data["error"] == "rate_limited"
    assert "visitor traffic" in data["answer"].lower()
    assert data["section"] == "contact"

def test_chat_history_bounded(client):
    # Send 10 history items, should only keep last 5 without error
    history = [{"role": "user", "content": f"Turn {i}"} for i in range(10)]
    payload = {
        "message": "Tell me more",
        "history": history
    }
    resp = client.post("/chat", json=payload)
    assert resp.status_code == 200
    assert resp.json()["error"] is None

def test_chat_payload_size_limit(client):
    # Giant payload exceeding 10 KB
    huge_data = {"message": "Hello", "history": [{"role": "user", "content": "A" * 12000}]}
    resp = client.post("/chat", json=huge_data)
    # Exceeds max body bytes
    assert resp.status_code in {413, 422}

def test_chat_freelance_intent_routing(client):
    payload = {
        "message": "Where can I hire Abdelalim on Upwork, Fiverr, or Mostaql?",
        "history": [],
        "language_hint": "en"
    }
    resp = client.post("/chat", json=payload)
    assert resp.status_code == 200
    data = resp.json()
    assert data["section"] == "contact"
