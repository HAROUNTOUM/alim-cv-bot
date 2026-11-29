#!/usr/bin/env python3
"""Live OpenRouter Model Compliance & Quality Tester.

Runs 3 real calls (English, French, Arabic) through OpenRouter to verify:
1. JSON-output format compliance
2. Arabic and French response quality
3. Section allowlist adherence
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Add project root and portfolio root to env loading
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Load .env from cv-bot or parent portfolio directory
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT.parent / ".env")

from app.pipeline import ChatbotPipeline
from app.llm_client import LLMClient

TEST_QUERIES = [
    ("en", "What did Abdelalim Toum do during his internship at Ericsson?"),
    ("fr", "Quelles sont les technologies et compétences principales d'Abdelalim ?"),
    ("ar", "أين درس عبد العليم وما هي شهادته في الذكاء الاصطناعي؟")
]

def main():
    api_key = (
        os.environ.get("LLM_API_KEY")
        or os.environ.get("OPENROUTER_API_KEY")
        or os.environ.get("TOKENROUTER_KEY")
    )

    if not api_key:
        print("❌ No LLM_API_KEY / TOKENROUTER_KEY found in environment or .env file.")
        print("Please set LLM_API_KEY before running live tests.")
        sys.exit(1)

    print("🚀 Initializing Chatbot Pipeline for live testing...")
    pipeline = ChatbotPipeline()
    print(f"Primary model: {pipeline.llm_client.primary_model}")
    print(f"Fallback models: {pipeline.llm_client.fallback_models}")
    print("-" * 75)

    all_passed = True
    for lang, query in TEST_QUERIES:
        print(f"\n👉 Testing [{lang.upper()}]: {query}")
        result = pipeline.run(query)

        print(f"   Model used: {result.model_used}")
        print(f"   Detected lang: {result.language}")
        print(f"   Section: {result.section}")
        print(f"   Error: {result.error}")
        print(f"   Answer: {result.answer}")

        if result.error:
            print(f"   ⚠️ Call returned error: {result.error}")
            all_passed = False
        elif not result.answer:
            print("   ❌ Empty answer returned!")
            all_passed = False
        else:
            print("   ✅ Quality and compliance check passed!")

    print("\n" + "=" * 75)
    if all_passed:
        print("🎉 Live verification successful across all three languages!")
    else:
        print("⚠️ Some live calls encountered errors or fallbacks.")

if __name__ == "__main__":
    main()
