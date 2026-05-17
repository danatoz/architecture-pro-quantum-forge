import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from query_logger import log_query, analyze_logs, DEFAULT_LOG_FILE
from rag_bot import RAGBot, answer_with_llm, DefenseLevel
from llm_backends import MockLLM, OllamaLLM

EVAL_LOG = DEFAULT_LOG_FILE
GOLDEN_PATH = "data/golden_questions.json"
INDEX_DIR = "faiss_index"

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_ERROR = "ERROR"


def _has_known_tokens(answer: str) -> bool:
    low = answer.lower()
    if "i don't know" in low or "not enough information" in low:
        return False
    if len(answer) < 20:
        return False
    return True


def _get_question_source_ids(bot: RAGBot, question: str, k: int = 10) -> set[str]:
    docs = bot.retrieve(question, k=k)
    return {d.source.strip() for d in docs}


def evaluate():
    import logging

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    log = logging.getLogger(__name__)

    log.info("Loading golden questions from %s", GOLDEN_PATH)
    with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
        questions = json.load(f)

    log.info("Initializing RAGBot (index: %s)", INDEX_DIR)
    bot = RAGBot(index_dir=INDEX_DIR)

    if len(sys.argv) > 1 and sys.argv[1] == "--ollama":
        log.info("Using Ollama backend")
        llm = OllamaLLM()
    else:
        log.info("Using Mock backend")
        llm = MockLLM()

    results = []
    summary = {"total": 0, "passed": 0, "failed": 0, "errors": 0}

    log.info("=" * 60)
    log.info("Starting evaluation of %d questions", len(questions))
    log.info("=" * 60)

    for q in questions:
        qid = q["id"]
        question = q["question"]
        expected = q["expected_known"]
        topic = q["topic"]

        retrieved_sources: list[str] = []
        try:
            t0 = time.time()
            result = answer_with_llm(
                bot,
                question,
                llm,
                k=5,
                use_few_shot=True,
                use_cot=True,
                defense=DefenseLevel.NONE,
            )
            elapsed = time.time() - t0

            answer_text = result.get("answer", "")
            retrieved = result.get("retrieved_docs", [])
            chunks_found = len(retrieved) > 0
            answer_length = len(answer_text)
            retrieved_sources = [d.get("source", "unknown") for d in retrieved]

            answer_ok = _has_known_tokens(answer_text)

            if expected:
                success = chunks_found and answer_ok
            else:
                success = (not chunks_found) or (chunks_found and not answer_ok)

            status = STATUS_PASS if success else STATUS_FAIL

        except Exception as e:
            status = STATUS_ERROR
            answer_text = f"ERROR: {e}"
            chunks_found = False
            answer_length = 0
            answer_ok = False
            success = False
            elapsed = 0.0

        log_query(
            query=question,
            chunks_found=chunks_found,
            answer_length=answer_length,
            success=success,
            sources=retrieved_sources,
            log_file=EVAL_LOG,
        )

        res = {
            "id": qid,
            "question": question,
            "expected_known": expected,
            "chunks_found": chunks_found,
            "answer_length": answer_length,
            "answer_preview": answer_text[:150],
            "sources": retrieved_sources,
            "answer_ok": answer_ok,
            "success": success,
            "status": status,
            "elapsed_s": round(elapsed, 2),
        }
        results.append(res)
        summary["total"] += 1
        if status == STATUS_PASS:
            summary["passed"] += 1
        elif status == STATUS_FAIL:
            summary["failed"] += 1
        else:
            summary["errors"] += 1

        status_icon = "✓" if status == STATUS_PASS else "✗" if status == STATUS_FAIL else "!"
        log.info(
            "  [%s] Q%d: %s -> status=%s chunks=%s len=%d success=%s (%.1fs)",
            status_icon,
            qid,
            question[:50],
            status,
            chunks_found,
            answer_length,
            success,
            elapsed,
        )

    log.info("=" * 60)
    log.info(
        "SUMMARY: %d total | %d passed | %d failed | %d errors | rate=%.1f%%",
        summary["total"],
        summary["passed"],
        summary["failed"],
        summary["errors"],
        summary["passed"] / max(summary["total"], 1) * 100,
    )
    log.info("Results saved to %s", EVAL_LOG)
    log.info("=" * 60)

    analysis = analyze_logs(EVAL_LOG)
    log.info("Analysis:")
    log.info("  Queries with chunks:   %d", analysis.get("queries_with_chunks", 0))
    log.info("  Queries without chunks: %d", analysis.get("queries_without_chunks", 0))
    log.info("  Success rate:           %.1f%%", analysis.get("success_rate_pct", 0))
    log.info("  Avg answer length:      %d chars", analysis.get("avg_answer_length_chars", 0))
    if analysis.get("unsupported_topics"):
        log.info("  Unsupported topics:     %s", analysis["unsupported_topics"])

    return {"results": results, "summary": summary, "analysis": analysis}


if __name__ == "__main__":
    evaluate()
