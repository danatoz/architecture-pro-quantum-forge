import re
import warnings

warnings.filterwarnings("ignore", category=UserWarning, module="transformers")

HF_MODEL = "google/flan-t5-small"


def create_llm(backend: str = "mock", model_name: str = None):
    if backend == "mock":
        return MockLLM()
    elif backend == "huggingface":
        return HuggingFaceLLM(model_name or HF_MODEL)
    elif backend == "ollama":
        return OllamaLLM(model_name or "qwen2.5:0.5b")
    else:
        raise ValueError(f"Unknown backend: {backend}")


class MockLLM:
    def __init__(self):
        print("  LLM backend: Mock (constructs answer from context)")

    def __call__(self, prompt: str) -> str:
        context_match = re.search(r"Question: (.+?)\nAnswer:", prompt, re.DOTALL)
        query = context_match.group(1).strip() if context_match else ""

        answer = self._answer_from_context(prompt)
        if not answer:
            return (
                "I don't know. Based on the retrieved knowledge fragments, "
                "there is not enough information to answer this question."
            )

        return answer

    def _answer_from_context(self, prompt: str) -> str:
        context_match = re.search(
            r"Retrieved knowledge fragments:\n(.*?)(?:\n\nFirst,|\n\nQuestion:)",
            prompt,
            re.DOTALL,
        )
        if not context_match:
            return ""

        raw = context_match.group(1).strip()
        parts = re.split(r"\n\n(?=\[Source \d+:\s)", raw)
        sources = []
        texts = []
        for p in parts:
            m = re.match(r"\[Source \d+: (.+?)\]\s*\n(.+)", p, re.DOTALL)
            if m:
                sources.append(m.group(1))
                texts.append(m.group(2).strip())

        if not texts:
            return ""

        combined = texts[0][:600]
        for t in texts[1:]:
            remaining = 2000 - len(combined)
            if remaining < 120:
                break
            combined += "\n\n" + t[:remaining]

        src_str = ", ".join(dict.fromkeys(sources).keys())
        return (
            f"Based on the knowledge base, here is what I found:\n\n{combined}\n\n"
            f"(Sources: {src_str})"
        )


class HuggingFaceLLM:
    def __init__(self, model_name: str = HF_MODEL):
        self.model_name = model_name
        print(f"  LLM backend: HuggingFace ({model_name})")
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name)

    def __call__(self, prompt: str) -> str:
        inputs = self.tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
        outputs = self.model.generate(
            **inputs,
            max_new_tokens=256,
            do_sample=False,
        )
        return self.tokenizer.decode(outputs[0], skip_special_tokens=True)


class OllamaLLM:
    def __init__(self, model_name: str = "qwen2.5:0.5b"):
        self.model_name = model_name
        self._client = None
        print(f"  LLM backend: Ollama ({model_name})")

    def _get_client(self):
        if self._client is None:
            import ollama
            self._client = ollama.Client()
        return self._client

    def __call__(self, prompt: str) -> str:
        client = self._get_client()
        resp = client.generate(model=self.model_name, prompt=prompt)
        return resp["response"]
