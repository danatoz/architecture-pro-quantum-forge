import argparse
import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

from rag_bot import RAGBot, DefenseLevel, answer_with_llm
from llm_backends import create_llm

app = FastAPI(title="QuantumForge RAG Bot API")

bot: RAGBot = None
llm = None


class QueryRequest(BaseModel):
    query: str
    k: int = 5
    use_few_shot: bool = True
    use_cot: bool = True
    defense: str = "full"


class QueryResponse(BaseModel):
    query: str
    answer: str
    defense: str = "none"
    retrieved_docs: list
    retrieval_time: float
    generation_time: float


@app.on_event("startup")
def startup():
    global bot, llm
    backend = os.environ.get("LLM_BACKEND") or "mock"
    model = os.environ.get("LLM_MODEL") or None
    bot = RAGBot()
    llm = create_llm(backend, model)


@app.get("/health")
def health():
    return {"status": "ok", "llm_backend": os.environ.get("LLM_BACKEND", "mock")}


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest):
    try:
        defense_level = DefenseLevel(req.defense)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid defense level: {req.defense}. Options: none, pre_prompt, sanitize, full")

    result = answer_with_llm(
        bot, req.query, llm,
        k=req.k,
        use_few_shot=req.use_few_shot,
        use_cot=req.use_cot,
        defense=defense_level,
    )
    result.setdefault("defense", defense_level.value)
    return result


def main():
    parser = argparse.ArgumentParser(description="QuantumForge RAG Bot API")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--llm", choices=["mock", "huggingface", "ollama"], default=None)
    parser.add_argument("--model", type=str, default=None)
    args = parser.parse_args()

    if args.llm is not None:
        os.environ["LLM_BACKEND"] = args.llm
    if args.model:
        os.environ["LLM_MODEL"] = args.model

    print(f"Starting API on {args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
