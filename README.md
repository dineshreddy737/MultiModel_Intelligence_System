# PolicyTrace

A version-aware university policy assistant, built around evidence rather than a generic PDF chat. The fictional 2024–2025 handbook allows **10 calendar days** for a grade appeal; the 2025–2026 handbook allows **20 calendar days**. Both references point to PDF page 2. These are invented examples, not real university advice.

## Architecture

Text PDF + metadata → page-aware extraction → Postgres full-text index + optional pgvector embeddings → year/programme filter → keyword and vector retrieval with reciprocal rank fusion → evidence-bound answer → verified citation IDs and clickable PDF pages.

FastAPI serves the API and HTML UI. The default OpenAI embedding and answer models are separate; set one server-side `OPENAI_API_KEY` for both. An API key may incur charges. The document corpus is text-only; scanned PDFs/OCR, multiple chat models, web search, external actions, and fine-tuning are out of scope.

## Run with Docker

Requirements: Docker and Docker Compose. Copy `.env.example` to `.env` and add a key. Compose reads `.env` automatically; do not commit it.

```sh
cp .env.example .env
# Edit .env and set OPENAI_API_KEY
 docker compose up --build -d
 docker compose exec app python -m ingestion.run
```

Open http://localhost:8000. Ask “How many days do I have to appeal a grade?” and switch years. The ingestion command creates the schema and stores vectors when the key is configured. Run it again after adding a key so previously indexed passages have embeddings. `/docs` provides interactive API documentation. `GET /health` checks database connectivity, and `GET /documents` lists source metadata. If using Windows Command Prompt, use `copy .env.example .env` instead of `cp`.

Without a key, indexing and keyword retrieval work, and the UI displays evidence, but it deliberately returns `insufficient_evidence` instead of fabricating an AI answer. Hybrid retrieval uses keyword-only when no key is set.

## Run locally

Python 3.12 and a PostgreSQL database with pgvector installed are required. Create a virtual environment, install `requirements.txt`, set `DATABASE_URL` and `OPENAI_API_KEY` in your shell, and run:

```sh
python -m ingestion.run
uvicorn app.main:app --reload
```

The application does not automatically load `.env` outside Docker Compose. The database user must be allowed to create the `vector` extension. To use another embedding model, it must support the 1536-dimension output requested by the code; re-index the corpus whenever the model changes.

## Add a handbook

Place a text-based PDF directly in `data/`, add an entry to `data/documents.json` with a unique ID, source URL, academic year, programme (or null), effective dates and filename, then rerun ingestion. It calculates SHA-256 and replaces passages for each listed document transactionally; older versions stay available under different IDs. PDFs remain in `data/` for citations; do not place private PDFs there on a publicly accessible deployment. Academic-year metadata is the retrieval authority: effective dates are stored for provenance, not evaluated against a specific date.

Programme matching is case-insensitive and includes general documents. If programme is omitted and programme-specific passages are retrieved, the assistant requests clarification. Conflicts between otherwise applicable sources are reported by the model, which is not a deterministic conflict detector. Citation IDs are validated against retrieved passages, but this cannot prove that every generated claim is entailed; review the cited text. Avoid relying on the tool for official decisions.

## Evaluation and tests

```sh
python -m unittest discover -s tests -v
python -m evals.run
```

The labelled fixture compares keyword and hybrid passage recall@5. It is a tiny illustrative benchmark, not a production accuracy claim. Hybrid evaluation requires a key and documents indexed with embeddings. Evaluate citation support, abstention and conflict handling on a larger, independently reviewed dataset before real-world use.

## Deployment and operating limits

The Dockerfile runs as an unprivileged user. Point `DATABASE_URL` at hosted pgvector-enabled Postgres, configure the key as a secret, run the ingestion command as a one-off job, and expose port 8000 behind HTTPS. Never put secrets in frontend code. The per-process 20 requests/minute IP limit is for a demo; a public multi-instance deployment needs an authenticated shared gateway/rate limiter, request-size limits, spend controls, monitoring, backups, and a privacy policy. Access logs are disabled in Docker and app logs omit questions, keys and model outputs. No live deployment is included.

The PDF text and user questions are sent to the configured model provider when a key is used. Documents are treated as untrusted input in the model prompt, but prompt injection and hallucinations are not eliminated. Use fictional or approved material and do not upload sensitive documents without appropriate controls.
