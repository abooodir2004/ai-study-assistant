# API

Base address: `http://localhost:8000/api`. With the backend running, <http://localhost:8000/docs> has an
interactive version where every endpoint can be tried.

| Method and path | Purpose | Success |
|---|---|---|
| `GET /health` | Is the server and database alive? | 200 |
| `GET /system` | Limits, database type, OCR availability | 200 |
| `GET /dashboard` | All dashboard numbers | 200 |
| `POST /samples` | Load the sample documents | 202 |
| `POST /documents` | Upload files (form fields `files`, optional `folder_id`) | 202 |
| `GET /documents` | List; filters `folder_id` (an id or `none`) and `search` | 200 |
| `GET /documents/{id}` | One document with its pipeline steps | 200 |
| `GET /documents/{id}/pages` | Raw and clean text; `offset`, `limit` (1 to 100) | 200 |
| `PATCH /documents/{id}` | Change `name` or `folder_id` (`null` removes it from its folder) | 200 |
| `POST /documents/{id}/reprocess` | Run the pipeline again | 202 |
| `DELETE /documents/{id}` | Delete the document, its text and its file | 204 |
| `GET /folders` | List folders with document counts | 200 |
| `POST /folders` | Create, body `{"name": "Week 1"}` | 201 |
| `PATCH /folders/{id}` | Rename | 200 |
| `DELETE /folders/{id}` | Delete the folder, keep its documents | 204 |

## Uploading

One bad file does not block the others, so the answer has two lists:

```json
{
  "accepted": [{ "id": "0b1c…", "name": "notes", "status": "queued", "steps": [] }],
  "rejected": [{ "filename": "fake.pdf", "reason": "This file is named .pdf but is not a PDF." }]
}
```

**202** means "accepted, not finished". Ask `GET /documents/{id}` until `status` is `ready` or `failed`.
A failed document explains itself in `error_message`.

## Errors

Every error has the form `{"detail": "…"}`. For invalid input (422), `detail` can be a list of problems.

| Code | Meaning |
|---|---|
| 400 | Unknown Host header |
| 403 | Request came from another website |
| 404 | No such document or folder |
| 409 | Conflict: name taken, or the document is being processed |
| 411, 413 | Upload without a declared size, or too large |
| 422 | Invalid input |
| 500 | A bug. Details are in the backend's terminal, not in the answer |
