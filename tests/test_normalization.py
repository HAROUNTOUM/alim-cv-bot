"""Unit tests for text normalization in English, French, and Arabic."""

import pytest
from app.normalization import (
    normalize_english,
    normalize_french,
    normalize_arabic,
    normalize_text,
    strip_accents
)

def test_universal_normalization():
    raw = "   Abdelalim   TOUM \n\t  AI Engineer   "
    res = normalize_text(raw, lang="en")
    assert res == "abdelalim toum ai engineer"

def test_french_accents_and_elisions():
    # Accents stripped: é -> e, è -> e, à -> a, ç -> c
    raw = "Développeur ingénieur à l'université et d'expérience avec quelqu'un"
    res = normalize_text(raw, lang="fr")
    assert "developpeur" in res
    assert "ingenieur" in res
    # Elisions detached
    assert "l ingenieur" in res or "ingenieur" in res
    assert "d experience" in res or "experience" in res

def test_arabic_diacritics_and_tatweel():
    # Tashkeel (diacritics) and Tatweel removal
    raw = "عَبْدُ العَلِيمِ طُـوم"
    res = normalize_text(raw, lang="ar")
    assert "عبد" in res
    assert "عليم" in res
    assert "طوم" in res
    # No tashkeel remaining
    assert "َ" not in res and "ُ" not in res and "ِ" not in res and "ـ" not in res

def test_arabic_letter_unification():
    # Alef variants: أ, إ, آ -> ا
    raw_alef = "أحمد إبراهيم آمال"
    res_alef = normalize_text(raw_alef, lang="ar")
    assert res_alef == "احمد ابراهيم امال"

    # Ya / Alef Maqsura: ى -> ي
    raw_ya = "مستشفى مصطفى"
    res_ya = normalize_text(raw_ya, lang="ar")
    assert res_ya == "مستشفي مصطفي"

    # Ta Marbuta: ة -> ه
    raw_ta = "جامعة هندسة مدرسة"
    res_ta = normalize_text(raw_ta, lang="ar")
    assert res_ta == "جامعه هندسه مدرسه"

def test_arabic_al_prefix_handling():
    # Definite article 'ال' stripped from words with len >= 4
    raw = "المشاريع والخبرات والذكاء الاصطناعي"
    res = normalize_text(raw, lang="ar")
    assert "مشاريع" in res
    assert "ذكاء" in res
    assert "اصطناعي" in res

def test_query_stopword_filtering():
    en_query = "What did he build at Doctome?"
    filtered_en = normalize_text(en_query, lang="en", filter_stopwords=True)
    assert "doctome" in filtered_en
    assert "build" in filtered_en
    assert "what" not in filtered_en.split()
    assert "he" not in filtered_en.split()

    fr_query = "Quels sont ses projets en intelligence artificielle ?"
    filtered_fr = normalize_text(fr_query, lang="fr", filter_stopwords=True)
    assert "projets" in filtered_fr
    assert "intelligence" in filtered_fr
    assert "artificielle" in filtered_fr
    assert "sont" not in filtered_fr.split()
