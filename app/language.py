"""Language Detection Module.

Fast, zero-dependency language detector supporting English, French, and Arabic.
Combines:
1. Unicode script detection for Arabic.
2. Distinctive orthography (accents) and vocabulary heuristics for French vs English.
3. Client hint fallback when input is ambiguous or language-neutral (proper nouns, single-word queries).
"""

import re
from typing import Optional

ARABIC_REGEX = re.compile(r"[\u0600-\u06FF]")
FRENCH_ACCENTS = re.compile(r"[éèêëàâäôöûüùîïç]", re.IGNORECASE)

FRENCH_STOPWORDS = {
    "le", "la", "les", "des", "du", "un", "une", "est", "sont", "pour", "dans",
    "avec", "qui", "que", "quoi", "ce", "cette", "ces", "sur", "vous", "nous",
    "je", "tu", "il", "elle", "ils", "elles", "mon", "son", "sa", "ses", "au",
    "aux", "par", "comment", "quel", "quelle", "quels", "quelles", "ou", "quand",
    "pourquoi", "formation", "competences", "experience", "projets", "travail"
}

ENGLISH_STOPWORDS = {
    "the", "is", "are", "and", "or", "for", "in", "with", "who", "what", "where",
    "when", "why", "how", "you", "your", "he", "his", "she", "her", "they",
    "their", "about", "can", "does", "do", "did", "tell", "me", "show", "give",
    "skills", "projects", "education", "experience", "work", "background"
}

def detect_language(text: str, hint: Optional[str] = None) -> str:
    """Detect language as 'ar', 'fr', or 'en'.

    If hint is provided ('ar', 'fr', 'en') and detection is ambiguous or text has no
    conclusive markers, the hint is preferred.
    """
    if not text or not text.strip():
        if hint in {"ar", "fr", "en"}:
            return hint
        return "en"

    cleaned = text.strip()

    # 1. Arabic script detection: if significant Arabic characters are present
    arabic_chars = len(ARABIC_REGEX.findall(cleaned))
    if arabic_chars > 0:
        return "ar"

    # 2. French accent detection: strong positive signal for French
    if FRENCH_ACCENTS.search(cleaned):
        return "fr"

    # 3. Word token matching for French vs English
    tokens = [w.lower().strip("?,!.:;'\"()[]{}") for w in cleaned.split()]
    fr_score = sum(1 for t in tokens if t in FRENCH_STOPWORDS)
    en_score = sum(1 for t in tokens if t in ENGLISH_STOPWORDS)

    if fr_score > en_score:
        return "fr"
    if en_score > fr_score:
        return "en"

    # 4. Ambiguity handling: if tie or 0-0, use client hint if valid
    if hint in {"en", "fr", "ar"}:
        return hint

    # Default fallback
    return "en"
