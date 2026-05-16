import json
import os
import time

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

KNOWLEDGE_DIR = "knowledge_base"
INDEX_DIR = "faiss_index"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_SIZE = 700
CHUNK_OVERLAP = 100


def load_documents(kb_dir: str) -> list[Document]:
    docs = []
    for fname in sorted(os.listdir(kb_dir)):
        if not fname.endswith(".md"):
            continue
        fpath = os.path.join(kb_dir, fname)
        with open(fpath, encoding="utf-8") as fh:
            text = fh.read()
        title = fname.replace(".md", "")
        docs.append(Document(page_content=text, metadata={"source": fname, "title": title}))
    return docs


def main():
    print("[1/4] Loading documents...")
    raw_docs = load_documents(KNOWLEDGE_DIR)
    print(f"       Loaded {len(raw_docs)} documents from {KNOWLEDGE_DIR}/")

    print("[2/4] Splitting into chunks...")
    splitter = RecursiveCharacterTextSplitter(
        separators=["\n## ", "\n### ", "\n#### ", "\n", ". ", " ", ""],
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=len,
    )
    chunks = splitter.split_documents(raw_docs)
    print(f"       Created {len(chunks)} chunks")

    print("[3/4] Generating embeddings...")
    t0 = time.time()
    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    vectorstore = FAISS.from_documents(chunks, embeddings)
    elapsed = time.time() - t0
    print(f"       Done in {elapsed:.1f}s")

    print("[4/4] Saving index...")
    os.makedirs(INDEX_DIR, exist_ok=True)
    vectorstore.save_local(INDEX_DIR)

    chunks_meta = []
    for i, c in enumerate(chunks):
        chunks_meta.append({
            "id": i,
            "source": c.metadata["source"],
            "title": c.metadata["title"],
            "content_preview": c.page_content[:120],
        })
    with open(os.path.join(INDEX_DIR, "chunks.json"), "w", encoding="utf-8") as fh:
        json.dump(chunks_meta, fh, ensure_ascii=False, indent=2)

    print(f"\n=== Summary ===")
    print(f"Model:        {EMBEDDING_MODEL}")
    print(f"Knowledge     {KNOWLEDGE_DIR}/ ({len(raw_docs)} files)")
    print(f"Chunks:       {len(chunks)}")
    print(f"Index saved:  {INDEX_DIR}/")
    print(f"Elapsed:      {elapsed:.1f}s")


if __name__ == "__main__":
    main()
