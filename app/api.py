"""FastAPI Application exposing /chat and /health endpoints.

Complies strictly with API contract:
- POST /chat:
    Request: { message: str (<=500), history: list (<=5), language_hint: opt str }
    Response: { answer: str, section: str|null, language: str, error: str|null }
- GET /health:
    Response: { status: "ok", index_size: int, llm_configured: bool }
- CORS restricted to ALLOWED_ORIGINS.
- In-memory rate limiting and global daily cap.
- Safe logging (no visitor queries, no secrets).
"""

import os
import time
import logging
from typing import Dict, List, Optional
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")

from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from app.pipeline import ChatbotPipeline
from app.rate_limiter import RateLimiter
from app.llm_client import STATIC_FALLBACKS

# Configure Structured Logging
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s"
)
logger = logging.getLogger("cv-bot.api")

# Load Allowed Origins
raw_origins = os.environ.get(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,https://harountoum.github.io"
)
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip()]

# Maximum payload size in bytes (10 KB)
MAX_BODY_BYTES = 10 * 1024

# Pydantic Schemas
class HistoryItem(BaseModel):
    role: str = Field(..., max_length=20)
    content: Optional[str] = Field(None, max_length=1000)
    text: Optional[str] = Field(None, max_length=1000)

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        clean = v.lower().strip()
        if clean not in {"user", "assistant", "bot", "system"}:
            return "user"
        return clean

    def get_text(self) -> str:
        return (self.content or self.text or "").strip()

class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)
    history: Optional[List[HistoryItem]] = Field(default_factory=list)
    language_hint: Optional[str] = Field(None, max_length=10)

    @field_validator("history")
    @classmethod
    def limit_history(cls, v: Optional[List[HistoryItem]]) -> List[HistoryItem]:
        if not v:
            return []
        # Keep only the last 5 turns
        return v[-5:]

class ChatResponse(BaseModel):
    answer: str
    section: Optional[str]
    language: str
    error: Optional[str] = None

class HealthResponse(BaseModel):
    status: str
    index_size: int
    llm_configured: bool
    version: str = "1.0.0"

# Application Factory
def create_app(
    pipeline: Optional[ChatbotPipeline] = None,
    rate_limiter: Optional[RateLimiter] = None
) -> FastAPI:
    app = FastAPI(
        title="CV Bot API",
        description="Zero-cost multilingual CV chatbot for Abdelalim Toum",
        version="1.0.0",
        docs_url=None,  # Disabled in production for minimal footprint
        redoc_url=None
    )

    # CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    # Initialize State
    app.state.pipeline = pipeline or ChatbotPipeline()
    rpm = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "10"))
    daily_cap = int(os.environ.get("DAILY_CAP", "200"))
    app.state.rate_limiter = rate_limiter or RateLimiter(requests_per_minute=rpm, daily_cap=daily_cap)

    # Request Size Limiter Middleware
    @app.middleware("http")
    async def limit_request_size(request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > MAX_BODY_BYTES:
            logger.warning("Rejected request exceeding MAX_BODY_BYTES: %s bytes", content_length)
            return JSONResponse(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                content={"detail": "Request entity too large."}
            )
        return await call_next(request)

    def get_client_ip(request: Request) -> str:
        # Check standard reverse proxy headers
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # First IP in the list is the client
            return forwarded_for.split(",")[0].strip()
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip.strip()
        if request.client:
            return request.client.host
        return "127.0.0.1"

    @app.get("/health", response_model=HealthResponse)
    async def health():
        """Health check and warm-up endpoint."""
        p: ChatbotPipeline = app.state.pipeline
        return HealthResponse(
            status="ok",
            index_size=p.retriever.get_index_size(),
            llm_configured=p.llm_client.is_configured()
        )

    @app.post("/chat", response_model=ChatResponse)
    async def chat(payload: ChatRequest, request: Request):
        """Process incoming chat query with rate limiting and fallback."""
        start_time = time.time()
        client_ip = get_client_ip(request)
        limiter: RateLimiter = app.state.rate_limiter

        # 1. Check Rate Limits
        allowed, reason = limiter.check_and_record(client_ip)
        if not allowed:
            lang = (payload.language_hint or "en").lower()
            if lang not in {"en", "fr", "ar"}:
                lang = "en"
            
            fb_key = "rate_limited" if reason == "rate_limited" else "error"
            message = STATIC_FALLBACKS[fb_key].get(lang, STATIC_FALLBACKS[fb_key]["en"])
            
            logger.warning("Rate limit blocked request | IP: %s | Reason: %s", client_ip, reason)
            return ChatResponse(
                answer=message,
                section="contact",
                language=lang,
                error=reason
            )

        # 2. Format History for Pipeline
        history_list = []
        if payload.history:
            for item in payload.history:
                text = item.get_text()
                if text:
                    history_list.append({"role": item.role, "content": text})

        # 3. Execute Pipeline
        pipeline: ChatbotPipeline = app.state.pipeline
        try:
            result = pipeline.run(
                message=payload.message,
                history=history_list,
                language_hint=payload.language_hint
            )
            elapsed = time.time() - start_time
            logger.info(
                "Processed /chat | Lang: %s | Section: %s | Latency: %.2fs | Error: %s",
                result.language, result.section, elapsed, result.error
            )
            return ChatResponse(
                answer=result.answer,
                section=result.section,
                language=result.language,
                error=result.error
            )
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error("Unhandled exception in /chat pipeline: %s (Latency: %.2fs)", type(e).__name__, elapsed)
            lang = payload.language_hint or "en"
            return ChatResponse(
                answer=STATIC_FALLBACKS["error"].get(lang, STATIC_FALLBACKS["error"]["en"]),
                section="contact",
                language=lang,
                error="internal_error"
            )

    return app

# Server Entrypoint
app = create_app()

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", "10000"))
    uvicorn.run("app.api:app", host="0.0.0.0", port=port, workers=1)
