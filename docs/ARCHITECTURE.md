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
  API -. "Phase 2" .-> V[("Vector database")]
  API -. "Phase 2" .-> L["LLM provider"]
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
  E["extract<br/>Phase 1"] --> C["clean<br/>Phase 1"] --> K["chunk"] --> M["metadata"] --> B["embed"] --> S["store"] --> Q["searchable"]
  classDef later stroke-dasharray:4 4
  class K,M,B,S,Q later
```

The database is the source of truth for progress. If the server stops half-way, unfinished documents are
queued again at the next start.

## The RAG design for Phase 2

Question → clean the question → embed it → find the Top-K nearest chunks → drop weak matches → build a
prompt from them → LLM → answer → check that every citation refers to a chunk that was really sent.

Two Phase 1 decisions exist for this. Pages keep their number, so citations can be exact. Raw text is kept
beside clean text, so cleaning can be improved without uploading again.

External services needed later: one LLM provider (Claude, OpenAI or a compatible one). Embeddings can run
locally at no cost. Phase 1 needs none.

## Database

Built in Phase 1:

```mermaid
erDiagram
  folders |o--o{ documents : "contains"
  documents ||--o{ pages : "has"
  documents ||--o{ processing_steps : "has"
  documents |o--o{ activities : "mentioned by"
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
```

Deleting a document deletes its pages and steps. Deleting a folder keeps its documents.

Planned:

| Phase | Tables |
|---|---|
| 2 | `chunks`, `conversations`, `messages`, `citations`, `llm_calls` (tokens, latency, cost), `settings` |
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
| No LangChain | You see every step of the pipeline | A little more code of our own |

## Security

| Risk | Protection |
|---|---|
| Disguised, huge or bomb files | Content checks, size limits, page limit |
| Filename such as `../../x` | Files are named by random id |
| Another website posting to the API | Origin check, CORS list, Host check |
| Scripts inside a document | Text is shown as text; Angular escapes it |
| Instructions inside a document | Stored only as data. Phase 2 must also keep them out of the system prompt |
| Leaked keys | `.env` is ignored by Git; the API never returns secrets |

There is no login. The app is meant for one person on their own computer.
