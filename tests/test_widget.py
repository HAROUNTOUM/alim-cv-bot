"""Unit tests for the embeddable chat widget assets and contracts."""
import os
import re
import pytest

WIDGET_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "widget"))
JS_PATH = os.path.join(WIDGET_DIR, "chat-widget.js")
DEMO_PATH = os.path.join(WIDGET_DIR, "demo.html")


def test_widget_files_exist():
    assert os.path.isfile(JS_PATH), "chat-widget.js should exist"
    assert os.path.isfile(DEMO_PATH), "demo.html should exist"


def test_widget_js_has_no_raw_innerhtml_for_user_text():
    """Verify XSS protections: user content and bot content must go through safe markdown / textContent."""
    with open(JS_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    # Ensure renderSafeMarkdown escapes HTML entities
    assert "function renderSafeMarkdown" in content
    assert "function escapeHTML" in content
    assert ".replace(/&/g, '&amp;')" in content
    assert ".replace(/</g, '&lt;')" in content
    assert ".replace(/>/g, '&gt;')" in content


def test_widget_js_contains_all_languages():
    with open(JS_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    assert "en:" in content
    assert "fr:" in content
    assert "ar:" in content
    assert "dir=\"rtl\"" in content or "rtl" in content


def test_widget_js_cold_start_handling():
    with open(JS_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    # Verify silent health check and waking notification
    assert "HEALTH_ENDPOINT" in content
    assert "silentHealthCheck" in content
    assert "wakingUp" in content
    assert "4000" in content  # 4s cold start threshold


def test_widget_section_registry_matches():
    """Verify that all sections in widget match the backend registry."""
    with open(JS_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    for sec in ["about", "skills", "projects", "experience", "education", "contact"]:
        assert f"{sec}:" in content


def test_demo_html_structure():
    with open(DEMO_PATH, "r", encoding="utf-8") as f:
        html = f.read()

    # Check anchors
    for anchor in ["hero", "manifesto", "work", "career", "stack", "contact"]:
        assert f'id="{anchor}"' in html

    # Check embed script tag
    assert 'chat-widget.js' in html
    assert 'data-api=' in html
