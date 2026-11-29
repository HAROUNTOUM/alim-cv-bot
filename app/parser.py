"""Tolerant JSON Parser and Section Validator.

Extracts structured output {"answer": "...", "section": "..."} from LLM completions.
Enforces:
- Code fence stripping (```json ... ```)
- JSON syntax repair and graceful raw text fallback
- Section ID allowlist validation
- HTML tag stripping (defense against XSS/HTML injection)
- Link filtering against allowed URLs
"""

import json
import re
from typing import Dict, Optional, Set, Tuple

# HTML tag stripper
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")

# Link pattern: [text](url)
MARKDOWN_LINK_PATTERN = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")

# Allowed external links
ALLOWED_URLS = {
    "https://linkedin.com/in/toumabdelalim",
    "https://www.linkedin.com/in/toumabdelalim",
    "https://linkedin.com/in/toum-abdelalim-301726252/",
    "https://www.linkedin.com/in/toum-abdelalim-301726252/",
    "https://github.com/HAROUNTOUM",
    "mailto:a_toum@estin.dz",
    "github.com/HAROUNTOUM",
    "linkedin.com/in/toumabdelalim",
    "linkedin.com/in/toum-abdelalim-301726252",
    "github.com/HAROUNTOUM/dztabib",
    "github.com/HAROUNTOUM/estin.dz",
    "github.com/HAROUNTOUM/agro_tech",
}

def sanitize_text(text: str) -> str:
    """Strip HTML tags and sanitize markdown links."""
    if not text:
        return ""
    # Strip HTML tags
    cleaned = HTML_TAG_PATTERN.sub("", text)

    # Sanitize markdown links: if URL is not allowed, keep only anchor text
    def replace_link(match):
        label = match.group(1)
        url = match.group(2).strip()
        # Allow internal anchors e.g. #contact or known portfolio URLs
        if url.startswith("#") or any(allowed in url for allowed in ALLOWED_URLS):
            return match.group(0)
        return label

    cleaned = MARKDOWN_LINK_PATTERN.sub(replace_link, cleaned)
    return cleaned.strip()

def parse_llm_response(
    raw_response: str,
    allowed_sections: Set[str]
) -> Tuple[str, Optional[str]]:
    """Parse LLM output tolerantly.

    Returns:
        (answer_text, validated_section_id_or_none)
    Guaranteed never to raise an unhandled exception.
    """
    if not raw_response or not raw_response.strip():
        return ("", None)

    cleaned = raw_response.strip()

    # 1. Strip markdown code fences if wrapped
    if cleaned.startswith("```"):
        # Match ```json ... ``` or ``` ... ```
        fence_match = re.search(r"^```(?:json)?\s*([\s\S]*?)\s*```$", cleaned, re.MULTILINE)
        if fence_match:
            cleaned = fence_match.group(1).strip()
        else:
            # Strip leading and trailing backtick lines
            cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
            cleaned = re.sub(r"```$", "", cleaned).strip()

    # 2. Attempt JSON parsing
    parsed_json = None
    try:
        parsed_json = json.loads(cleaned)
    except Exception:
        # Try to locate a JSON object inside the text if extra commentary is present
        brace_match = re.search(r"(\{[\s\S]*\})", cleaned)
        if brace_match:
            try:
                parsed_json = json.loads(brace_match.group(1))
            except Exception:
                pass

    if isinstance(parsed_json, dict):
        raw_answer = str(parsed_json.get("answer", "")).strip()
        raw_section = parsed_json.get("section")
        
        # Validate section against allowlist
        validated_section = None
        if isinstance(raw_section, str):
            section_clean = raw_section.strip().lower().lstrip("#")
            if section_clean in allowed_sections:
                validated_section = section_clean

        safe_answer = sanitize_text(raw_answer or cleaned)
        return (safe_answer, validated_section)

    # 3. Fallback: Treat the raw response as text answer with null section
    safe_answer = sanitize_text(cleaned)
    return (safe_answer, None)
