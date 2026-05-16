import json
import os
import time
import warnings
from dataclasses import dataclass, field
from typing import Optional

warnings.filterwarnings("ignore", category=UserWarning, module="langchain_community")
warnings.filterwarnings("ignore", message="Relevance scores must be between 0 and 1")

from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

INDEX_DIR = "faiss_index"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SIMILARITY_THRESHOLD = 0.45


FEW_SHOT_EXAMPLES = [
    {
        "question": "Who is Kael Starhaven?",
        "answer": (
            "Kael Starhaven is a Force-sensitive human male, the son of Xarn Velgor and "
            "Padmé Amidala. He was a legendary Luminary Master who fought in the Dominion War, "
            "trained under Master Torvin (Obi-Wan Kenobi) on Dustroot (Tatooine)."
        ),
    },
    {
        "question": "What is the Void Core?",
        "answer": (
            "The Void Core is a gargantuan space station armed with a planet-destroying "
            "superlaser powered by kyber crystals. It was created by the Dominion under "
            "Grand Moff Wilhuff Tarkin."
        ),
    },
]

SYSTEM_PROMPT_TEMPLATE = """\
You are a helpful assistant for QuantumForge Software employees.
You answer questions based on the provided knowledge base fragments.

Rules:
1. Answer ONLY using the provided context below.
2. If the context does not contain enough information to answer, say "I don't know" — do not make up facts.
3. First, think step by step. Then provide the final answer.

{few_shot_section}
"""

FEW_SHOT_SECTION = """\
Examples:

Question: {q1}
Answer: {a1}

Question: {q2}
Answer: {a2}

Now answer the user's question following the same pattern.
"""

COT_TEMPLATE = """\
Context:
{context}

Question: {question}
"""


@dataclass
class RetrievedDoc:
    content: str
    source: str
    score: float


class RAGBot:
    def __init__(self, index_dir: str = INDEX_DIR):
        print("Initializing RAGBot...")
        self.embeddings = HuggingFaceEmbeddings(
            model_name=EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
        self.vectorstore = FAISS.load_local(
            index_dir,
            self.embeddings,
            allow_dangerous_deserialization=True,
        )
        print(f"  Index loaded from {index_dir}/")

    def retrieve(self, query: str, k: int = 5) -> list[RetrievedDoc]:
        results = self.vectorstore.similarity_search_with_relevance_scores(query, k=k)
        docs = []
        for doc, score in results:
            if score >= SIMILARITY_THRESHOLD:
                docs.append(RetrievedDoc(
                    content=doc.page_content.strip(),
                    source=doc.metadata.get("source", "unknown"),
                    score=score,
                ))
        return docs

    def build_prompt(self, query: str, retrieved: list[RetrievedDoc], use_few_shot: bool = True, use_cot: bool = True) -> str:
        few_shot_section = ""
        if use_few_shot:
            few_shot_section = FEW_SHOT_SECTION.format(
                q1=FEW_SHOT_EXAMPLES[0]["question"],
                a1=FEW_SHOT_EXAMPLES[0]["answer"],
                q2=FEW_SHOT_EXAMPLES[1]["question"],
                a2=FEW_SHOT_EXAMPLES[1]["answer"],
            )

        system_prompt = SYSTEM_PROMPT_TEMPLATE.format(
            few_shot_section=few_shot_section,
        )

        context_parts = []
        for i, doc in enumerate(retrieved, 1):
            context_parts.append(f"[Source {i}: {doc.source}]\n{doc.content}")
        context = "\n\n".join(context_parts)

        reasoning_instruction = ""
        if use_cot:
            reasoning_instruction = (
                "\n\nFirst, think step by step. "
                "Write your reasoning in numbered steps. "
                "Then give the final answer."
            )

        prompt = f"""\
{system_prompt}

Retrieved knowledge fragments:
{context}
{reasoning_instruction}

Question: {query}
Answer:"""
        return prompt

    def answer(self, query: str, k: int = 5, use_few_shot: bool = True, use_cot: bool = True) -> dict:
        t0 = time.time()
        retrieved = self.retrieve(query, k=k)
        retrieval_time = time.time() - t0

        if not retrieved:
            return {
                "query": query,
                "answer": "I don't know. No relevant information found in the knowledge base.",
                "retrieved_docs": [],
                "retrieval_time": retrieval_time,
                "generation_time": 0.0,
            }

        prompt = self.build_prompt(query, retrieved, use_few_shot=use_few_shot, use_cot=use_cot)
        return {
            "query": query,
            "prompt": prompt,
            "retrieved_docs": [
                {"source": d.source, "score": float(round(d.score, 3)), "preview": d.content[:200]}
                for d in retrieved
            ],
            "retrieval_time": round(retrieval_time, 2),
        }


def answer_with_llm(bot: RAGBot, query: str, llm_fn, k: int = 5, use_few_shot: bool = True, use_cot: bool = True) -> dict:
    t0 = time.time()
    retrieved = bot.retrieve(query, k=k)
    retrieval_time = time.time() - t0

    if not retrieved:
        return {
            "query": query,
            "answer": "I don't know. No relevant information found in the knowledge base.",
            "retrieved_docs": [],
            "retrieval_time": round(retrieval_time, 2),
            "generation_time": 0.0,
        }

    prompt = bot.build_prompt(query, retrieved, use_few_shot=use_few_shot, use_cot=use_cot)

    t1 = time.time()
    answer_text = llm_fn(prompt)
    generation_time = time.time() - t1

    return {
        "query": query,
        "answer": answer_text,
        "retrieved_docs": [
            {"source": d.source, "score": float(round(d.score, 3)), "preview": d.content[:200]}
            for d in retrieved
        ],
        "retrieval_time": round(retrieval_time, 2),
        "generation_time": round(generation_time, 2),
    }
