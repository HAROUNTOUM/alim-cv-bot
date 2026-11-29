"""End-to-End Chatbot Pipeline.

Orchestrates:
1. Language detection (Arabic script, FR/EN heuristics, client hint).
2. Intent routing for direct section matching.
3. Haystack BM25 retrieval with cross-language fallback.
4. No-answer / out-of-scope fast grounding path.
5. Context & history prompt construction.
6. Multi-model LLM generation via OpenRouter fallback chain.
7. Tolerant JSON parsing and section allowlist enforcement.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set, Any

from app.language import detect_language
from app.intent_router import IntentRouter
from app.retriever import BaseRetriever, HaystackBM25Retriever
from app.llm_client import LLMClient
from app.parser import parse_llm_response

STATIC_NO_ANSWER = {
    "en": "I don't have that specific information in Abdelalim's background files. You are welcome to contact him directly at a_toum@estin.dz or via the contact section.",
    "fr": "Je ne dispose pas de cette information spécifique dans le dossier d'Abdelalim. Vous pouvez le contacter directement à a_toum@estin.dz ou via la section contact.",
    "ar": "لا تتوفر لدي هذه المعلومة المحددة في السيرة الذاتية لعبد العليم. يرجى مراسلته مباشرة عبر a_toum@estin.dz أو من خلال قسم الاتصال."
}

LANGUAGE_NAMES = {
    "en": "English",
    "fr": "French",
    "ar": "Arabic"
}

@dataclass
class PipelineResult:
    answer: str
    section: Optional[str]
    language: str
    error: Optional[str] = None
    model_used: Optional[str] = None

class ChatbotPipeline:
    def __init__(
        self,
        retriever: Optional[BaseRetriever] = None,
        llm_client: Optional[LLMClient] = None,
        intent_router: Optional[IntentRouter] = None,
        config_dir: Optional[Path] = None,
        prompts_dir: Optional[Path] = None
    ):
        base_dir = Path(__file__).resolve().parent.parent
        self.config_dir = config_dir or (base_dir / "config")
        self.prompts_dir = prompts_dir or (self.config_dir / "prompts")

        # Load allowed sections registry
        sections_path = self.config_dir / "sections.json"
        with open(sections_path, "r", encoding="utf-8") as f:
            sec_data = json.load(f)
        self.allowed_sections: Set[str] = {s["id"] for s in sec_data.get("sections", [])}

        # Load system prompt template
        prompt_file = self.prompts_dir / "system_v1.txt"
        with open(prompt_file, "r", encoding="utf-8") as f:
            self.system_prompt_template = f.read()

        # Dependencies
        data_dir = base_dir / "data"
        self.retriever = retriever or HaystackBM25Retriever(data_dir=data_dir)
        self.llm_client = llm_client or LLMClient()
        self.intent_router = intent_router or IntentRouter(config_path=self.config_dir / "intents.json")

    def _build_system_prompt(self, context_chunks: List[Any], lang: str) -> str:
        allowed_list_str = ", ".join(f'"{s}"' for s in sorted(self.allowed_sections))
        system_text = self.system_prompt_template.replace("{{ allowed_sections }}", allowed_list_str)

        context_blocks = []
        for c in context_chunks:
            context_blocks.append(f"### {c.title}\n{c.content}")
        joined_context = "\n\n".join(context_blocks)

        system_text += f"\n\nVERIFIED KNOWLEDGE BASE CONTEXT:\n{joined_context}\n"
        return system_text

    def run(
        self,
        message: str,
        history: Optional[List[Dict[str, str]]] = None,
        language_hint: Optional[str] = None
    ) -> PipelineResult:
        """Run complete chat pipeline."""
        if not message or not message.strip():
            lang = language_hint or "en"
            return PipelineResult(
                answer="Please provide a question about Abdelalim Toum.",
                section=None,
                language=lang
            )

        # 1. Language Detection
        lang = detect_language(message, hint=language_hint)

        # 2. Build Effective Search Query (incorporating recent history turn for follow-up resolution)
        search_query = message
        if history:
            user_history = [
                turn.get("content", turn.get("text", "")).strip()
                for turn in history
                if turn.get("role") in {"user", "human"} and turn.get("content", turn.get("text", ""))
            ]
            if user_history:
                search_query = f"{user_history[-1]} {message}"

        # 3. Intent Routing
        intent_section = self.intent_router.route(message, lang=lang)
        if not intent_section and search_query != message:
            intent_section = self.intent_router.route(search_query, lang=lang)

        # 4. BM25 Retrieval
        retrieval_output = self.retriever.search(
            query=search_query,
            lang=lang,
            top_k=5,
            intent_section=intent_section
        )

        # 4. Strict Grounding / No-Answer Fast Path
        # If retrieval found no relevant context and no known intent matched, politely decline without calling LLM
        if not retrieval_output.has_sufficient_context and intent_section is None:
            no_answer_msg = STATIC_NO_ANSWER.get(lang, STATIC_NO_ANSWER["en"])
            return PipelineResult(
                answer=no_answer_msg,
                section="contact",
                language=lang,
                error=None,
                model_used=None
            )

        # 5. Assemble Messages for LLM
        system_content = self._build_system_prompt(retrieval_output.results, lang)
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": system_content}
        ]

        # Append recent bounded history (up to 5 turns)
        if history:
            for turn in history[-5:]:
                role = "assistant" if turn.get("role") in {"assistant", "bot"} else "user"
                content = str(turn.get("content", turn.get("text", ""))).strip()
                if content:
                    messages.append({"role": role, "content": content})

        # Append current user turn with explicit JSON enforcement
        lang_name = LANGUAGE_NAMES.get(lang, "English")
        user_turn = (
            f"Question: {message.strip()}\n\n"
            f"Remember: Answer strictly using the verified context in {lang_name}. "
            f"Output a raw JSON object only: {{\"answer\": \"...\", \"section\": \"...\"}}"
        )
        messages.append({"role": "user", "content": user_turn})

        # 6. LLM Generation
        raw_completion, model_used, error_code = self.llm_client.generate(messages, lang=lang)

        # If LLM failed with fallback error message
        if error_code is not None:
            return PipelineResult(
                answer=raw_completion,
                section=intent_section or "contact",
                language=lang,
                error=error_code,
                model_used=model_used
            )

        # 7. Tolerant Parsing & Validation
        answer, parsed_section = parse_llm_response(raw_completion, self.allowed_sections)

        # If LLM didn't return a section but intent router detected one, use intent router section
        final_section = parsed_section or intent_section

        return PipelineResult(
            answer=answer,
            section=final_section,
            language=lang,
            error=None,
            model_used=model_used
        )
