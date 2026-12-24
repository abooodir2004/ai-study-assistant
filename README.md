# AI Study Assistant

A full-stack app that turns lecture notes, slides and PDFs into searchable study material.
It is built in phases, and each phase is a working app.

| Phase | Contents | State |
|---|---|---|
| 1 | Dashboard, uploads, text extraction, OCR, folders, preview | **Built** |
| 2 | Chunking, embeddings, vector search, cited answers from an LLM | Planned |
| 3 | Summaries, quizzes, maths explanations, flashcards | Planned |
| 4 | Visual lab that shows each AI stage at work | Planned |
| 5 | Document comparison, evaluation, learning analytics | Planned |

Pages for later phases are in the menu and marked with their phase. No API key is needed for Phase 1.

Built with Angular, FastAPI and SQLite.

## Run it on Windows

You need [Python 3.11+](https://www.python.org/downloads/) and [Node.js 24 LTS](https://nodejs.org/) (22.22.3 or newer also works).
In VS Code, open two terminals (Terminal > New Terminal).

**Terminal 1, the backend**

```powershell
cd backend
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2, the frontend**

```powershell
cd frontend
npm install
npm start
```

Open <http://localhost:4200> and choose **Load sample documents**. Next time, only the last line of
each block is needed.

If PowerShell refuses to run `npm`, use `npm.cmd` instead.

<details><summary>macOS and Linux</summary>

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
# second terminal
cd frontend && npm install && npm start
```

</details>

### Optional: read scanned PDFs

Scanned pages are pictures, so they need OCR. Install
[Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html). If the Settings page still says
it is missing, copy `backend/.env.example` to `backend/.env` and set `TESSERACT_CMD` to the full path of
`tesseract.exe`. Then restart the backend and use **Process again** on the document.

## Configuration

All settings are optional and listed in [`backend/.env.example`](backend/.env.example). Copy it to
`backend/.env` to change them. `.env` and your documents (`backend/data/`) are ignored by Git.

## Test it

```powershell
cd backend
.venv\Scripts\python -m pytest        # behaviour, damaged files and security checks
.venv\Scripts\python -m ruff check .  # code style
cd ..\frontend
npm test -- --watch=false             # interface tests
npm run check:tokens                  # colors come from the design system
npm run build                         # type check and production build
```

## Project structure

```
backend/
  app/
    main.py            builds the app and connects the parts
    api/               HTTP endpoints, kept thin
    schemas/           request and response shapes (Pydantic)
    services/          the real work
      pipeline.py      runs and times the processing stages
      extraction/      one parser per file type
      cleaning.py      raw text to clean text
      ocr.py           scanned pages
      validation.py    checks what an upload really is
      storage.py       original files on disk
      documents.py     document and folder rules
      dashboard.py     dashboard numbers
    db/                tables and database connection
    core/              settings, errors, request checks
  sample_data/         five sample documents
  scripts/             recreates the samples
  tests/
frontend/src/app/
  app.ts, app.routes.ts  page frame, menu and addresses
  core/                API client, live data, types, navigation
  shared/              reusable interface parts
  pages/               one component per page
docs/                  architecture and API
```

More detail: [architecture](docs/ARCHITECTURE.md), [API](docs/API.md) and [design system](docs/DESIGN_SYSTEM.md).

## Known limits in Phase 1

- One user, on their own computer. There is no login, so do not put it on the internet.
- DOCX and TXT files are divided into sections, because those formats store no page numbers.
- Equations made with Word's equation editor are not extracted. The app warns you when this happens.
- Complex PDF formulas and tables can lose their layout.
