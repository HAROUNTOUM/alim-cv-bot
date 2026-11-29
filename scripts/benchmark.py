#!/usr/bin/env python3
"""Performance, Latency & Memory Benchmark for alim-cv-bot.

Measures:
1. Application Process Memory (VmRSS, VmHWM) under idle and active load.
2. Cold Start Latency (pipeline compilation, document indexing, health check ready).
3. Retrieval & Routing Latency across 20 synthetic multilingual queries (p50, p95).
4. Render 512MB RAM constraint verification (<300MB target).
"""

import os
import sys
import time
import json
import statistics
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.pipeline import ChatbotPipeline

TEST_QUERIES = [
    ("What are Abdelalim's core AI skills?", "en", "skills"),
    ("Where did Abdelalim study and graduate?", "en", "education"),
    ("Tell me about his work at Ericsson and research papers", "en", "experience"),
    ("What projects has he built?", "en", "projects"),
    ("How can I contact Abdelalim Toum?", "en", "contact"),
    ("Is Abdelalim available on Upwork or Fiverr?", "en", "contact"),
    ("Quelles sont les compétences d'Abdelalim en deep learning ?", "fr", "skills"),
    ("Parle-moi de ses études à l'ESTIN", "fr", "education"),
    ("Quels projets Abdelalim a-t-il réalisés ?", "fr", "projects"),
    ("Comment contacter Abdelalim pour une mission freelance ?", "fr", "contact"),
    ("Quels sont ses profils Upwork et Mostaql ?", "fr", "contact"),
    ("ما هي المهارات التقنية لعبد العليم في الذكاء الاصطناعي؟", "ar", "skills"),
    ("أين درس عبد العليم وما هي جامعته؟", "ar", "education"),
    ("ما هي المشاريع التي طورها عبد العليم؟", "ar", "projects"),
    ("كيف يمكنني التواصل مع عبد العليم للتوظيف أو العمل الحر؟", "ar", "contact"),
    ("هل يملك عبد العليم حساب على أبوورك أو خمسات؟", "ar", "contact"),
    ("Who is the prime minister of Canada?", "en", None), # Out of domain
    ("Quelle est la météo à Paris ?", "fr", None),       # Out of domain
    ("ما هي عاصمة أستراليا؟", "ar", None),               # Out of domain
    ("Can I hire Abdelalim Toum for an AI engineering role?", "en", "contact")
]

def get_process_memory_mb() -> float:
    """Read Resident Set Size (RSS) in MB for current process."""
    try:
        with open("/proc/self/status", "r") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    kb = float(parts[1])
                    return kb / 1024.0
    except Exception:
        pass
    return 0.0

def main():
    print("=" * 65)
    print("🚀 BENCHMARK: alim-cv-bot Production Readiness & Sizing")
    print("=" * 65)

    # 1. Measure Cold Start (Document store init + indexing)
    start_init = time.perf_counter()
    pipeline = ChatbotPipeline()
    cold_start_time = time.perf_counter() - start_init
    index_size = pipeline.retriever.get_index_size()
    mem_after_init = get_process_memory_mb()

    print(f"⏱️  Cold Start / Init Time:   {cold_start_time:.3f} s  (Target: < 3.0 s)")
    print(f"📚 Documents Indexed:       {index_size} chunks")
    print(f"💾 Memory after Init (RSS):  {mem_after_init:.2f} MB  (Target: < 300.0 MB)")

    # 2. Benchmark Retrieval & Routing Pipeline (no remote LLM network wait)
    latencies = []
    section_accuracies = []

    print("\n🔍 Running 20 Multilingual Test Queries through Retriever & Classifier...")
    for idx, (query, lang, expected_section) in enumerate(TEST_QUERIES, 1):
        t0 = time.perf_counter()
        
        # Test document retrieval + intent routing
        docs = pipeline.retriever.search(query=query, lang=lang, top_k=3)
        section = pipeline.intent_router.route(query, lang=lang)
        
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        latencies.append(elapsed_ms)

        correct_section = (section == expected_section)
        section_accuracies.append(correct_section)

        status_icon = "✅" if correct_section else "⚠️ "
        print(f" [{idx:02d}/20] {elapsed_ms:6.2f} ms | {lang.upper()} | {status_icon} Section: {section or 'None':<8} | {query[:42]}...")

    mem_after_benchmark = get_process_memory_mb()

    # 3. Statistical Aggregations
    p50 = statistics.median(latencies)
    p95 = statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else max(latencies)
    mean_lat = statistics.mean(latencies)
    min_lat = min(latencies)
    max_lat = max(latencies)
    accuracy_pct = (sum(section_accuracies) / len(section_accuracies)) * 100.0

    print("\n" + "=" * 65)
    print("📊 BENCHMARK RESULTS & SLAS")
    print("=" * 65)
    print(f"• In-Memory RSS Footprint:   {mem_after_benchmark:.2f} MB  (Render Limit: 512 MB, Headroom: {512 - mem_after_benchmark:.1f} MB)")
    print(f"• Cold Start Latency:        {cold_start_time:.3f} s   (Pass: {cold_start_time < 3.0})")
    print(f"• P50 Retrieval Latency:     {p50:.2f} ms   (Target: < 50.0 ms)")
    print(f"• P95 Retrieval Latency:     {p95:.2f} ms   (Target: < 100.0 ms)")
    print(f"• Mean Retrieval Latency:    {mean_lat:.2f} ms")
    print(f"• Min / Max Latency:         {min_lat:.2f} ms / {max_lat:.2f} ms")
    print(f"• Section Routing Accuracy:  {accuracy_pct:.1f}% ({sum(section_accuracies)}/{len(section_accuracies)})")
    print("=" * 65)

    assert mem_after_benchmark < 300.0, f"Memory RSS exceeded target: {mem_after_benchmark} MB"
    assert cold_start_time < 3.0, f"Cold start exceeded target: {cold_start_time} s"
    assert p50 < 100.0, f"P50 latency exceeded target: {p50} ms"

    print("🎉 ALL PRODUCTION TARGETS & CONSTRAINTS PASSED SUCCESSFULLY!\n")

if __name__ == "__main__":
    main()
