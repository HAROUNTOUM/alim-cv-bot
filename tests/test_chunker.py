"""Unit tests for Markdown chunking and metadata extraction."""

from pathlib import Path
import pytest
from app.chunker import chunk_file, load_and_chunk_all

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

def test_load_all_chunks():
    chunks = load_and_chunk_all(DATA_DIR)
    assert len(chunks) > 0
    # Every chunk must have required attributes
    for c in chunks:
        assert c.id
        assert c.title
        assert c.content
        assert c.searchable_text
        assert c.lang in {"en", "fr", "ar"}
        assert c.topic in {"about", "experience", "projects", "skills", "education", "contact"}
        assert c.section_id
        assert c.source_file.endswith(".md")
        assert c.word_count > 20

def test_chunking_experience_en():
    exp_file = DATA_DIR / "experience.en.md"
    chunks = chunk_file(exp_file)
    assert len(chunks) >= 4  # Ericsson, Doctome, Freelance, CRBT
    titles = [c.title for c in chunks]
    assert any("Ericsson" in t for t in titles)
    assert any("Doctome" in t for t in titles)
    assert any("CRBT" in t for t in titles)

def test_chunking_keywords_inclusion():
    contact_file = DATA_DIR / "contact.en.md"
    chunks = chunk_file(contact_file)
    assert len(chunks) >= 1
    # Check that keywords from front matter or keyword line are in searchable text
    c = chunks[0]
    assert "contact" in c.searchable_text
    assert "email" in c.searchable_text
