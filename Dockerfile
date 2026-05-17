FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    langchain \
    langchain-community \
    faiss-cpu \
    sentence-transformers \
    transformers \
    torch \
    fastapi \
    uvicorn \
    pydantic \
    ollama \
    tqdm \
    "python-telegram-bot[job-queue]"

COPY knowledge_base/ knowledge_base/
COPY incoming_docs/ incoming_docs/
COPY faiss_index/ faiss_index/
COPY scripts/ scripts/

ENV PYTHONPATH=/app/scripts
ENV LLM_BACKEND=mock
ENV LLM_MODEL=

EXPOSE 8000

ENTRYPOINT ["python", "scripts/main.py"]

CMD ["api", "--host", "0.0.0.0", "--port", "8000"]
