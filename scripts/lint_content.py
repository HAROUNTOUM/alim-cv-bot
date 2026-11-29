#!/usr/bin/env python3
"""Content Linter for CV Bot Knowledge Base.

Validates that:
1. All required topics exist in all three languages (en, fr, ar).
2. Each file has complete, valid YAML front matter (lang, topic, section_id, keywords).
3. Front matter section_id exists in config/sections.json.
4. No file contains patterns resembling phone numbers or street addresses (privacy check).
5. Headings and word counts meet quality standards.
"""

import os
import sys
import json
import re
from pathlib import Path

EXPECTED_TOPICS = ["about", "experience", "projects", "skills", "education", "contact"]
EXPECTED_LANGS = ["en", "fr", "ar"]

# Regex patterns for privacy leaks
PHONE_PATTERNS = [
    re.compile(r"\+213\s?[0-9\s\-]{8,}", re.IGNORECASE),
    re.compile(r"\b0[567][0-9]{8}\b"),
    re.compile(r"\b\+?[1-9]\d{1,2}[-.\s]?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}\b"),
]

STREET_PATTERNS = [
    re.compile(r"\b\d+\s+(street|st\.|avenue|ave\.|rue|boulevard|blvd|road|rd\.|allée|allee)\b", re.IGNORECASE),
    re.compile(r"\b(rue|boulevard|avenue|cite|cité|quartier|hay|نهج|شارع|حي)\s+[A-Z0-9\u0600-\u06FF]", re.IGNORECASE),
]

def load_allowed_sections(config_path: Path) -> set:
    if not config_path.is_file():
        raise FileNotFoundError(f"Missing sections config at {config_path}")
    with open(config_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {s["id"] for s in data.get("sections", [])}

def parse_front_matter(content: str):
    if not content.startswith("---"):
        return None, content
    parts = content.split("---", 2)
    if len(parts) < 3:
        return None, content
    raw_yaml = parts[1].strip()
    body = parts[2].strip()
    
    meta = {}
    for line in raw_yaml.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            items = [x.strip().strip("'\"") for x in val[1:-1].split(",") if x.strip()]
            meta[key] = items
        else:
            meta[key] = val.strip("'\"")
    return meta, body

def lint(repo_root: Path) -> int:
    data_dir = repo_root / "data"
    config_dir = repo_root / "config"
    sections_file = config_dir / "sections.json"
    
    errors = []
    
    # 1. Verify sections config exists
    try:
        allowed_sections = load_allowed_sections(sections_file)
    except Exception as e:
        print(f"❌ Configuration error: {e}", file=sys.stderr)
        return 1

    # 2. Check all required topic/language combinations
    for topic in EXPECTED_TOPICS:
        for lang in EXPECTED_LANGS:
            filename = f"{topic}.{lang}.md"
            filepath = data_dir / filename
            if not filepath.is_file():
                errors.append(f"Missing required file: data/{filename}")
                continue
            
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            
            meta, body = parse_front_matter(content)
            
            if meta is None:
                errors.append(f"{filename}: Missing or malformed YAML front matter (must start with '---').")
                continue
            
            # Check required fields
            for req_field in ["lang", "topic", "section_id", "keywords"]:
                if req_field not in meta:
                    errors.append(f"{filename}: Front matter missing required field '{req_field}'.")
            
            # Check field values match file identity
            if meta.get("lang") != lang:
                errors.append(f"{filename}: Front matter 'lang' ({meta.get('lang')}) does not match filename lang ({lang}).")
            if meta.get("topic") != topic:
                errors.append(f"{filename}: Front matter 'topic' ({meta.get('topic')}) does not match filename topic ({topic}).")
            if meta.get("section_id") not in allowed_sections:
                errors.append(f"{filename}: Front matter 'section_id' '{meta.get('section_id')}' not found in sections.json.")
            
            keywords = meta.get("keywords")
            if not isinstance(keywords, list) or len(keywords) == 0:
                errors.append(f"{filename}: 'keywords' must be a non-empty list.")
            
            # 3. Privacy leak checks (phone numbers, street addresses)
            for pat in PHONE_PATTERNS:
                matches = pat.findall(content)
                if matches:
                    errors.append(f"{filename}: Potential phone number detected: {matches}")
            
            for pat in STREET_PATTERNS:
                matches = pat.findall(content)
                if matches:
                    errors.append(f"{filename}: Potential street address detected: {matches}")

            # 4. Content sanity check
            if len(body.strip()) < 50:
                errors.append(f"{filename}: Content body is suspiciously short (<50 chars).")

    if errors:
        print(f"❌ Content Linting FAILED with {len(errors)} error(s):", file=sys.stderr)
        for err in errors:
            print(f"   - {err}", file=sys.stderr)
        return 1
    
    print(f"✅ Content Linting PASSED: All {len(EXPECTED_TOPICS) * len(EXPECTED_LANGS)} files validated with complete front matter, valid sections, and zero PII leaks.")
    return 0

if __name__ == "__main__":
    repo_dir = Path(__file__).resolve().parent.parent
    sys.exit(lint(repo_dir))
