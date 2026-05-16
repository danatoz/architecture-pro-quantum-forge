# Project Template — QuantumForge RAG Bot

## Как запустить проект

### Быстрый старт (Docker Compose)

```bash
# 1. Клонировать репозиторий и перейти в ветку rag
git checkout rag

# 2. Запустить API + Ollama + REPL
docker compose up -d rag-bot ollama

# 3. Дождаться загрузки модели (первый раз)
docker compose exec ollama ollama pull qwen2.5:0.5b

# 4. API доступен на http://localhost:8000
curl -s http://localhost:8000/health
```

### Запуск без Docker

```bash
# 1. Окружение
python -m venv .venv
source .venv/bin/activate
pip install langchain langchain-community faiss-cpu sentence-transformers \
            fastapi uvicorn pydantic ollama python-telegram-bot tqdm

# 2. Подготовка базы знаний (Задание 2)
.venv/bin/python scripts/fetch_knowledge.py
.venv/bin/python scripts/fetch_extra.py
.venv/bin/python scripts/replace_terms.py

# 3. Сборка индекса (Задание 3)
.venv/bin/python scripts/build_index.py

# 4. Запуск бота
PYTHONPATH=scripts .venv/bin/python scripts/api_bot.py               # REST API (порт 8000)
PYTHONPATH=scripts .venv/bin/python scripts/repl_bot.py              # REPL
PYTHONPATH=scripts .venv/bin/python scripts/telegram_bot.py          # Telegram
```

### Примеры запросов к API

```bash
curl -s http://localhost:8000/query \
  -H 'Content-Type: application/json' \
  -d '{"query":"Who is Kael Starhaven?"}' | jq .
```

```bash
curl -s http://localhost:8000/query \
  -H 'Content-Type: application/json' \
  -d '{"query":"What is the Void Core?"}' | jq .
```

```bash
curl -s http://localhost:8000/query \
  -H 'Content-Type: application/json' \
  -d '{"query":"What is a Synth Flux user?"}' | jq .
```

```bash
curl -s http://localhost:8000/query \
  -H 'Content-Type: application/json' \
  -d '{"query":"What is the capital of Finland?"}' | jq .
```

Параметры запроса:

| Поле | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `query` | string | — | Текст вопроса |
| `k` | int | 5 | Количество чанков для поиска |
| `use_few_shot` | bool | true | Включить Few-shot примеры |
| `use_cot` | bool | true | Включить Chain-of-Thought |

### Архитектура проекта

```
                    ┌─────────────┐
                    │  FastAPI    │ ← http://localhost:8000/query
                    │  (port 8000)│
                    └──────┬──────┘
                           │
               ┌───────────┴───────────┐
               │      RAGBot           │
               │  ┌─────────────────┐  │
               │  │  Retriever      │──┼──→ FAISS index (faiss_index/)
               │  │  (top-k chunks) │  │
               │  ├─────────────────┤  │
               │  │  Prompt Builder │  │ ← Few-shot + CoT
               │  │  (system + ctx) │  │
               │  ├─────────────────┤  │
               │  │  LLM Backend    │──┼──→ Ollama / HuggingFace / Mock
               │  └─────────────────┘  │
               └───────────────────────┘
```

***

## Задание 2 — Подготовка базы знаний

**Предметная область:** Star Wars (Wookieepedia — starwars.fandom.com)

**Словарь замен:** 183 пары оригинал → вымышленное имя (персонажи, планеты, технологии, понятия, расы)

Примеры замен:
> Luke Skywalker → Kael Starhaven  
> Darth Vader → Xarn Velgor  
> The Force → Synth Flux  
> Jedi → Luminary  
> Tatooine → Dustroot  
> Death Star → Void Core

### Команды для воспроизведения

```bash
# 1. Загрузка 52 страниц с Fandom API (очистка HTML → plain text)
.venv/bin/python scripts/fetch_knowledge.py
.venv/bin/python scripts/fetch_extra.py

# 2. Замена терминов по словарю (raw_docs/ → knowledge_base/)
.venv/bin/python scripts/replace_terms.py
```

### Структура результата

| Путь | Описание |
| --- | --- |
| `scripts/terms_map.json` | Словарь замен (183 записи в 6 категориях) |
| `scripts/fetch_knowledge.py` | Скрипт загрузки и очистки HTML |
| `scripts/fetch_extra.py` | Дополнительная загрузка недостающих страниц |
| `scripts/replace_terms.py` | Скрипт подстановки вымышленных терминов |
| `raw_docs/` | Промежуточные оригинальные тексты (52 файла) |
| `knowledge_base/` | **Финальная база знаний** — 52 документа с заменёнными терминами + `terms_map.json` |

### Проверка

Оригинальные термины Star Wars не найдены в финальной базе:

```bash
.venv/bin/python -c "
import os
terms = ['Skywalker','Vader','Jedi','Sith','Tatooine','Lightsaber',
         'Millennium Falcon','Death Star','The Force','Stormtrooper']
kb = os.listdir('knowledge_base')
for t in terms:
    for f in kb:
        if f == 'terms_map.json': continue
        with open(f'knowledge_base/{f}') as fh:
            if t in fh.read():
                print(f'LEAK: {t} in {f}')
print('Done. If no leaks above — all clear.')
"

## Задание 3 — Векторный индекс

**Модель эмбеддингов:** `sentence-transformers/all-MiniLM-L6-v2` (384-мерные векторы)

**Чанкинг:** `RecursiveCharacterTextSplitter` (chunk_size=700, chunk_overlap=100)

### Команды для воспроизведения

```bash
# Установка зависимостей для эмбеддингов
pip install sentence-transformers langchain-community

# Сборка индекса (загружает docs → чанки → эмбеддинги → FAISS)
.venv/bin/python scripts/build_index.py
```

### Структура результата

| Путь | Описание |
| --- | --- |
| `scripts/build_index.py` | Скрипт сборки векторного индекса |
| `scripts/test_query.py` | Скрипт проверки поиска по индексу |
| `faiss_index/index.faiss` | FAISS-индекс (16 MB) |
| `faiss_index/index.pkl` | Сериализованные документы и метаданные (7.2 MB) |
| `faiss_index/chunks.json` | Метаданные чанков (id, source, preview) |

### Результаты сборки

| Метрика | Значение |
| --- | --- |
| Документов | 52 |
| Чанков | 10917 |
| Размерность | 384 |
| Время индексации | 92 сек |

### Проверка поиска

```bash
.venv/bin/python scripts/test_query.py
```

Пример запроса: `"What is the Void Core?"` → находит релевантные чанки из `death_star.md` (Void Core = Death Star).

Пример запроса: `"Who is Kael Starhaven?"` → находит чанки из `luke_skywalker.md`, `ahsoka_tano.md` (Kael Starhaven = Luke Skywalker).

Пример запроса: `"Tell me about the planet Dustroot"` → находит чанки из `tatooine.md` (Dustroot = Tatooine).

## Задание 4 — RAG-бот с техниками промптинга

**Архитектура:** RAG-пайплайн с плагинными LLM-бэкендами

**Техники:**
- **Few-shot** — 2 предопределённых примера в промпте (Kael Starhaven, Void Core)
- **Chain-of-Thought** — инструкция в system-промпте: «сначала размышляй по шагам, потом отвечай»
- **I don't know** — порог релевантности 0.45; если чанки ниже порога — бот отвечает «I don't know»

### LLM-бэкенды

| Бэкенд | Команда | Описание |
| --- | --- | --- |
| `mock` | `--llm mock` | Извлекает ответ напрямую из контекста (всегда доступен) |
| `huggingface` | `--llm huggingface` | Локальная модель (`google/flan-t5-small`, CPU) |
| `ollama` | `--llm ollama --model qwen2.5:0.5b` | Локальный Ollama-сервер |

### Команды для запуска

```bash
# Установка зависимостей
pip install fastapi uvicorn pydantic transformers torch ollama python-telegram-bot

# REPL-режим (интерактивный)
PYTHONPATH=scripts .venv/bin/python scripts/repl_bot.py

# REPL с HuggingFace
PYTHONPATH=scripts .venv/bin/python scripts/repl_bot.py --llm huggingface

# API-режим (FastAPI, порт 8000)
PYTHONPATH=scripts .venv/bin/python scripts/api_bot.py

# Telegram-бот (требуется TELEGRAM_TOKEN)
export TELEGRAM_TOKEN="your_bot_token_here"
PYTHONPATH=scripts .venv/bin/python scripts/telegram_bot.py

# Через единую точку входа
.venv/bin/python scripts/main.py repl
.venv/bin/python scripts/main.py api --port 8000
.venv/bin/python scripts/main.py telegram
```

### Структура результата

| Путь | Описание |
| --- | --- |
| `scripts/rag_bot.py` | Ядро RAG-бота: загрузка индекса, ретривер, сборка промптов (Few-shot + CoT) |
| `scripts/llm_backends.py` | Плагинные LLM-бэкенды (Mock, HuggingFace, Ollama) |
| `scripts/repl_bot.py` | Консольный интерфейс (REPL) |
| `scripts/api_bot.py` | REST API на FastAPI (endpoint `/query`, `/health`) |
| `scripts/telegram_bot.py` | Telegram-бот (команды /start, /help, /mode) |
| `scripts/main.py` | Единая точка входа |
| `Dockerfile` | Контейнер с ботом + индексом |
| `compose.yaml` | Docker Compose (api + repl + telegram + ollama) |

### Примеры успешных диалогов

```
>>> Who is Kael Starhaven?
Answer: Kael Starhaven — Force-sensitive human male, legendary Luminary Master,
son of Xarn Velgor, born on Dustroot. Trained by Master Torvin.
(Sources: ahsoka_tano.md, luke_skywalker.md, obi-wan_kenobi.md)

>>> What is the Void Core?
Answer: The Void Core is a gargantuan space station with a planet-destroying
superlaser, powered by kyber crystals. Created by Grand Moff Wilhuff Tarkin.
(Sources: death_star.md, wedge_antilles.md)

>>> Tell me about planet Dustroot
Answer: Dustroot is a hot desert planet in the Outer Rim. Homeworld of Jawas
and Tusken Raiders. Birthplace of Kael Starhaven.
(Sources: tatooine.md)

>>> What is a Synth Flux user?
Answer: A Synth Flux user is a Force-sensitive being who can manipulate the
Synth Flux energy field. Also called a Luminary.
(Sources: obi-wan_kenobi.md, holocron.md, luke_skywalker.md)
```

### Примеры «Я не знаю»

```
>>> What is the capital of Finland?
Answer: I don't know. No relevant information found in the knowledge base.

>>> How do I deploy a Django app?
Answer: I don't know. No relevant information found in the knowledge base.
```

### Docker

```bash
# Сборка всех образов
docker compose build

# Запуск API (порт 8000)
docker compose up rag-bot

# REPL-режим
docker compose run rag-bot-repl

# Telegram-бот (предварительно задать TELEGRAM_TOKEN)
export TELEGRAM_TOKEN="your_bot_token_here"
docker compose up rag-bot-telegram
```
