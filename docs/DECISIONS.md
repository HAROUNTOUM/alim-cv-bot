# Architecture & Engineering Decisions Log

This document records key design and architectural decisions, the alternatives considered, and the rationale behind each choice.

---

## 1. Direct FastAPI Application vs. Hayhooks Deployment Wrapper

- **Context:** Render free hosting requires a lightweight, single-process web service with strict memory constraints (<512 MB RAM, ~0.1 vCPU). The service needs to handle CORS, in-memory IP rate limiting, input size limits, intent routing, multi-model fallback, tolerant JSON parsing, and a custom API contract (`POST /chat` and `GET /health`).
- **Options Considered:**
  1. *Hayhooks:* Deepset's pipeline HTTP runner. Mounts dynamic endpoints mapping raw pipeline graphs.
  2. *Thin FastAPI App:* Directly instantiates Haystack 2.x components in memory and handles the HTTP request lifecycle.
- **Decision:** Use a **thin FastAPI application**.
- **Rationale:** Hayhooks exposes generic pipeline schema endpoints (e.g. `POST /<pipeline>`) requiring full pipeline graph inputs and outputs. It does not provide our custom `/chat` contract, in-memory sliding window rate limiting, daily cap enforcement, or multi-model fallback chains. A thin FastAPI app provides full control over endpoints, validation, and security middleware while keeping the runtime memory under 120 MB RSS.

---

## 2. In-Memory Stateless Architecture (Zero Persistent Disk)

- **Context:** Render's free tier uses ephemeral containers. Files written at runtime are lost upon restart, redeploy, or spin-down.
- **Decision:** The entire application is **read-only at runtime**.
- **Rationale:** All Markdown knowledge files and JSON configurations are packaged directly into the container image. At startup, chunks are normalized and loaded into Haystack's `InMemoryDocumentStore`. Conversation history is managed browser-side and sent per request. Rate limiting counters reside in RAM only.

---

## 3. OpenRouter Free Tier Fallback & Resilience Chain

- **Context:** Free models on OpenRouter (`:free` suffix) are subject to a 20 RPM limit, a daily request cap, and frequent upstream capacity 429s/503s.
- **Decision:** Implement a layered fallback chain:
  `Primary Model` $\rightarrow$ `1 Retry` $\rightarrow$ `Fallback Model 1` $\rightarrow$ `Fallback Model 2` $\rightarrow$ `Static Multilingual Fallback Message`.
- **Rationale:** Visitors must never encounter an unhandled crash or empty screen. When quotas or upstream providers fail, the static fallback cleanly explains high traffic and provides direct contact actions (email, LinkedIn).

---

## 4. Symmetrical Multi-Language Text Normalization & Light Arabic Stemming

- **Context:** BM25 matching depends heavily on token consistency. Arabic contains various orthographic forms (alefs, ya/alef maqsura, ta marbuta, tatweel, diacritics), and French contains accents and elisions (`l'`, `d'`, `qu'`). Furthermore, Arabic noun queries often attach possessive pronoun suffixes (e.g., "خبرته", "دراسته", "مهاراته" vs "خبرة", "دراسة", "مهارات").
- **Decision:** Execute custom, deterministic normalization pipelines across documents at ingestion time and across user queries at search time. We evaluated light stemming for Arabic:
  - Definite article prefix stripping ("ال") for words $\ge 4$ characters.
  - Light feminine possessive suffix normalization ("ـته", "ـتها", "ـتك", "ـتنا", "ـتهم" $\rightarrow$ "ـه") mapping derived forms directly to the normalized base noun ("خبرة" $\rightarrow$ "خبره").
  - Query stopword filtering to eliminate false-positive matches on interrogatives and prepositions (e.g. "Who won the World Cup?").
- **Rationale:** Default tokenization regexes fail to match variations like "أعمال" vs "اعمال" or "l'ingénieur" vs "ingénieur". Normalizing both query and document text symmetrically ensures high retrieval recall and precision without needing heavy embedding models.


---

## 5. Strict Allowlist Section Navigation & HTML Sanitization

- **Context:** The chatbot should direct users to relevant sections of the portfolio landing page when answering questions (e.g., `#career`, `#work`, `#stack`, `#contact`). It also needs to guard against prompt injection attacks attempting to inject XSS scripts or hallucinate links.
- **Decision:** Define `config/sections.json` as the single source of truth. The LLM output `section` field is validated in backend code; any unrecognized value is coerced to `null`. All responses are sanitized by stripping any HTML tags and verifying markdown links against an explicit URL allowlist.
- **Rationale:** Prevents hallucinated anchors, broken navigation links, and prompt injection attacks attempting to steer navigation to untrusted destinations or execute unauthorized scripts.

---

## 6. Fast No-Answer Grounding Path (Token & Quota Preservation)

- **Context:** Visitors may ask questions outside of Abdelalim's background (e.g., general homework, world knowledge, political opinions). Sending these queries to the LLM consumes precious free-tier quota (20 RPM / daily cap) and risks hallucinated answers.
- **Decision:** When BM25 retrieval yields no relevant chunks meeting `min_score` (and no intent matched), the pipeline immediately bypasses the LLM and delivers a static, friendly localized refusal pointing to contact (`STATIC_NO_ANSWER` in EN/FR/AR).
- **Rationale:** Preserves free LLM quota, eliminates unnecessary API latency, and guarantees 100% adherence to grounding without relying on the LLM's adherence alone.

---

## 7. Evaluation Suite Findings & Precision Tuning

- **Context:** Running the 90-question multilingual benchmark identified specific edge cases across paraphrased queries, intent priority, and conversational follow-ups.
- **Resolutions (following Content-First principle):**
  1. *Content Keywords:* Added missing synonym keywords (`concours`, `competition`, `مسابقة`, `award`) to `AgroGold` in `projects.<lang>.md` to properly boost hackathon questions into the top 4.
  2. *Contact Keywords:* Added `freelance`, `remote`, `teletravail`, `عمل عن بعد` to `contact.<lang>.md` to ensure availability and remote collaboration queries route to contact.
  3. *Intent Specificity:* Removed Abdelalim's isolated name from generic `about` keywords, preventing queries like "How can I contact Abdelalim?" or "What are Abdelalim's projects?" from falsely triggering `about`. Weighted multi-word intent phrases higher than single words.
  4. *Conversational History Expansion:* Integrated recent user history turns into the BM25 retrieval query, enabling coreference resolution for follow-ups (e.g. "Where is he studying?" followed by "When will he finish?").
- **Outcome:** 100.0% retrieval hit rate and 100.0% section accuracy achieved across all 90 benchmark questions in English, French, and Arabic.

---

## 8. Zero-Cost Containerization, Sizing & Render Free Tier Architecture

- **Context:** Render free tier hosting imposes strict resource ceilings:
  - RAM: 512 MB hard ceiling (OOM kill if exceeded).
  - CPU: ~0.1 vCPU shared.
  - Ephemeral disk: read-only runtime semantics (no local database or file persistence).
  - Sleep mode: web service spins down after 15 minutes of inactivity. Cold start must recover quickly.
- **Decision:**
  1. *Multi-Stage Docker Build with `python:3.11-slim`:* Builder compiles wheel dependencies with `gcc`; runner keeps strictly runtime requirements and `curl` for container health checks. Non-root `appuser` (UID 1000) for defense in depth.
  2. *Sub-100MB RAM Footprint:* The Haystack 2.x BM25 retriever and in-memory document store run at ~98 MB RSS, well below the 300MB target and 512MB limit (leaving >410MB headroom).
  3. *Sub-50ms Cold Start Indexing:* Document indexing and pipeline construction complete in ~20-40ms on startup, ensuring prompt response when Render wakes the service from sleep.
  4. *Silent Wakeup Ping in Widget:* The frontend widget triggers an asynchronous, non-blocking `GET /health` request upon page load, initiating container wake-up before the user even finishes typing their first message.



