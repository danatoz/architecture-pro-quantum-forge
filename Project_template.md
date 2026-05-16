# Project Template — QuantumForge RAG Bot

## Настройка окружения

```bash
python -m venv .venv
source .venv/bin/activate
pip install langchain faiss-cpu beautifulsoup4 lxml
```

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
```
