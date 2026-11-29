#!/usr/bin/env python3
"""Interactive Terminal CLI for CV Bot Retrieval Engine.

Usage:
    # Single query execution
    python cli.py "What did Abdelalim do at Ericsson?"
    python cli.py "Quels sont ses projets en IA ?"
    python cli.py "ما هي خبرة عبد العليم في الراب RAG؟"

    # Interactive mode
    python cli.py
"""

import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.language import detect_language
from app.intent_router import IntentRouter
from app.retriever import HaystackBM25Retriever

def inspect_query(query: str, retriever: HaystackBM25Retriever, router: IntentRouter, hint: str = None):
    print("=" * 70)
    print(f"🔍 QUERY: {query}")
    print("=" * 70)

    # 1. Detect language
    lang = detect_language(query, hint=hint)
    print(f"🌐 Detected Language: [{lang.upper()}] (hint: {hint or 'None'})")

    # 2. Intent Routing
    intent_section = router.route(query, lang=lang)
    print(f"🎯 Matched Intent Section: [{intent_section or 'None'}]")

    # 3. Retrieval
    output = retriever.search(query=query, lang=lang, top_k=5, intent_section=intent_section)
    print(f"📚 Chunks Retrieved: {len(output.results)}")
    print(f"⚡ Cross-Language Fallback Triggered: {output.fallback_used}")
    print(f"✅ Sufficient Context (Score >= min): {output.has_sufficient_context}")
    print("-" * 70)

    if not output.results:
        print("❌ No matching chunks found.")
    else:
        for idx, res in enumerate(output.results, 1):
            print(f"[{idx}] (Score: {res.score:.3f}) | Section: {res.section_id} | Lang: {res.lang}")
            print(f"    Title: {res.title}")
            print(f"    Source: {res.source_file}")
            preview = res.content.replace("\n", " ")[:140] + "..."
            print(f"    Content: {preview}")
            print()

def main():
    data_dir = PROJECT_ROOT / "data"
    retriever = HaystackBM25Retriever(data_dir=data_dir, min_score=0.35, top_k=5)
    router = IntentRouter()

    print(f"🚀 CV Bot Retrieval Engine Ready | Indexed Chunks: {retriever.get_index_size()}")

    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
        inspect_query(query, retriever, router)
        return

    print("Type your query in English, French, or Arabic (or 'quit' / 'exit' to stop):")
    while True:
        try:
            query = input("\n👉 Enter query: ").strip()
            if not query:
                continue
            if query.lower() in {"quit", "exit", "q"}:
                break
            inspect_query(query, retriever, router)
        except (KeyboardInterrupt, EOFError):
            print("\nExiting.")
            break

if __name__ == "__main__":
    main()
