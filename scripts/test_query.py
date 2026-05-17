import os

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

INDEX_DIR = "faiss_index"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

embeddings = HuggingFaceEmbeddings(
    model_name=EMBEDDING_MODEL,
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True},
)

vectorstore = FAISS.load_local(
    INDEX_DIR,
    embeddings,
    allow_dangerous_deserialization=True,
)

queries = [
    "Who is Kael Starhaven?",
    "What is the Void Core?",
    "Tell me about the planet Dustroot",
    "What is a Synth Flux user?",
    "What is a Luminary?",
]

for q in queries:
    print(f"\n{'='*60}")
    print(f"Query: {q}")
    print(f"{'='*60}")
    results = vectorstore.similarity_search(q, k=3)
    for i, doc in enumerate(results, 1):
        src = doc.metadata["source"]
        preview = doc.page_content[:250].replace("\n", " ")
        print(f"\n  [{i}] Source: {src}")
        print(f"       {preview}...")
