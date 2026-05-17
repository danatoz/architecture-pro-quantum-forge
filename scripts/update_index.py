#!/usr/bin/env python3
"""
update_index.py — Incremental index update for QuantumForge RAG Bot.

Scans knowledge_base/ and incoming_docs/ for new/changed files,
updates the FAISS vector index, and logs the process.

Usage:
    python scripts/update_index.py                           # single run
    python scripts/update_index.py --dry-run                 # scan only, no changes
    python scripts/update_index.py --watch --interval 86400  # loop every 24h
"""

import argparse
import hashlib
import json
import logging
import os
import shutil
import sys
import time

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

KNOWLEDGE_DIR = "knowledge_base"
INCOMING_DIR = "incoming_docs"
INDEX_DIR = "faiss_index"
TRACKING_FILE = os.path.join(INDEX_DIR, "indexed_files.json")
LOGS_DIR = os.path.join(INDEX_DIR, "history")

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_SIZE = 700
CHUNK_OVERLAP = 100
SPLIT_SEPARATORS = ["\n## ", "\n### ", "\n#### ", "\n", ". ", " ", ""]

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("update_index")


def file_hash(filepath: str) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_docs_from_dir(directory: str) -> list[Document]:
    docs = []
    if not os.path.isdir(directory):
        return docs
    for fname in sorted(os.listdir(directory)):
        if not fname.endswith(".md"):
            continue
        fpath = os.path.join(directory, fname)
        with open(fpath, encoding="utf-8") as fh:
            text = fh.read()
        title = fname.replace(".md", "")
        docs.append(Document(page_content=text, metadata={"source": fname, "title": title}))
    return docs


def split_docs(raw_docs: list[Document]) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        separators=SPLIT_SEPARATORS,
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
    )
    return splitter.split_documents(raw_docs)


def load_tracking() -> dict:
    if os.path.isfile(TRACKING_FILE):
        with open(TRACKING_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_tracking(tracked: dict):
    os.makedirs(INDEX_DIR, exist_ok=True)
    with open(TRACKING_FILE, "w", encoding="utf-8") as f:
        json.dump(tracked, f, ensure_ascii=False, indent=2)


def get_current_snap(dirs: list[str]) -> dict[str, str]:
    snap = {}
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for fname in sorted(os.listdir(d)):
            if not fname.endswith(".md"):
                continue
            fpath = os.path.join(d, fname)
            snap[f"{d}:{fname}"] = file_hash(fpath)
    return snap


def collect_all_docs(knowledge_dir: str, incoming_dir: str) -> list[Document]:
    docs = load_docs_from_dir(knowledge_dir)
    incoming = load_docs_from_dir(incoming_dir)
    docs.extend(incoming)
    return docs


def rebuild_full_index(docs: list[Document]) -> FAISS:
    logger.info("Starting full index rebuild...")
    t0 = time.time()
    chunks = split_docs(docs)
    logger.info(f"Split into {len(chunks)} chunks")

    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    vectorstore = FAISS.from_documents(chunks, embeddings)
    elapsed = time.time() - t0
    logger.info(f"Index rebuilt in {elapsed:.1f}s — {len(chunks)} chunks total")
    return vectorstore


def incremental_add(vectorstore: FAISS, new_docs: list[Document]) -> FAISS:
    logger.info(f"Incrementally adding {len(new_docs)} new documents...")
    t0 = time.time()
    chunks = split_docs(new_docs)
    logger.info(f"Split into {len(chunks)} new chunks")
    vectorstore.add_documents(chunks)
    elapsed = time.time() - t0
    logger.info(f"Added {len(chunks)} chunks in {elapsed:.1f}s")
    return vectorstore


def save_index(vectorstore: FAISS):
    os.makedirs(INDEX_DIR, exist_ok=True)
    vectorstore.save_local(INDEX_DIR)
    logger.info(f"Index saved to {INDEX_DIR}/")


def move_incoming_to_kb(incoming_dir: str, knowledge_dir: str):
    if not os.path.isdir(incoming_dir):
        return
    moved = 0
    for fname in sorted(os.listdir(incoming_dir)):
        if not fname.endswith(".md"):
            continue
        src = os.path.join(incoming_dir, fname)
        dst = os.path.join(knowledge_dir, fname)
        if os.path.isfile(dst):
            logger.warning(f"File {fname} already exists in {knowledge_dir}, skipping move")
            continue
        shutil.move(src, dst)
        logger.info(f"Moved {fname} → {knowledge_dir}/")
        moved += 1
    if moved == 0:
        logger.info("No files to move from incoming_docs/")
    else:
        logger.info(f"Moved {moved} files")


def log_stats(total_chunks: int, elapsed: float, errors: list[str]):
    os.makedirs(LOGS_DIR, exist_ok=True)
    entry = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "total_chunks": total_chunks,
        "elapsed_seconds": round(elapsed, 1),
        "errors": errors,
    }
    log_path = os.path.join(LOGS_DIR, "update_history.jsonl")
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def run_update(dry_run: bool = False) -> dict:
    errors = []
    t_start = time.time()

    tracked = load_tracking()
    current_snap = get_current_snap([KNOWLEDGE_DIR, INCOMING_DIR])
    all_source_dirs = [KNOWLEDGE_DIR, INCOMING_DIR]

    new_files = {}
    changed_files = {}
    deleted_files = []

    for key, h in current_snap.items():
        if key in tracked:
            if tracked[key] != h:
                changed_files[key] = h
        else:
            new_files[key] = h

    for key in tracked:
        if key not in current_snap:
            deleted_files.append(key)

    if not new_files and not changed_files and not deleted_files:
        logger.info("No changes detected — index is up to date")
        elapsed = time.time() - t_start
        return {"status": "up_to_date", "elapsed": round(elapsed, 1)}

    logger.info(f"New files:      {len(new_files)}")
    logger.info(f"Changed files:  {len(changed_files)}")
    logger.info(f"Deleted files:  {len(deleted_files)}")

    if dry_run:
        elapsed = time.time() - t_start
        logger.info(f"DRY RUN — exiting before any changes (elapsed: {elapsed:.1f}s)")
        return {"status": "dry_run", "new": len(new_files), "changed": len(changed_files), "deleted": len(deleted_files)}

    no_tracking = not os.path.isfile(TRACKING_FILE)
    needs_rebuild = bool(deleted_files) or no_tracking or not os.path.isfile(os.path.join(INDEX_DIR, "index.faiss"))
    if needs_rebuild:
        logger.info("Full rebuild required (deletions detected or no existing index)")
        all_docs = collect_all_docs(KNOWLEDGE_DIR, INCOMING_DIR)
        vectorstore = rebuild_full_index(all_docs)
    elif new_files or changed_files:
        new_doc_sources = {k.split(":", 1)[1] for k in list(new_files.keys()) + list(changed_files.keys())
                           if k.split(":", 1)[0] == INCOMING_DIR}
        changed_docs_in_kb = [k.split(":", 1)[1] for k in changed_files if k.split(":", 1)[0] == KNOWLEDGE_DIR]
        source_dirs = set()
        for key in list(new_files.keys()) + list(changed_files.keys()):
            source_dirs.add(key.split(":", 1)[0])

        new_raw = []
        for sd in source_dirs:
            for fname in os.listdir(sd):
                if not fname.endswith(".md"):
                    continue
                doc_key = f"{sd}:{fname}"
                if doc_key in new_files or doc_key in changed_files:
                    fpath = os.path.join(sd, fname)
                    with open(fpath, encoding="utf-8") as fh:
                        text = fh.read()
                    title = fname.replace(".md", "")
                    new_raw.append(Document(page_content=text, metadata={"source": fname, "title": title}))

        embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
        vectorstore = FAISS.load_local(INDEX_DIR, embeddings, allow_dangerous_deserialization=True)
        vectorstore = incremental_add(vectorstore, new_raw)

    save_index(vectorstore)

    move_incoming_to_kb(INCOMING_DIR, KNOWLEDGE_DIR)

    updated_snap = get_current_snap([KNOWLEDGE_DIR])
    save_tracking(updated_snap)

    total_chunks = vectorstore.index.ntotal if hasattr(vectorstore, "index") else len(split_docs(collect_all_docs(KNOWLEDGE_DIR, INCOMING_DIR)))

    elapsed = time.time() - t_start
    log_stats(total_chunks, elapsed, errors)

    logger.info(f"Update complete — {total_chunks} chunks in index, {elapsed:.1f}s elapsed")
    return {
        "status": "updated",
        "new": len(new_files),
        "changed": len(changed_files),
        "deleted": len(deleted_files),
        "total_chunks": total_chunks,
        "elapsed": round(elapsed, 1),
    }


def watch(interval: int):
    logger.info(f"Watch mode enabled — checking every {interval}s ({(interval / 3600):.1f}h)")
    while True:
        run_update()
        logger.info(f"Sleeping for {interval}s...")
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description="Incremental FAISS index updater")
    parser.add_argument("--dry-run", action="store_true", help="Scan only, do not modify index")
    parser.add_argument("--watch", action="store_true", help="Run continuously with --interval")
    parser.add_argument("--interval", type=int, default=86400, help="Poll interval in seconds (default: 86400 = 24h)")
    args = parser.parse_args()

    if args.watch:
        watch(args.interval)
    else:
        result = run_update(dry_run=args.dry_run)
        print(f"\nResult: {json.dumps(result, indent=2)}")


if __name__ == "__main__":
    main()
