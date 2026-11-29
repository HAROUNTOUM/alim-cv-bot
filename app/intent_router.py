"""Intent Router Module.

Matches incoming queries against multilingual intent rules defined in config/intents.json.
Identifies high-confidence intent targets (contact, projects, skills, experience, education, about).
Uses keyword specificity ranking so specific entities (e.g. 'crbt', 'ericsson', 'dztabib')
take precedence over generic terms.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from app.normalization import normalize_text

class IntentRouter:
    def __init__(self, config_path: Optional[Path] = None):
        if config_path is None:
            config_path = Path(__file__).resolve().parent.parent / "config" / "intents.json"
        self.config_path = config_path
        self.intents: List[Dict] = []
        self._load_config()

    def _load_config(self):
        with open(self.config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self.intents = data.get("intents", [])

    def route(self, query: str, lang: str = "en") -> Optional[str]:
        """Match query against keyword rules for the detected or specified language.

        Returns the section_id with the highest specificity match, or None.
        """
        if not query or not query.strip():
            return None

        norm_query = normalize_text(query, lang=lang)
        query_words = set(norm_query.split())

        matches: List[Tuple[int, str]] = []  # (priority_weight, section_id)

        for intent in self.intents:
            section_id = intent.get("section_id")
            keywords_by_lang = intent.get("keywords", {})
            
            # Check target language keywords first
            target_keywords = list(keywords_by_lang.get(lang, []))
            for other_lang, kw_list in keywords_by_lang.items():
                if other_lang != lang:
                    target_keywords.extend(kw_list)

            for kw in target_keywords:
                norm_kw = normalize_text(kw, lang=lang)
                if not norm_kw:
                    continue
                
                # High priority for specific organization / project names
                high_priority_terms = {
                    "crbt", "ericsson", "doctome", "dztabib", "agrogold", "estin", "soai",
                    "school of ai", "n8n", "tcf", "nvidia", "datacamp"
                }

                if " " in norm_kw:
                    if norm_kw in norm_query:
                        weight = 100 + len(norm_kw)
                        matches.append((weight, section_id))
                else:
                    if norm_kw in query_words or (len(norm_kw) >= 4 and norm_kw in norm_query):
                        weight = (80 if norm_kw in high_priority_terms else 10) + len(norm_kw)
                        matches.append((weight, section_id))

        if not matches:
            return None

        # Return section with the highest match weight
        matches.sort(key=lambda x: x[0], reverse=True)
        return matches[0][1]
