"""Unit and integration tests for End-to-End Chatbot Pipeline."""

import json
from pathlib import Path
import httpx
import pytest

from app.pipeline import ChatbotPipeline
from app.llm_client import LLMClient
from app.retriever import HaystackBM25Retriever
from app.intent_router import IntentRouter

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

@pytest.fixture
def mock_pipeline():
    captured_payloads = []

    def mock_handler(request: httpx.Request):
        body = json.loads(request.content)
        captured_payloads.append(body)
        # Determine language from messages
        user_msg = body["messages"][-1]["content"]
        if "French" in user_msg:
            ans = '{"answer": "Abdelalim est spécialisé en ingénierie de l\'IA et en backend.", "section": "skills"}'
        elif "Arabic" in user_msg:
            ans = '{"answer": "عبد العليم مهندس ذكاء اصطناعي ومطور بايثون.", "section": "about"}'
        else:
            ans = '{"answer": "Abdelalim worked at Ericsson on RAN automation.", "section": "experience"}'

        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": ans}}]}
        )

    transport = httpx.MockTransport(mock_handler)
    client = LLMClient(api_key="mock-key", transport=transport)
    retriever = HaystackBM25Retriever(data_dir=DATA_DIR)
    router = IntentRouter()

    pipeline = ChatbotPipeline(
        retriever=retriever,
        llm_client=client,
        intent_router=router
    )
    pipeline.captured_payloads = captured_payloads
    return pipeline

def test_pipeline_english_query(mock_pipeline):
    res = mock_pipeline.run("What did Abdelalim do at Ericsson?")
    assert res.language == "en"
    assert res.section == "experience"
    assert "Ericsson" in res.answer
    assert res.error is None

def test_pipeline_french_query(mock_pipeline):
    res = mock_pipeline.run("Quelles sont ses compétences en IA ?")
    assert res.language == "fr"
    assert res.section == "skills"
    assert "spécialisé" in res.answer or "IA" in res.answer
    assert res.error is None

def test_pipeline_arabic_query(mock_pipeline):
    res = mock_pipeline.run("من هو عبد العليم طوم؟")
    assert res.language == "ar"
    assert res.section == "about"
    assert "عبد العليم" in res.answer
    assert res.error is None

def test_pipeline_out_of_scope_fast_path_no_llm_call(mock_pipeline):
    initial_call_count = len(mock_pipeline.captured_payloads)
    # Asking completely out of scope question
    res = mock_pipeline.run("What is the speed of light in vacuum?")
    # Must not call LLM: saves free tier quota and enforces grounding
    assert len(mock_pipeline.captured_payloads) == initial_call_count
    assert res.section == "contact"
    assert "specific information" in res.answer or "a_toum@estin.dz" in res.answer

def test_pipeline_history_passed_to_llm(mock_pipeline):
    history = [
        {"role": "user", "content": "Tell me about his studies."},
        {"role": "assistant", "content": "Abdelalim is studying at ESTIN."}
    ]
    res = mock_pipeline.run("What about his certifications?", history=history)
    assert res.error is None
    # Inspect captured messages payload
    last_payload = mock_pipeline.captured_payloads[-1]
    msgs = last_payload["messages"]
    roles = [m["role"] for m in msgs]
    assert "system" in roles
    assert "assistant" in roles
    assert any("ESTIN" in m["content"] for m in msgs)
