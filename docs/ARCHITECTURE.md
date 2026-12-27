# Architecture

## The parts

```mermaid
flowchart LR
  UI["Angular frontend<br/>localhost:4200"] -- "/api, JSON" --> API["FastAPI backend<br/>localhost:8000"]
  API --> DB[("SQLite<br/>facts and text")]
  API --> FS["Upload folder<br/>original files"]
  API -- "document id" --> W["Background worker"]
  W --> DB
  W --> FS
  W --> V[("ChromaDB<br/>vectors")]
  API --> V
  API -- "question and passages" --> L["LLM provider<br/>optional"]
```

| Part | Responsible for | Never does |
|---|---|---|
| Frontend | Showing data, collecting input | Hold API keys, read files, decide what is allowed |
| API layer (`app/api`) | HTTP: parse input, choose status codes | Business rules |
| Services (`app/services`) | Rules, extraction, processing | Know about HTTP |
| Database (`app/db`) | Tables and constraints | Store original files |

## What happens to an upload

1. The browser sends the file to `POST /api/documents`.
2. The backend copies it to disk in 1 MB pieces, while computing its SHA-256 and enforcing the size limit.
3. It checks the bytes, not the name: PDF signature, Office zip contents, zip-bomb size, text encoding.
4. It saves the file under a random id, adds a database row and answers **202 Accepted**.
5. The worker thread runs the pipeline. Each stage saves its status and measured duration.
6. The frontend asks again every 0.8 seconds until the document is ready or failed.

```mermaid
flowchart LR
  E["extract"] --> C["clean"] --> K["chunk"] --> M["metadata"] --> B["embed"] --> S["store"] --> Q["searchable"]
```

The database is the source of truth for progress. If the server stops half-way, unfinished documents are
queued again at the next start.

## What happens to a question

```mermaid
flowchart TD
  Q["Question"] --> R["Rewrite a follow-up<br/>into a full question"]
  R --> E["Embed: 384 numbers"]
  E --> F["Find the Top-K nearest chunks"]
  F --> M{"Any above the<br/>minimum similarity?"}
  M -- no --> N["'Not found', no model called"]
  M -- yes --> P["Build the prompt"]
  P --> L["LLM writes, text is streamed"]
  L --> C["Remove invented citations, save"]
```

Two kinds of question skip the search by meaning, because no passage resembles them. "Explain chapter 2"
finds the pages by their heading. "Summarize this document" takes up to ten passages spread evenly.

- **Two databases, one truth.** SQLite holds the text and page of every chunk. ChromaDB holds only the
  vectors, under the same ids, and can be rebuilt from SQLite at any time.
- **Exact citations.** A chunk never crosses a page border. The model writes `[S1]`, and the backend
  compares every marker with the passages it really sent.
- **Old answers stay readable.** Each answer keeps its own copy of its sources, because indexing again
  replaces the chunks. Deleting a document erases these copies too. The answer itself stays in the
  conversation until that is deleted.
- **Providers are interchangeable.** `llm/base.py` describes what a provider must do. `claude.py` and
  `openai_style.py` do it, so the rest of the code never mentions a company.

### How the default settings were chosen

`scripts/measure_retrieval.py` asks 25 questions that the sample documents answer and 8 that they do not.

| Split | Size / overlap | Right page first | Right page in top 3 | Tokens in 3 passages |
|---|---|---|---|---|
| Sentences | 40 / 0 | 96% | 100% | 151 |
| Sentences | 80 / 20 | 92% | 96% | 306 |
| Sentences | 120 / 30 | 96% | 96% | 399 |
| Sentences | 200 / 0 | 88% | 100% | 516 |
| **Sentences** | **200 / 40** | **88%** | **100%** | **534** |
| Sentences | 250 / 50 | 88% | 100% | 558 |
| Fixed | 80 / 20 | 88% | 92% | 326 |
| Fixed | 200 / 40 | 88% | 100% | 527 |

One question is 4%, so most differences here are one or two questions: this test is too small to name a
winner. Size 200 is the default because every right page was in the top 3 and the model gets more context.
The minimum similarity is 0.20 because the weakest correct match scored 0.22. Some unanswerable questions
score higher (up to 0.35), so the prompt is the second guard.

## Database


```mermaid
erDiagram
  folders |o--o{ documents : "contains"
  documents ||--o{ pages : "has"
  documents ||--o{ processing_steps : "has"
  documents |o--o{ activities : "mentioned by"
  documents ||--o| document_indexes : "indexed as"
  documents ||--o{ chunks : "split into"
  conversations ||--o{ messages : "has"
  messages ||--o{ sources : "based on"
  documents |o--o{ sources : "quoted in"
  messages ||--o{ llm_calls : "cost"
  documents {
    string id PK
    string folder_id FK
    string sha256 UK
    string status
    string unit "page, slide or section"
    int page_count
  }
  pages {
    int id PK
    string document_id FK
    int number
    text raw_text
    text clean_text
    bool used_ocr
  }
  processing_steps {
    string document_id FK
    string stage
    string status
    float duration_ms
  }
  chunks {
    string id PK "also the id in ChromaDB"
    int page_number
    text text
    int token_count
  }
  document_indexes {
    string document_id PK
    int chunk_size
    string embedding_model
  }
  messages {
    int id PK
    string role
    text content
    string status
    json steps
  }
  sources {
    int number "S1, S2"
    text text "own copy"
    float score
    bool cited
  }
  llm_calls {
    string purpose
    int input_tokens
    int output_tokens
    float cost_usd
  }
```

`settings` is a small table of its own, with the choices made on the Settings page.

Deleting a document deletes its pages, steps, chunks and vectors. Deleting a folder keeps its documents.

Planned:

| Phase | Tables |
|---|---|
| 3 | `summaries`, `quizzes`, `questions`, `quiz_attempts`, `answers`, `flashcards`, `card_reviews` |
| 5 | `evaluation_sets`, `evaluation_runs`, `evaluation_results` |

Tables are created at start-up. That can add tables but not change existing ones, so Alembic migrations will
be added the first time a column changes. For PostgreSQL, set `DATABASE_URL` and install its driver. This has
not been tested yet.

## Decisions and their price

| Decision | Why | Price |
|---|---|---|
| FastAPI | Validation and API docs come from type hints; Python has the AI libraries | Two languages in the project |
| SQLite | No server to install | One writer at a time |
| One background thread | PyMuPDF is not thread-safe; no extra service to run | Documents wait in a line |
| Polling | Simple and survives restarts | Small extra requests while processing |
| Angular | Routing, HTTP, forms and testing in one framework, with a fixed structure | More to learn at the start |
| Signals and one `live()` function | Loading, polling and refreshing in one small file | We maintain it ourselves |
| ChromaDB | Runs inside the backend, no server, saves to disk | One more store to keep in step with SQLite |
| all-MiniLM-L6-v2 | Small, free, fast without a graphics card | English first; reads at most 256 tokens |
| Exact library versions | A newer `tokenizers` release broke the embedding model during development | We update them by hand |
| No LangChain | You see every step of the pipeline | A little more code of our own |

## Security

| Risk | Protection |
|---|---|
| Disguised, huge or bomb files | Content checks, size limits, page limit |
| Filename such as `../../x` | Files are named by random id |
| Another website posting to the API | Origin check, CORS list, Host check |
| Scripts inside a document | Text is shown as text; Angular escapes it |
| Instructions inside a document | Passages are marked as quotes in the user message, never in the system prompt, and cannot close their own mark. The model has no tools, so the worst case is a wrong answer |
| Links or HTML in a model's answer | Rendered without links, images or HTML, then sanitized |
| Leaked keys | `.env` is ignored by Git; the API never returns secrets |

There is no login. The app is meant for one person on their own computer.
