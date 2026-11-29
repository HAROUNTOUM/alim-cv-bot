"""Text Normalization Module for Multilingual Retrieval.

Applied symmetrically to both documents at indexing time and user queries at search time.
Supports:
- Universal: NFKC Unicode normalization, lowercase, punctuation and whitespace cleanup.
- French: Accent removal, apostrophe elision handling (l', d', qu', etc.).
- Arabic: Diacritics (tashkeel) removal, tatweel removal, alef/ya/ta-marbuta unification,
  definite article ('ال') normalization, and light possessive suffix stemming.
- Stopwords filtering for query cleaning to prevent false positive BM25 matches.
"""

import re
import unicodedata
from typing import Set

# Arabic Unicode Constants
TASHKEEL = re.compile(r"[\u064B-\u0652\u0670]")  # Fatha, Damma, Kasra, Sukun, Shadda, Tanween
TATWEEL = re.compile(r"\u0640")  # Kashida / Tatweel

# French apostrophe elisions: l', d', qu', c', j', m', t', s', n'
FR_ELISIONS = re.compile(r"\b(l|d|qu|c|j|m|t|s|n)['’]", re.IGNORECASE)

STOPWORDS_EN: Set[str] = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an", "and",
    "any", "are", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "did", "do", "does", "doing", "don",
    "down", "during", "each", "few", "for", "from", "further", "had", "has", "have",
    "having", "he", "her", "here", "hers", "herself", "him", "himself", "his", "how",
    "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me", "more", "most",
    "my", "myself", "no", "nor", "not", "now", "of", "off", "on", "once", "only", "or",
    "other", "our", "ours", "ourselves", "out", "over", "own", "s", "same", "she",
    "should", "so", "some", "such", "t", "than", "that", "the", "their", "theirs",
    "them", "themselves", "then", "there", "these", "they", "this", "those", "through",
    "to", "too", "under", "until", "up", "very", "was", "we", "were", "what", "when",
    "where", "which", "while", "who", "whom", "why", "will", "with", "won", "you", "your"
}

STOPWORDS_FR: Set[str] = {
    "a", "au", "aux", "avec", "ce", "ces", "cet", "cette", "dans", "de", "des",
    "du", "elle", "en", "est", "et", "ete", "etre", "il", "ils", "je", "la", "le",
    "les", "leur", "leurs", "lui", "mais", "me", "mon", "mes", "ne", "nos", "notre",
    "nous", "on", "ont", "ou", "par", "pas", "pour", "qu", "que", "qui", "sa", "se",
    "ses", "son", "sont", "sur", "te", "tes", "toi", "ton", "tu", "un", "une", "vos",
    "votre", "vous", "c", "d", "j", "l", "m", "n", "s", "t", "y", "quel", "quelle",
    "quels", "quelles", "comment", "pourquoi", "quand"
}

STOPWORDS_AR: Set[str] = {
    "في", "من", "الى", "إلى", "على", "عن", "مع", "هذا", "هذه", "ذلك", "تلك", "هو",
    "هي", "هم", "هن", "نحن", "انا", "أنا", "انت", "أنت", "انتم", "أنتم", "كان", "كانت",
    "يكون", "ما", "ماذا", "لماذا", "كيف", "اين", "أين", "متى", "هل", "كم", "كل", "بعض",
    "غير", "سوف", "قد", "ثم", "او", "أو", "ام", "أم", "لا", "لن", "لم", "ليس", "ليست"
}

def normalize_general(text: str) -> str:
    """Universal normalization: NFKC, lowercase, collapse whitespace."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = text.lower()
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def strip_accents(text: str) -> str:
    """Decompose Unicode and strip combining diacritical marks."""
    nfkd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfkd if unicodedata.category(c) != "Mn")

def normalize_french(text: str) -> str:
    """Normalize French text: strip accents and detach apostrophe elisions."""
    text = normalize_general(text)
    # Detach elisions: e.g. "l'ingenieur" -> "ingenieur", "d'experience" -> "experience"
    text = FR_ELISIONS.sub(r"\1 ", text)
    # Remove accents: é -> e, à -> a, ç -> c, etc.
    text = strip_accents(text)
    # Replace non-alphanumeric punctuation with spaces except hyphens inside words
    text = re.sub(r"[^\w\s\-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def normalize_arabic(text: str) -> str:
    """Normalize Arabic text: strip diacritics, tatweel, unify letters, normalize 'ال' and light possessives."""
    text = normalize_general(text)
    # Remove tashkeel (diacritics) and tatweel
    text = TASHKEEL.sub("", text)
    text = TATWEEL.sub("", text)
    
    # Unify Alef variants: أ, إ, آ, ٱ -> ا
    text = re.sub(r"[أإآٱ]", "ا", text)
    # Unify Ya and Alef Maqsura: ى -> ي
    text = re.sub(r"ى", "ي", text)
    # Unify Ta Marbuta: ة -> ه
    text = re.sub(r"ة", "ه", text)
    
    # Remove standard punctuation and non-Arabic/non-alphanumeric symbols
    text = re.sub(r"[^\w\s]", " ", text)
    
    tokens = text.split()
    normalized_tokens = []
    for token in tokens:
        # Strip definite article "ال" if length >= 4
        if token.startswith("ال") and len(token) >= 4:
            token = token[2:]
        # Light stemming for possessive suffixes attached to feminine nouns:
        # e.g. خبرته -> خبره, دراسته -> دراسه, مهارته -> مهاره
        if token.endswith("ته") and len(token) >= 5:
            token = token[:-2] + "ه"
        elif token.endswith("تها") and len(token) >= 6:
            token = token[:-3] + "ه"
        elif token.endswith("تك") and len(token) >= 5:
            token = token[:-2] + "ه"
        elif token.endswith("تنا") and len(token) >= 6:
            token = token[:-3] + "ه"
        elif token.endswith("تهم") and len(token) >= 6:
            token = token[:-3] + "ه"
        
        normalized_tokens.append(token)
    
    text = " ".join(normalized_tokens)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def normalize_english(text: str) -> str:
    """Normalize English text."""
    text = normalize_general(text)
    text = strip_accents(text)
    # Detach contractions: e.g. "it's" -> "it s", "abdelalim's" -> "abdelalim s"
    text = re.sub(r"['’]s\b", " s", text)
    text = re.sub(r"[^\w\s\-]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def normalize_text(text: str, lang: str = "en", filter_stopwords: bool = False) -> str:
    """Unified entrypoint for text normalization based on language."""
    if not text:
        return ""
    lang = (lang or "en").lower().strip()
    if lang == "ar":
        cleaned = normalize_arabic(text)
        stopwords = STOPWORDS_AR
    elif lang == "fr":
        cleaned = normalize_french(text)
        stopwords = STOPWORDS_FR
    else:
        cleaned = normalize_english(text)
        stopwords = STOPWORDS_EN

    if filter_stopwords:
        tokens = cleaned.split()
        substantive = [t for t in tokens if t not in stopwords]
        # Only use filtered substantive tokens if at least one remains
        if substantive:
            return " ".join(substantive)

    return cleaned
