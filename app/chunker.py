"""Markdown Document Chunker.

Splits multilingual Markdown files into discrete, semantically focused chunks.
Extracts front matter, titles, keywords, and computes normalized searchable text.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Any
import re

from app.normalization import normalize_text

@dataclass
class Chunk:
    id: str
    title: str
    content: str
    searchable_text: str
    lang: str
    topic: str
    section_id: str
    source_file: str
    keywords: List[str] = field(default_factory=list)
    word_count: int = 0

def parse_front_matter(raw: str):
    """Extract YAML front matter and body from markdown file."""
    if not raw.startswith("---"):
        return {}, raw
    parts = raw.split("---", 2)
    if len(parts) < 3:
        return {}, raw
    raw_yaml = parts[1].strip()
    body = parts[2].strip()

    meta: Dict[str, Any] = {}
    for line in raw_yaml.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k] = v.strip("'\"")
    return meta, body

def chunk_file(file_path: Path) -> List[Chunk]:
    """Parse a single Markdown file into one or more chunks."""
    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()

    meta, body = parse_front_matter(text)
    lang = meta.get("lang", "en")
    topic = meta.get("topic", "about")
    section_id = meta.get("section_id", "about")
    file_keywords = meta.get("keywords", [])
    if isinstance(file_keywords, str):
        file_keywords = [file_keywords]

    # Split body into sections by # or ## headings
    heading_pattern = re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE)
    matches = list(heading_pattern.finditer(body))

    chunks: List[Chunk] = []

    if not matches:
        # Single chunk fallback
        content = body.strip()
        title = topic.capitalize()
        norm_text = normalize_text(f"{title} {' '.join(file_keywords)} {content}", lang=lang)
        chunk_id = f"{file_path.stem}-0"
        chunks.append(Chunk(
            id=chunk_id,
            title=title,
            content=content,
            searchable_text=norm_text,
            lang=lang,
            topic=topic,
            section_id=section_id,
            source_file=file_path.name,
            keywords=file_keywords,
            word_count=len(content.split())
        ))
        return chunks

    for idx, match in enumerate(matches):
        title = match.group(2).strip()
        start_idx = match.end()
        end_idx = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        section_body = body[start_idx:end_idx].strip()

        # Extract local "Keywords:" line if present in section body
        local_keywords = list(file_keywords)
        lines = section_body.splitlines()
        clean_lines = []
        for line in lines:
            if line.lower().startswith("keywords:"):
                kw_str = line.split(":", 1)[1]
                extracted = [k.strip() for k in kw_str.split(",") if k.strip()]
                local_keywords.extend(extracted)
            else:
                clean_lines.append(line)

        content = f"{match.group(0)}\n" + "\n".join(clean_lines).strip()
        searchable_raw = f"{title}\n{' '.join(local_keywords)}\n{content}"
        norm_text = normalize_text(searchable_raw, lang=lang)
        chunk_id = f"{file_path.stem}-{idx}"

        chunks.append(Chunk(
            id=chunk_id,
            title=title,
            content=content.strip(),
            searchable_text=norm_text,
            lang=lang,
            topic=topic,
            section_id=section_id,
            source_file=file_path.name,
            keywords=local_keywords,
            word_count=len(content.split())
        ))

    return chunks

def load_and_chunk_all(data_dir: Path) -> List[Chunk]:
    """Load all markdown files in data directory and return chunks."""
    all_chunks: List[Chunk] = []
    for md_file in sorted(data_dir.glob("*.md")):
        all_chunks.extend(chunk_file(md_file))
    return all_chunks
