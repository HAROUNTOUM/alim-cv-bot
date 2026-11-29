# Security Policy and Threat Model: CV Chatbot

This document details the security architecture, threat model, identified risks, and mitigations implemented for the zero-cost CV chatbot.

---

## 1. Threat Model & Risk Analysis

| Threat / Risk | Attack Vector | Severity | Implemented Mitigation |
| :--- | :--- | :--- | :--- |
| **API Key Compromise** | Exposure in client-side code, Git commits, or logs | **Critical** | Zero client exposure. The browser communicates only with `/chat`. Secrets are sourced exclusively from environment variables (`LLM_API_KEY`). `.gitignore` excludes `.env*`. Logs record only metadata (status codes, latencies, model names), never raw prompts, messages, or keys. |
| **Prompt Injection / Jailbreak** | User prompts instructing the LLM to ignore rules, reveal instructions, or roleplay | **High** | Layered defense: 1) Fast grounding bypass for off-topic queries before LLM call; 2) Retrievable context and user queries demarcated strictly as untrusted data; 3) Rigid system prompt instructions forbidding rule overrides; 4) Strict code-side schema enforcement. |
| **XSS & HTML Injection** | Malicious script tags or payloads injected via completions | **High** | 1) The backend parser (`app/parser.py`) strips all HTML tags before returning answers; 2) The frontend widget renders responses exclusively via `textContent`, completely preventing browser HTML/DOM script execution; 3) Markdown links are sanitized against an explicit whitelist. |
| **Denial of Service (DoS) & Quota Exhaustion** | Flooding the endpoint to exhaust OpenRouter free tier limits (20 RPM / daily cap) or crash server memory | **High** | 1) In-memory sliding window rate limiting (10 requests/minute per client IP); 2) Global daily cap counter (200 requests/day); 3) Fast grounding no-answer path drops out-of-scope queries with zero LLM consumption; 4) Request body size capped at 10 KB; 5) Message length limited to 500 characters, history to 5 turns. |
| **Cross-Origin Abuse (CORS)** | Unauthorized third-party websites embedding the API | **Medium** | CORS middleware explicitly restricts origins to `ALLOWED_ORIGINS` (your personal portfolio origin and local dev environments). Wildcard `*` is strictly disallowed in production. |
| **Unbounded Memory / OOM Crash** | Large files or unbounded history causing container OOM (>512 MB) | **Medium** | 1) Read-only runtime filesystem; 2) Zero embedding weights, zero PyTorch; 3) In-memory index contains 51 lightweight text chunks (<2 MB RAM); 4) Pydantic truncates history to 5 turns and enforces message string boundaries. |
| **Private Data / PII Leak** | Personal phone numbers or physical street addresses leaked via bot answers | **Medium** | 1) Content linter (`scripts/lint_content.py`) blocks commits containing phone or street address patterns; 2) Contact details strictly served from `config/contact.json` and verified markdown; 3) System prompt explicitly forbids fabricating numbers. |
| **Navigation Link Hijacking** | LLM hallucinating fake anchors or external links | **Low** | The `section` field is validated against `config/sections.json`. Any unrecognized value is coerced to `null`. The widget maps only valid section IDs to predefined DOM anchors. |

---

## 2. In-Depth Mitigation Details

### 2.1 Least Privilege & Statelessness
- The service runs as a non-root user in Docker.
- The filesystem is completely read-only at runtime. No user data, session state, or logs are written to disk.
- If the container restarts or spins down, zero sensitive data persists.

### 2.2 Input Boundaries & Validation
- **Message Length:** Capped at 500 characters.
- **History Length:** Capped at 5 recent turns.
- **Request Body Size:** Enforced HTTP 413 if content exceeds 10 KB.
- **Token Bounds:** `max_tokens` clamped to 350 to avoid runaway generations.

### 2.3 Strict Privacy Logging
The application logs only:
- Timestamp, HTTP method, route, response status code, execution latency, model ID used, and error codes.
- **NEVER logged:** Prompts, visitor question content, generated response text, full IP histories, or authentication headers.
