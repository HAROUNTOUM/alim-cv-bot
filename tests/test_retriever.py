"""Unit tests for Haystack BM25 Retriever."""

from pathlib import Path
import pytest
from app.retriever import HaystackBM25Retriever

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

@pytest.fixture(scope="module")
def retriever():
    return HaystackBM25Retriever(data_dir=DATA_DIR, min_score=0.35, top_k=5)

def test_index_size(retriever):
    assert retriever.get_index_size() >= 18

def test_retrieval_english_experience(retriever):
    out = retriever.search("What did Abdelalim do at Ericsson with RAN?", lang="en")
    assert out.has_sufficient_context is True
    assert len(out.results) > 0
    titles = [r.title for r in out.results]
    assert any("Ericsson" in t for t in titles)
    assert out.queried_lang == "en"

def test_retrieval_french_projects(retriever):
    out = retriever.search("Parle-moi de la plateforme DZ Tabib et AgroGold", lang="fr")
    assert out.has_sufficient_context is True
    assert len(out.results) > 0
    titles = [r.title for r in out.results]
    assert any("DZ Tabib" in t or "AgroGold" in t for t in titles)

def test_retrieval_arabic_education(retriever):
    out = retriever.search("ما هي دراسته في مدرسة إستين بجاية؟", lang="ar")
    assert out.has_sufficient_context is True
    assert len(out.results) > 0
    titles = [r.title for r in out.results]
    assert any("ESTIN" in t or "مهندس" in t for t in titles)

def test_retrieval_intent_force_inclusion(retriever):
    # Forced inclusion of contact section
    out = retriever.search("How to reach out", lang="en", intent_section="contact")
    assert out.has_sufficient_context is True
    assert any(r.section_id == "contact" for r in out.results)

def test_out_of_domain_no_context(retriever):
    # Out of domain query should have no matching chunks and insufficient context
    out = retriever.search("formula for computing the gravitational constant in physics", lang="en")
    assert out.has_sufficient_context is False
    assert len(out.results) == 0

def test_cross_language_fallback(retriever):
    # Query with English terms submitted under 'fr' detection:
    # If no French chunks match "Random Forest Baseline", it should fall back to EN chunks
    out = retriever.search("Random Forest baseline 98.26% accuracy", lang="fr")
    assert len(out.results) > 0
    # Cross language fallback should be triggered or find the matching chunk
    assert any("CRBT" in r.title or "Random Forest" in r.content for r in out.results)
