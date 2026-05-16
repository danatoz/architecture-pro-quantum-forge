import argparse
import sys

from rag_bot import RAGBot, answer_with_llm
from llm_backends import create_llm


def print_result(result: dict):
    print(f"\n{'='*60}")
    print(f"Query: {result['query']}")
    print(f"{'='*60}")

    ans = result.get("answer", "(no answer generated)")
    print(f"\nAnswer:\n{ans}\n")

    if result.get("retrieved_docs"):
        print("Retrieved chunks:")
        for d in result["retrieved_docs"]:
            print(f"  [{d['score']}] {d['source']}: {d['preview'][:100]}...")

    rt = result.get("retrieval_time", 0)
    gt = result.get("generation_time", 0)
    if rt:
        print(f"\nTimes: retrieval={rt}s", end="")
    if gt:
        print(f"  generation={gt}s", end="")
    if rt or gt:
        print()


def repl():
    parser = argparse.ArgumentParser(description="QuantumForge RAG Bot (REPL)")
    parser.add_argument("--llm", choices=["mock", "huggingface", "ollama"], default="mock",
                        help="LLM backend (default: mock)")
    parser.add_argument("--model", type=str, default=None,
                        help="Model name for huggingface/ollama")
    parser.add_argument("--no-few-shot", action="store_true",
                        help="Disable few-shot examples")
    parser.add_argument("--no-cot", action="store_true",
                        help="Disable chain-of-thought")
    parser.add_argument("query", nargs="*", help="Single query (omit for interactive mode)")
    args = parser.parse_args()

    print("Loading RAGBot...")
    bot = RAGBot()
    llm = create_llm(args.llm, args.model)
    print("Ready. Type 'quit' or 'exit' to stop.\n")

    use_few_shot = not args.no_few_shot
    use_cot = not args.no_cot

    if args.query:
        query = " ".join(args.query)
        result = answer_with_llm(bot, query, llm, use_few_shot=use_few_shot, use_cot=use_cot)
        print_result(result)
        return

    while True:
        try:
            query = input(">>> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break
        if not query:
            continue
        if query.lower() in ("quit", "exit"):
            break

        result = answer_with_llm(bot, query, llm, use_few_shot=use_few_shot, use_cot=use_cot)
        print_result(result)


if __name__ == "__main__":
    repl()
