"""Unit tests for script-based and heuristic language detection."""

import pytest
from app.language import detect_language

def test_detect_arabic_script():
    queries = [
        "ما هي مهارات عبد العليم؟",
        "تواصل مع المهندس",
        "مشاريع الذكاء الاصطناعي",
        "أين درس؟",
    ]
    for q in queries:
        assert detect_language(q) == "ar"

def test_detect_french_accents_and_vocabulary():
    queries = [
        "Quels sont ses projets récents ?",
        "Où a-t-il fait ses études ?",
        "Donne-moi ses compétences en backend et RAG",
        "Parle-moi de son expérience chez Doctome",
    ]
    for q in queries:
        assert detect_language(q) == "fr"

def test_detect_english_vocabulary():
    queries = [
        "What are Abdelalim's key skills?",
        "Tell me about his work at Ericsson",
        "How can I contact him for a job opportunity?",
        "Where did he study computer science?",
    ]
    for q in queries:
        assert detect_language(q) == "en"

def test_client_hint_on_ambiguous_or_neutral_queries():
    # Single proper noun / term ambiguous between EN and FR
    assert detect_language("Ericsson", hint="fr") == "fr"
    assert detect_language("Ericsson", hint="en") == "en"
    assert detect_language("FastAPI Docker", hint="fr") == "fr"
    assert detect_language("FastAPI Docker", hint="en") == "en"

def test_arabic_script_overrides_non_arabic_hint():
    # If the user literally types Arabic characters, it must detect as Arabic even if hint was 'en'
    assert detect_language("ما هي خبرته؟", hint="en") == "ar"
