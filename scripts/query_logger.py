import json
import os
from datetime import datetime, timezone

LOG_DIR = "logs"
DEFAULT_LOG_FILE = os.path.join(LOG_DIR, "query_log.jsonl")


def ensure_log_dir(path: str = LOG_DIR):
    os.makedirs(path, exist_ok=True)


def log_query(
    query: str,
    chunks_found: bool,
    answer_length: int,
    success: bool,
    sources: list[str],
    log_file: str = DEFAULT_LOG_FILE,
):
    ensure_log_dir(os.path.dirname(log_file) or LOG_DIR)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "query": query,
        "chunks_found": chunks_found,
        "answer_length": answer_length,
        "success": success,
        "sources": sources,
    }
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def load_logs(log_file: str = DEFAULT_LOG_FILE) -> list[dict]:
    if not os.path.isfile(log_file):
        return []
    entries = []
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    return entries


def analyze_logs(log_file: str = DEFAULT_LOG_FILE) -> dict:
    entries = load_logs(log_file)
    total = len(entries)
    if total == 0:
        return {"total": 0, "message": "No log entries found"}

    found_count = sum(1 for e in entries if e.get("chunks_found"))
    success_count = sum(1 for e in entries if e.get("success"))
    no_chunks = [e for e in entries if not e.get("chunks_found")]
    unsupported_topics = {}
    for e in no_chunks:
        topic = _extract_topic(e.get("query", ""))
        unsupported_topics[topic] = unsupported_topics.get(topic, 0) + 1

    avg_length = (
        sum(e.get("answer_length", 0) for e in entries) / total if total else 0
    )

    topic_stats = {}
    for e in entries:
        topic = _extract_topic(e.get("query", ""))
        if topic not in topic_stats:
            topic_stats[topic] = {"count": 0, "success": 0}
        topic_stats[topic]["count"] += 1
        if e.get("success"):
            topic_stats[topic]["success"] += 1

    return {
        "total_queries": total,
        "queries_with_chunks": found_count,
        "queries_without_chunks": total - found_count,
        "successful_responses": success_count,
        "failed_responses": total - success_count,
        "success_rate_pct": round(success_count / total * 100, 1) if total else 0.0,
        "avg_answer_length_chars": round(avg_length, 1),
        "unsupported_topics": unsupported_topics,
        "topic_stats": topic_stats,
    }


def _extract_topic(query: str) -> str:
    q = query.lower()
    for prefix in ["who is ", "what is ", "where is ", "tell me about "]:
        if q.startswith(prefix):
            return q[len(prefix):].strip().rstrip("?").strip()
    return q[:50]
