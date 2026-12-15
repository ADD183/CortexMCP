# CortexMCP

CortexMCP is a local Windows activity-memory capture prototype. It captures in
memory, extracts OCR or a local vision description, redacts sensitive values,
and stores only redacted Tier-1 measured data.

## Live dashboard demo

The React/Vite dashboard reads real, privacy-filtered sessions from the local
FastAPI service. It has no login or authentication. User mode is scoped to the
selected demo profile; Admin mode shows aggregate statistics only.

```powershell
npm install
npm run dev
```

The frontend defaults to `http://localhost:8000`; override it with
`VITE_API_URL`. Start PostgreSQL and the backend first, then open
`http://localhost:5173`.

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

Seed synthetic historical sessions for Priya, Rohan, and Sneha. These records
are tagged as demo data and can be removed without touching live activity:

```powershell
.\.venv\Scripts\python.exe -m scripts.seed_demo_data
.\.venv\Scripts\python.exe -m scripts.seed_demo_data --wipe
```

Grant capture consent, then run the dashboard API in its own PowerShell window:

```powershell
.\.venv\Scripts\python.exe -m cortex.cli consent
.\.venv\Scripts\python.exe -m uvicorn cortex.api:app --host 127.0.0.1 --port 8000
```

In another PowerShell window, start the frontend:

```powershell
npm install
npm run dev
```

For the live demo, switch to a user profile, start capture, use a few
non-sensitive apps for 1–2 minutes, then stop capture. The dashboard processes
the session and displays its stored summary; switch to Admin to see refreshed
aggregate stats. The existing local OCR/vision and embedding dependencies must
be installed and available for real capture and session compilation. The
dashboard API exposes `/health` for its PostgreSQL connection status.

### Manual demo checklist

- Confirm `/health` reports a connected database and the dashboard shows the
  backend as connected.
- Select a user profile and start capture; confirm the running badge, timer,
  and live episode count appear.
- Use a few non-sensitive apps for 1–2 minutes, then stop capture.
- Confirm processing completes and the session summary, gist table, and
  expandable episode rows appear.
- Open Admin and confirm user totals and usage bars refresh with the session.

Ollama runs separately from Docker. Pull the models configured in `.env`:

```powershell
ollama pull qwen2.5vl:3b
ollama pull qwen2.5:1.5b
```

Optional Tier-2 inference uses the text model to add an intent, a concise
summary, confidence, and evidence frame IDs to compiled episodes. It is off by
default; set `CORTEX_TIER2_ENABLED=true` in `.env` to enable it. Inference uses
redacted frame text and the configured local Ollama service. If the model is
unavailable, measured episodes are still stored without Tier-2 labels. Run
`.\.venv\Scripts\python.exe -m cortex.cli compile` to add labels to existing
episodes.

## Commands

```powershell
.\.venv\Scripts\python.exe -m cortex.cli doctor
.\.venv\Scripts\python.exe -m cortex.cli consent
.\.venv\Scripts\python.exe -m cortex.cli record
.\.venv\Scripts\python.exe -m cortex.cli record --status
.\.venv\Scripts\python.exe -m cortex.cli record --stop
.\.venv\Scripts\python.exe -m cortex.cli blocklist add "Example Client"
.\.venv\Scripts\python.exe -m cortex.cli blocklist list
.\.venv\Scripts\python.exe -m cortex.cli blocklist remove "Example Client"
.\.venv\Scripts\python.exe -m cortex.cli seed --count 25
.\.venv\Scripts\python.exe -m cortex.cli today
.\.venv\Scripts\python.exe -m cortex.cli day 2026-12-04
.\.venv\Scripts\python.exe -m cortex.cli context --hours 2
.\.venv\Scripts\python.exe -m cortex.cli apps
.\.venv\Scripts\python.exe -m cortex.cli patterns
.\.venv\Scripts\python.exe -m cortex.cli compile
.\.venv\Scripts\python.exe -m cortex.cli search "architecture" --top-k 5
.\.venv\Scripts\python.exe -m cortex.cli search "array problem" --day 2026-12-04 --app "Visual Studio Code"
```

The local MCP server can be started with
`.\.venv\Scripts\python.exe -m cortex.cli mcp`; it uses stdio and is intended
to be launched by an MCP client. Set `CORTEX_MCP_USER_ID` in `.env` to the one
profile it may access. Its `get_context` tool returns up to 25 redacted episode
summaries for the requested look-back window (greater than 0 and at most 24
hours). Its `get_activity` tool accepts timezone-aware ISO 8601 start/end
timestamps for a window of up to seven days, with optional app-name filtering
and a result limit of up to 50 episodes. Both tools return redacted summaries
and fail if the configured profile is unset or unknown.
The `get_day_summary` tool accepts one `YYYY-MM-DD` date interpreted as UTC and
returns exact daily totals plus up to 20 app/site groups.
The `get_patterns` tool reports repeated app/site usage over a rolling period
of 1–30 days, returning at most 20 patterns with at least two episodes.

### Claude Desktop extension

The local extension manifest and launcher are in `claude-extension/`. They
use the repository's existing virtual environment and `.env`; neither is
copied into the bundle. Configure the extension with the project folder and
its `.venv\Scripts\python.exe` path. From the repository root, build it with:

```powershell
npx --yes @anthropic-ai/mcpb validate .\claude-extension\manifest.json
npx --yes @anthropic-ai/mcpb pack .\claude-extension .\dist\CortexMCP.mcpb
```

The resulting extension is specific to this machine and repository location.
Do not package the repository root or share the `.mcpb` file without reviewing
its contents first.

`compile` groups stored redacted frames into deterministic episodes and stores
evidence frame IDs and local `sentence-transformers/all-MiniLM-L6-v2` embeddings.
The first compile or search may download the model weights; embedding inference
runs locally. Re-run `compile` after new frames are captured. `search` compares
only vectors produced by the configured embedding model and warns when it finds
vectors from another or an unknown model.

## OCR evaluation

The evaluation runner expects manually checked fixture pairs:
`tests/ocr_eval/images/NN_name.png` and
`tests/ocr_eval/truth/NN_name.txt`. It pairs by basename and reports character
error rate, word error rate, and mean runtime for the baseline and configured
OCR variants. It reads fixture images in memory and does not save screenshots.
Run it only after adding the non-sensitive fixtures:

```powershell
.\.venv\Scripts\python.exe scripts\eval_ocr.py
```

OCR runtime options use `CORTEX_OCR_*` settings in `.env`; defaults keep the
current PSM 11 and baseline preprocessing until the fixture comparison is run.

App, domain, health-portal substring, and title-keyword exclusions are editable
through the `CORTEX_BLOCKED_*` lists in `.env`. App matching uses process-name
stems; configured domains match only the exact host or a dot-boundary suffix.
Private-mode titles containing `InPrivate` or `Incognito` are skipped before
screenshots. Client/company names are managed in PostgreSQL and redacted from
extracted text and window titles before frame writes. Changes are picked up by
the capture worker on its next capture attempt:

```powershell
.\.venv\Scripts\python.exe -m cortex.cli blocklist add "Example Client"
.\.venv\Scripts\python.exe -m cortex.cli blocklist list
.\.venv\Scripts\python.exe -m cortex.cli blocklist remove "Example Client"
```

`blocklist import-json <path>` can seed names from an older JSON file. After
import, PostgreSQL is the source of truth; the JSON file is not watched.

The recorder captures on foreground-window/title changes, mouse clicks, scrolls,
and after a 1.5-second pause in typing. It enforces a two-second minimum between
captures by default; change `CORTEX_CAPTURE_INTERVAL_SECONDS` in `.env` to adjust
that minimum. Screenshots are processed in memory and are not saved as image or
video files. Grant consent before starting:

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
