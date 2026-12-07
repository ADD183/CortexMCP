# CortexMCP

CortexMCP is a local Windows activity-memory capture prototype. It captures in
memory, extracts OCR or a local vision description, redacts sensitive values,
and stores only redacted Tier-1 measured data.

## Setup

```powershell
python -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -e .
copy .env.example .env
```

If Tesseract is not on `PATH`, set `CORTEX_TESSERACT_CMD` in `.env` to the
absolute path of `tesseract.exe`.

Set `POSTGRES_PASSWORD` in `.env` to a local password and use the same password
in both database DSNs. The supplied DSNs use `127.0.0.1:5433` so they connect
directly to the container's IPv4 binding without conflicting with a PostgreSQL
service already listening on port 5432.

Start PostgreSQL with pgvector and apply the database migrations:

```powershell
docker compose up -d
.\.venv\Scripts\python.exe -m cortex.cli migrate
```

Ollama runs separately from Docker. Pull the models configured in `.env`:

```powershell
ollama pull qwen2.5vl:3b
ollama pull qwen2.5:1.5b
```

## Commands

```powershell
.\.venv\Scripts\python.exe -m cortex.cli doctor
.\.venv\Scripts\python.exe -m cortex.cli consent
.\.venv\Scripts\python.exe -m cortex.cli record
.\.venv\Scripts\python.exe -m cortex.cli record --status
.\.venv\Scripts\python.exe -m cortex.cli record --stop
.\.venv\Scripts\python.exe -m cortex.cli seed --count 25
.\.venv\Scripts\python.exe -m cortex.cli today
.\.venv\Scripts\python.exe -m cortex.cli day 2026-12-04
.\.venv\Scripts\python.exe -m cortex.cli context --hours 2
.\.venv\Scripts\python.exe -m cortex.cli apps
.\.venv\Scripts\python.exe -m cortex.cli patterns
.\.venv\Scripts\python.exe -m cortex.cli search "architecture"
```

The recorder samples the active screen every five seconds by default. Change
`CORTEX_CAPTURE_INTERVAL_SECONDS` in `.env` to adjust the interval. Captured
screenshots are processed from memory and are not saved as image or video files.
Grant consent before starting:

```powershell
.\.venv\Scripts\python.exe -m cortex.cli consent
.\.venv\Scripts\python.exe -m cortex.cli record
```

Check or stop the background recorder with `record --status` or `record --stop`.

## Privacy

- Screenshots are never written to disk.
- Excluded apps and domains are checked before screenshot capture.
- OCR text is redacted before the database sink receives it.
- Redaction logs contain rule names and counts only.
- Key and click handling stores counts, never key names or coordinates.

Run tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\ruff.exe check cortex tests
