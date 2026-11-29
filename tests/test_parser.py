"""Unit tests for tolerant JSON parsing, section validation, and sanitization."""

import pytest
from app.parser import parse_llm_response, sanitize_text

ALLOWED_SECTIONS = {"about", "experience", "projects", "skills", "education", "contact"}

def test_parse_valid_json():
    raw = '{"answer": "Abdelalim interned at Ericsson working on RAN integration.", "section": "experience"}'
    ans, sec = parse_llm_response(raw, ALLOWED_SECTIONS)
    assert ans == "Abdelalim interned at Ericsson working on RAN integration."
    assert sec == "experience"

def test_parse_json_wrapped_in_markdown_fences():
    raw = """```json
{"answer": "Il maîtrise Python, FastAPI et Django.", "section": "skills"}
```"""
    ans, sec = parse_llm_response(raw, ALLOWED_SECTIONS)
    assert ans == "Il maîtrise Python, FastAPI et Django."
    assert sec == "skills"

def test_parse_invalid_section_coerces_to_none():
    raw = '{"answer": "He studied at ESTIN.", "section": "random_fake_section"}'
    ans, sec = parse_llm_response(raw, ALLOWED_SECTIONS)
    assert ans == "He studied at ESTIN."
    assert sec is None

def test_parse_section_with_hash():
    raw = '{"answer": "Here is how to reach out.", "section": "#contact"}'
    ans, sec = parse_llm_response(raw, ALLOWED_SECTIONS)
    assert sec == "contact"

def test_parse_malformed_json_fallback_to_raw_text():
    raw = "Abdelalim is a full stack and AI engineer. (Note: output was not JSON)"
    ans, sec = parse_llm_response(raw, ALLOWED_SECTIONS)
    assert "Abdelalim is a full stack" in ans
    assert sec is None

def test_strip_html_tags_defense():
    raw = '{"answer": "Abdelalim built <script>alert(1)</script> an automated reservation system.", "section": "projects"}'
    ans, sec = parse_llm_response(raw, ALLOWED_SECTIONS)
    assert "<script>" not in ans
    assert "</script>" not in ans
    assert "automated reservation system" in ans

def test_markdown_link_sanitization():
    # Allowed links preserved
    text = "Visit my [LinkedIn](https://linkedin.com/in/toumabdelalim) or [Untrusted](https://malicious-site.com/steal)"
    sanitized = sanitize_text(text)
    assert "[LinkedIn](https://linkedin.com/in/toumabdelalim)" in sanitized
    assert "https://malicious-site.com" not in sanitized
    assert "Untrusted" in sanitized
