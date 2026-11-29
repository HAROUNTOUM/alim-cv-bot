# 🤖 3_alim CV Bot — Zero-Cost Multilingual RAG Portfolio Assistant

[![Tests](https://img.shields.io/badge/tests-59%20passed-brightgreen.svg)]()
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)]()
[![Haystack](https://img.shields.io/badge/Haystack-2.x-orange.svg)]()
[![Docker](https://img.shields.io/badge/docker-multi--stage%20%3C250MB-blue.svg)]()
[![License](https://img.shields.io/badge/license-MIT-green.svg)]()

A zero-runtime-cost, multilingual (English, French, Arabic), self-grounded CV chatbot powered by **Haystack 2.x** and **OpenRouter Free Tier LLMs**. Built specifically for Abdelalim Toum's interactive portfolio with intelligent section routing, anti-hallucination guardrails, and instant cold-start capability.

---

## 🌟 Key Highlights

- **⚡ Sub-100MB Memory Footprint:** Runs at **~98 MB RSS** in-memory (Render free tier ceiling: 512 MB), leaving >410 MB headroom.
- **⚡ 40ms Cold Start:** Full document ingestion and BM25 index compilation takes **< 0.040s** upon container wakeup.
- **🎯 2.26ms P50 Retrieval Latency:** Ultra-fast deterministic search and section classification without heavy vector embeddings.
- **🛡️ Zero-Hallucination & Section Allowlist:** Strict grounded retrieval. Never invents facts or links. Only routes to validated portfolio anchors (`#career`, `#work`, `#stack`, `#contact`, `#hero`).
- **🌐 Trilingual Symmetrical Normalization:**
  - **Arabic:** Normalizes Alefs, Yehs, Teh Marbuta, strips diacritics/tatweel, strips definite prefixes ("ال"), and normalizes possessive suffixes ("ـته").
  - **French:** Normalizes accents and elisions (`l'`, `d'`, `qu'`).
  - **English:** Lowercase, punctuation stripping, stopword preservation.
- **🔄 Resilient Fallback Chain:**
  `DeepSeek-Chat` $\rightarrow$ `Retry` $\rightarrow$ `Llama-3.3-70B` $\rightarrow$ `Gemini-2.0-Flash` $\rightarrow$ `Static Multilingual Fallback`.
- **🔒 Defense-in-Depth Security:**
  - Non-root user (`appuser` UID 1000).
  - In-memory sliding-window IP rate limiter (10 req/min) & global daily cap (200 req/day).
  - Request body limit (10 KB max, 500 chars per message).
  - HTML tag stripping, markdown link allowlisting, and prompt injection defense.

---

## 📊 Production Benchmarks

Measured via `scripts/benchmark.py` on Linux x86_64:

| Metric | Target | Actual | Status |
| :--- | :--- | :--- | :--- |
| **In-Memory RSS** | `< 300.0 MB` | **98.28 MB** | ✅ Pass |
| **Cold Start Latency** | `< 3.0 s` | **0.040 s** | ✅ Pass |
| **P50 Retrieval Latency** | `< 50.0 ms` | **2.26 ms** | ✅ Pass |
| **P95 Retrieval Latency** | `< 100.0 ms` | **2.73 ms** | ✅ Pass |
| **Section Routing Accuracy** | `> 90%` | **95.0%** (19/20) | ✅ Pass |
| **Unit / Integration Tests** | `100% pass` | **59 passed (1.88s)** | ✅ Pass |

---

## 📁 Repository Structure

```
cv-bot/
├── app/
│   ├── api.py            # FastAPI entrypoint (/chat, /health, CORS, RateLimiting)
│   ├── pipeline.py       # Haystack 2.x RAG Pipeline coordinator
│   ├── retriever.py      # Symmetrical BM25 retriever & chunk indexing
│   ├── intent_router.py  # Deterministic keyword & section matcher
│   ├── language.py       # Arabic / French / English detector
│   ├── normalizer.py     # Multilingual text normalizer
│   ├── llm_client.py     # OpenRouter client with multi-model fallback
│   ├── parser.py         # Resilient JSON & section extractor
│   └── rate_limiter.py   # Sliding window IP rate limiter & daily cap
├── config/
│   ├── sections.json     # Single source of truth for portfolio sections
│   ├── intents.json      # Trilingual keyword routing dictionary
│   └── prompts/
│       └── system_v1.txt # Zero-hallucination system prompt
├── data/                 # Multilingual Markdown CV knowledge base
│   ├── about.en.md       ├── about.fr.md       ├── about.ar.md
│   ├── career.en.md      ├── career.fr.md      ├── career.ar.md
│   ├── contact.en.md     ├── contact.fr.md     ├── contact.ar.md
│   ├── education.en.md   ├── education.fr.md   ├── education.ar.md
│   ├── projects.en.md    ├── projects.fr.md    ├── projects.ar.md
│   └── skills.en.md      ├── skills.fr.md      ├── skills.ar.md
├── widget/
│   ├── chat-widget.js    # Embeddable zero-dependency frontend widget
│   └── demo.html         # Interactive widget test harness
├── scripts/
│   ├── benchmark.py      # Memory, latency, and SLA benchmark suite
│   ├── test_live_llm.py  # Live OpenRouter integration test
│   └── lint_content.py   # Markdown knowledge base validator
├── tests/                # 59 automated pytest integration & unit tests
├── Dockerfile            # Multi-stage minimal production container
├── render.yaml           # Render Free Tier Infrastructure-as-Code Blueprint
├── requirements.txt      # Pinned Python dependencies
└── pytest.ini            # Pytest configuration
```

---

## 🚀 Quickstart & Local Setup

### 1. Prerequisites
- Python 3.11 or 3.12
- OpenRouter API key (free tier available at [openrouter.ai](https://openrouter.ai))

### 2. Virtual Environment Setup
```bash
cd cv-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Environment Variables
Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Configure your keys in `.env`:
```env
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=sk-or-v1-...
LLM_MODEL=deepseek/deepseek-chat:free
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:3001,https://harountoum.github.io
PORT=10000
```

### 4. Run the API Server
```bash
uvicorn app.api:app --host 0.0.0.0 --port 10000 --reload
```
Check health:
```bash
curl http://localhost:10000/health
# {"status":"ok","index_size":51,"llm_configured":true,"version":"1.0.0"}
```

### 5. Run Tests & Benchmarks
```bash
# Run 59 automated tests
pytest tests

# Run performance and memory benchmarks
python scripts/benchmark.py
```

---

## 🐳 Docker Containerization

### Build the Image
```bash
docker build -t alim-cv-bot:latest .
```

### Run Locally
```bash
docker run -d \
  --name cv-bot \
  -p 10000:10000 \
  -e LLM_API_KEY="your-openrouter-key" \
  alim-cv-bot:latest
```

Verify container status:
```bash
curl http://localhost:10000/health
```

---

## ☁️ Deploy to Render Free Tier

1. Fork or push this repository to GitHub.
2. Sign in to [Render](https://render.com).
3. Click **New** $\rightarrow$ **Blueprint**.
4. Connect your repository and point to `cv-bot/render.yaml`.
5. Render will detect the Docker runtime and deploy the service.
6. Set the `LLM_API_KEY` secret variable in the Render Dashboard environment settings.

The service is fully configured for Render Free Tier:
- **RAM:** Configured to stay under 150MB (512MB limit).
- **Health Check:** `/health` endpoint for auto-recovery.
- **Port:** Configured to default `10000`.
- **Cold Wakeup:** The frontend widget pings `/health` silently on page load to spin up the container in advance.

---

## 💻 Frontend Widget Integration

To integrate the chat assistant into any page, include `cv-bot/widget/chat-widget.js`:

```html
<script 
  src="https://harountoum.github.io/cv-bot/widget/chat-widget.js" 
  data-api="https://alim-cv-bot.onrender.com" 
  data-lang="en" 
  defer>
</script>
```

---

## 📜 License

MIT License. Developed with pride by [Abdelalim Toum](https://github.com/harountoum).
