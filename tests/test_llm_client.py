"""Unit tests for LLM Client fallback chain using mock HTTP transports."""

import json
import httpx
import pytest
from app.llm_client import LLMClient, STATIC_FALLBACKS

def test_successful_primary_call():
    def handler(request: httpx.Request):
        assert request.headers["Authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        assert body["model"] == "deepseek/deepseek-chat:free"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"answer": "Test answer", "section": "about"}'}}]
            }
        )

    transport = httpx.MockTransport(handler)
    client = LLMClient(
        api_key="test-key",
        primary_model="deepseek/deepseek-chat:free",
        fallback_models=["meta-llama/llama-3.3-70b-instruct:free"],
        transport=transport
    )

    content, model_used, error = client.generate([{"role": "user", "content": "Hi"}], lang="en")
    assert error is None
    assert model_used == "deepseek/deepseek-chat:free"
    assert "Test answer" in content

def test_fallback_on_429_rate_limit():
    calls = []

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        model = body["model"]
        calls.append(model)
        # Fail primary model attempts with 429
        if model == "deepseek/deepseek-chat:free":
            return httpx.Response(429, json={"error": "Rate limit exceeded"})
        # Fallback model succeeds
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": '{"answer": "Fallback success", "section": "skills"}'}}]
            }
        )

    transport = httpx.MockTransport(handler)
    client = LLMClient(
        api_key="test-key",
        primary_model="deepseek/deepseek-chat:free",
        fallback_models=["meta-llama/llama-3.3-70b-instruct:free"],
        transport=transport
    )

    content, model_used, error = client.generate([{"role": "user", "content": "Skills?"}], lang="fr")
    assert error is None
    assert model_used == "meta-llama/llama-3.3-70b-instruct:free"
    assert "Fallback success" in content
    # Primary model was attempted twice (initial + 1 retry) before fallback
    assert calls.count("deepseek/deepseek-chat:free") == 2
    assert "meta-llama/llama-3.3-70b-instruct:free" in calls

def test_all_models_fail_triggers_static_fallback():
    def handler(request: httpx.Request):
        return httpx.Response(503, json={"error": "Service Unavailable"})

    transport = httpx.MockTransport(handler)
    client = LLMClient(
        api_key="test-key",
        primary_model="deepseek/deepseek-chat:free",
        fallback_models=["meta-llama/llama-3.3-70b-instruct:free"],
        transport=transport
    )

    content, model_used, error = client.generate([{"role": "user", "content": "Hi"}], lang="ar")
    assert model_used is None
    assert error == "upstream_unavailable"
    # Static arabic fallback returned
    assert "يشهد المساعد" in content or "a_toum@estin.dz" in content

def test_unconfigured_api_key_returns_static_message():
    client = LLMClient(api_key="")
    content, model_used, error = client.generate([{"role": "user", "content": "Hi"}], lang="en")
    assert model_used is None
    assert error == "unconfigured"
    assert "a_toum@estin.dz" in content
