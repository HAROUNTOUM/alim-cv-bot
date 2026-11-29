"""LLM Client with Multi-Model Fallback Chain for OpenRouter.

Complies with Section 8:
- OpenAI-compatible chat completions interface.
- Layered fallback chain: Primary model -> 1 retry -> Fallback Model 1 -> Fallback Model 2 -> Static localized fallback.
- Explicit handling of HTTP 429 (rate limits), 503/502 (upstream unavailability), and timeouts.
- Zero logging of visitor queries or system prompts (security & privacy).
"""

import os
import time
import logging
from typing import Dict, List, Optional, Tuple, Any
import httpx

logger = logging.getLogger("cv-bot.llm")

# Static Localized Fallback Messages
STATIC_FALLBACKS = {
    "rate_limited": {
        "en": "I am currently receiving high visitor traffic. Please feel free to reach out to Abdelalim directly via email at a_toum@estin.dz or through the contact section.",
        "fr": "Le service connaît actuellement un fort trafic. N'hésitez pas à contacter directement Abdelalim par courriel à a_toum@estin.dz ou via la section contact.",
        "ar": "يشهد المساعد الذكي حالياً ضغطاً كبيراً في عدد الزوار. يمكنك التواصل مباشرة مع عبد العليم عبر البريد a_toum@estin.dz أو عبر قسم الاتصال."
    },
    "timeout": {
        "en": "The request timed out while generating an answer. Please try again in a moment or contact Abdelalim directly at a_toum@estin.dz.",
        "fr": "La requête a expiré lors de la génération de la réponse. Veuillez réessayer dans un instant ou contacter Abdelalim à a_toum@estin.dz.",
        "ar": "استغرقت معالجة الإجابة وقتاً أطول من المتوقع. يرجى المحاولة مرة أخرى بعد قليل أو مراسلة عبد العليم مباشرة عبر a_toum@estin.dz."
    },
    "error": {
        "en": "An unexpected error occurred while processing your request. Please contact Abdelalim directly at a_toum@estin.dz.",
        "fr": "Une erreur inattendue est survenue. N'hésitez pas à contacter directement Abdelalim à a_toum@estin.dz.",
        "ar": "حدث خطأ غير متوقع أثناء معالجة الطلب. يرجى مراسلة عبد العليم مباشرة عبر a_toum@estin.dz."
    }
}

class LLMClient:
    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        primary_model: Optional[str] = None,
        fallback_models: Optional[List[str]] = None,
        timeout_seconds: Optional[float] = None,
        max_tokens: Optional[int] = None,
        transport: Optional[httpx.BaseTransport] = None
    ):
        self.base_url = (
            base_url
            or os.environ.get("LLM_BASE_URL")
            or os.environ.get("BASE_URL")
            or "https://openrouter.ai/api/v1"
        ).rstrip("/")
        
        if api_key is not None:
            self.api_key = api_key.strip()
        else:
            self.api_key = (
                os.environ.get("LLM_API_KEY")
                or os.environ.get("OPENROUTER_API_KEY")
                or os.environ.get("TOKENROUTER_KEY")
                or ""
            ).strip()

        self.primary_model = (
            primary_model
            or os.environ.get("LLM_MODEL")
            or os.environ.get("MODEL")
            or "deepseek/deepseek-chat:free"
        ).strip()

        # Parse fallback models list
        if fallback_models is not None:
            self.fallback_models = fallback_models
        else:
            raw_fallbacks = os.environ.get(
                "LLM_FALLBACK_MODELS",
                "meta-llama/llama-3.3-70b-instruct:free,google/gemini-2.0-flash-exp:free"
            )
            self.fallback_models = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]

        self.timeout_seconds = float(
            timeout_seconds or os.environ.get("LLM_TIMEOUT_SECONDS", "15")
        )
        self.max_tokens = int(
            max_tokens or os.environ.get("LLM_MAX_TOKENS", "350")
        )

        # Build full candidate model list: primary (twice for 1 retry), then fallbacks
        self.model_candidates: List[str] = [
            self.primary_model,
            self.primary_model,  # 1 immediate retry for transient drops
        ]
        for fb in self.fallback_models:
            if fb != self.primary_model:
                self.model_candidates.append(fb)

        self._transport = transport

    def is_configured(self) -> bool:
        """Return True if an API key is present."""
        return bool(self.api_key)

    def _get_headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://harountoum.github.io",
            "X-Title": "CV Bot Abdelalim Toum",
        }

    def generate(
        self,
        messages: List[Dict[str, str]],
        lang: str = "en"
    ) -> Tuple[str, Optional[str], Optional[str]]:
        """Call OpenRouter with fallback chain across candidate models.

        Returns:
            (raw_text_completion, model_name_used, error_code_or_none)
        """
        if not self.is_configured():
            logger.warning("LLM client called but LLM_API_KEY is not configured.")
            return (
                STATIC_FALLBACKS["error"].get(lang, STATIC_FALLBACKS["error"]["en"]),
                None,
                "unconfigured"
            )

        last_error_code = "error"

        for attempt_idx, model_id in enumerate(self.model_candidates):
            endpoint = f"{self.base_url}/chat/completions"
            payload = {
                "model": model_id,
                "messages": messages,
                "max_tokens": self.max_tokens,
                "temperature": 0.2,
                "response_format": {"type": "json_object"}
            }

            start_time = time.time()
            try:
                with httpx.Client(
                    timeout=self.timeout_seconds,
                    transport=self._transport
                ) as client:
                    resp = client.post(
                        endpoint,
                        headers=self._get_headers(),
                        json=payload
                    )
                    elapsed = time.time() - start_time

                if resp.status_code == 200:
                    data = resp.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "")
                        logger.info(
                            "LLM generation successful | Model: %s | Attempt: %d | Latency: %.2fs",
                            model_id, attempt_idx + 1, elapsed
                        )
                        return (content, model_id, None)

                # Handle specific HTTP error codes
                if resp.status_code == 429:
                    last_error_code = "rate_limited"
                    logger.warning(
                        "LLM 429 Rate Limited on model %s (attempt %d). Trying next candidate.",
                        model_id, attempt_idx + 1
                    )
                elif resp.status_code in {502, 503, 504}:
                    last_error_code = "upstream_unavailable"
                    logger.warning(
                        "LLM upstream error HTTP %d on model %s (attempt %d). Trying next candidate.",
                        resp.status_code, model_id, attempt_idx + 1
                    )
                else:
                    last_error_code = f"http_{resp.status_code}"
                    logger.warning(
                        "LLM request returned status %d for model %s. Trying next candidate.",
                        resp.status_code, model_id
                    )

            except httpx.TimeoutException:
                last_error_code = "timeout"
                logger.warning(
                    "LLM Timeout after %.1fs on model %s (attempt %d). Trying next candidate.",
                    self.timeout_seconds, model_id, attempt_idx + 1
                )
            except Exception as e:
                last_error_code = "network_error"
                logger.warning(
                    "LLM connection error for model %s (attempt %d): %s",
                    model_id, attempt_idx + 1, type(e).__name__
                )

        # All candidate models failed: deliver static multilingual message
        fallback_category = "rate_limited" if "rate" in last_error_code else (
            "timeout" if last_error_code == "timeout" else "error"
        )
        msg = STATIC_FALLBACKS[fallback_category].get(lang, STATIC_FALLBACKS[fallback_category]["en"])
        logger.error("All LLM candidate models exhausted. Returning static fallback.")
        return (msg, None, last_error_code)
