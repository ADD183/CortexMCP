# CortexMCP Project Report

## 1. Purpose and current state

CortexMCP is a Windows-first local activity-memory prototype. It samples the
active monitor in memory, extracts text with Tesseract and a conditional local
Ollama vision fallback, redacts text, stores measured frame data in PostgreSQL,
and compiles frames into deterministic episodes for local semantic search. The
capture, database, compiler, search, OCR preparation, and privacy paths are
implemented. OCR quality and most end-to-end acceptance metrics remain
unmeasured. This report reflects the current code, not every target in the
[project brief](../copilot-instructions.md).

The requested `.github/copilot-instructions.md` and `docs/PRD.md` are not in
this checkout. The root `copilot-instructions.md` contains the project brief
used here.

## 2. Checkpoint 1 problem and goals

The brief addresses repeated loss of user context between AI sessions. Its
Checkpoint 1 goals are Windows capture, OCR/vision extraction, deletion of
screenshots after extraction, deterministic redaction, PostgreSQL storage, and
deterministic compilation. Fine-tuning, MCP serving, a dashboard, RBAC, and
accessibility-tree capture are deferred in the brief.

The recorder now uses Win32 foreground/title events and global input hooks to
trigger capture, with a two-second minimum interval and a delayed keystroke-pause
trigger. It also provides exclusions, OCR/vision routing, storage, compilation,
and CLI search. See [capture/worker.py](../cortex/capture/worker.py),
[capture/window.py](../cortex/capture/window.py), and
[capture/input.py](../cortex/capture/input.py).

## 3. Scope

| Status | Current scope |
| --- | --- |
| Implemented | Windows in-memory screen capture; Win32 foreground/title event triggers; click, scroll, and typing-pause triggers; counts-only input tracking; consent gate; configurable app/domain exclusions; private-mode exclusions; database-backed client/company blocklist; redaction; OCR and local vision fallback; frame persistence; deterministic episode compilation; local embeddings and filtered semantic search. |
| Partly implemented | Browser URL reading uses UI Automation for Chrome/Edge, but accessibility-tree content capture and click resolution are absent. OCR variants and evaluator are ready, but no labelled screenshots or measurements exist. |
| Deferred | Fine-tuning, MCP server, REST API, dashboard/timeline, RBAC, retention policies, multi-user support, mobile/audio, and general UI Automation capture. |

## 4. Architecture

The repository separates capture, extraction, privacy, persistence, compilation,
and CLI concerns:

```mermaid
flowchart LR
  W[Windows capture and metadata] --> X[OCR and vision extraction]
  X --> P[Privacy and redaction]
  P --> D[(PostgreSQL and pgvector)]
  D --> C[Deterministic episode compiler]
  C --> E[Local sentence-transformer embeddings]
  E --> S[CLI semantic search]
  S --> U[Local user]
```

The data path follows the implementation, including its pre-capture gate and
in-memory screenshot release:

```mermaid
flowchart TD
  Events[Foreground/title, click, scroll, or typing-pause event] --> Exclude{App, host, title, or blocklist excluded?}
  Exclude -->|Yes| Count[Increment reason counter; no image or frame]
  Exclude -->|No| Debounce[Apply event debounce and queue limit]
  Debounce --> Capture[Capture active monitor in memory]
  Capture --> Dedupe{Perceptually duplicate?}
  Dedupe -->|Yes| Release1[Close image]
  Dedupe -->|No| OCR[Tesseract OCR]
  OCR --> Route{Sparse/noisy text or chart-like?}
  Route -->|Yes| Vision[Local Ollama vision]
  Route -->|No| Release2[Close image after extraction]
  Vision --> Release2
  Release2 --> Redact[Redact extracted text and window title]
  Redact --> Frame[(Write frame to PostgreSQL)]
  Frame --> Compile[Compile measured fields into episodes]
  Compile --> Embed[Embed summary with configured local model]
  Embed --> Search[Search with cosine similarity and filters]
```

`worker.py` queues Win32 foreground/title events and global mouse/keyboard
triggers, reads current foreground metadata, applies exclusions before
screenshot capture, and passes work to a bounded queue. `CapturePipeline`
releases the image immediately after extraction and also releases it on
extraction failure. The image is not written to a file. The vision extractor
encodes it in memory for the configured Ollama endpoint, which defaults to
loopback.

## 5. Technology stack

The package requires Python `>=3.11`; the interpreter used for this report was
Python 3.14.6. Package ranges below are from
[requirements.txt](../requirements.txt); PostgreSQL is the `pgvector/pgvector:pg16`
image in [compose.yaml](../compose.yaml).

| Package | Declared range |
| --- | --- |
| psycopg[binary] | `>=3.2,<4` |
| pydantic-settings | `>=2.7,<3` |
| Pillow | `>=11,<12` |
| pynput | `>=1.7,<2` |
| mss | `>=10,<11` |
| imagehash | `>=4.3,<5` |
| psutil | `>=6,<7` |
| pywinauto | `>=0.6.8,<0.7` |
| pytesseract | `>=0.3.13,<0.4` |
| opencv-python | `>=4.10,<5` |
| sentence-transformers | `>=5.0,<6` |
| transformers | `>=4.41,<5` |
| Windows-only pywin32 | `>=308,<309` |
| Development: pytest, Ruff, Black | `>=8,<9`, `>=0.8,<1`, `>=24.10,<25` |

Tesseract, Ollama, Docker, and pgvector are external runtime services/tools;
their versions are not pinned in `requirements.txt`.

## 6. Modules

| Area | Responsibility and connections |
| --- | --- |
| Capture | [screenshot.py](../cortex/capture/screenshot.py) returns a Pillow image in memory. [window.py](../cortex/capture/window.py) watches Win32 foreground/title events; [browser.py](../cortex/capture/browser.py) reads and sanitizes Chrome/Edge URLs; [input.py](../cortex/capture/input.py) stores counts only and signals click, scroll, and typing-pause triggers. [worker.py](../cortex/capture/worker.py) applies exclusions, debounces, queues, and starts the background process. |
| Extract | [ocr.py](../cortex/extract/ocr.py) preprocesses images and reads Tesseract confidence. [routing.py](../cortex/extract/routing.py) sends sparse/low-quality OCR or chart-like screens to [vision.py](../cortex/extract/vision.py), which calls the configured Ollama endpoint. |
| Privacy | [exclusions.py](../cortex/privacy/exclusions.py) checks process stems, host suffixes, health-host substrings, title keywords, private-mode titles, and title fallback rules. [blocklist.py](../cortex/privacy/blocklist.py) reads and caches enabled names from the `exclusions` table. [redaction.py](../cortex/privacy/redaction.py) redacts extracted text and window titles before the sink. |
| Database | [postgres.py](../cortex/db/postgres.py) applies ordered SQL migrations and provides queries. [ingest.py](../cortex/db/ingest.py) writes redacted frames with idempotency keys. [episodes.py](../cortex/db/episodes.py) writes episode summaries, evidence, vectors, model names, and compile keys. |
| Compile/search | [runner.py](../cortex/compile/runner.py) loads persisted redacted frames. [episodes.py](../cortex/compile/episodes.py) groups them and builds deterministic summaries. [embeddings.py](../cortex/compile/embeddings.py) uses the real local sentence-transformer by default; `DeterministicEmbedder` is test-only. [search.py](../cortex/compile/search.py) ranks compatible vectors by cosine similarity. |
| CLI | [cli.py](../cortex/cli.py) exposes health checks, migration, recording, context views, blocklist management, compile, and search. `cortex` is also declared as a project script in [pyproject.toml](../pyproject.toml). |

## 7. Data model

The schema is created by [migrations 001–005](../cortex/db/migrations/).
Migration 005 adds `blocklist` as an allowed exclusion kind. The current tables
and columns are:

| Table | Columns |
| --- | --- |
| `frames` | `id`, `idempotency_key`, `captured_at`, `app_name`, `window_title`, `url`, `device_name`, `redacted_text`, `key_count`, `click_count`, `scroll_count`, `extraction_method`, `ocr_confidence`, `perceptual_hash`, `inferred`, `embedding`. |
| `episodes` | `id`, `started_at`, `ended_at`, `app_name`, `window_title`, `summary`, `summary_text`, `site`, `page_labels`, `top_window_titles`, `duration_seconds`, `frame_ids`, `evidence_from`, `evidence_to`, `inferred`, `embedding`, `embedding_model`, `compile_key`. |
| `input_events` | `id`, `occurred_at`, `key_count`, `click_count`, `scroll_count`. |
| `exclusions` | `id`, `kind` (`app`, `domain`, or `blocklist`), `pattern`, `enabled`. |
| `redaction_log` | `id`, `occurred_at`, `rule_name`, `match_count`. |

The compiled episode fields and frame extraction metrics come from
[003_episode_compile_metadata.sql](../cortex/db/migrations/003_episode_compile_metadata.sql)
and [004_frame_extraction_metrics.sql](../cortex/db/migrations/004_frame_extraction_metrics.sql).
Migration 005 is
[005_blocklist_exclusions.sql](../cortex/db/migrations/005_blocklist_exclusions.sql);
its guarded rollback is
[rollback_exclusion_blocklist.sql](../scripts/rollback_exclusion_blocklist.sql).

```mermaid
erDiagram
  FRAMES {
    bigint id PK
    timestamptz captured_at
    text app_name
    text window_title
    text url
    text redacted_text
    text extraction_method
    real ocr_confidence
    integer key_count
    integer click_count
    integer scroll_count
  }
  EPISODES {
    bigint id PK
    timestamptz started_at
    timestamptz ended_at
    text summary_text
    bigint_array frame_ids
    bigint evidence_from
    bigint evidence_to
    vector_384 embedding
    text embedding_model
    text compile_key
  }
  EXCLUSIONS {
    bigint id PK
    text kind
    text pattern
    boolean enabled
  }
  REDACTION_LOG {
    bigint id PK
    timestamptz occurred_at
    text rule_name
    integer match_count
  }
  INPUT_EVENTS {
    bigint id PK
    timestamptz occurred_at
    integer key_count
    integer click_count
    integer scroll_count
  }
```

There are no declared foreign keys from episodes to frames. `frame_ids`,
`evidence_from`, and `evidence_to` are logical evidence pointers. Input counts
are written on frame rows; the `input_events` table is present in the schema but
is not written by the current ingest path.

## 8. Privacy design

- **Delete-on-extract:** screenshots are in-memory Pillow images. The pipeline
  closes each image after the extractor returns, including extractor exceptions.
  Pipeline tests check release before database write and on failure; a separate
  1,000-image helper test checks that no temporary files appear.
- **Redaction:** deterministic rules cover email, phone, Aadhaar, PAN, IFSC,
  Luhn-valid cards, bank/account patterns, API tokens, JWTs, password-style
  assignments, private-key blocks, and configured client/company names.
  Blocklist matching is case-insensitive and whole-word. Names and matched
  values are not included in redaction logs.
- **Exclusions:** process-name stems are matched exactly, configured domains use
  exact-host or dot-boundary suffix matching, and health-portal patterns use
  hostname substring matching. The configured title keywords and `InPrivate` /
  `Incognito` checks run before screenshot capture. When the browser URL is
  unavailable, configured title keywords and cached blocklist patterns are
  checked instead. Excluded attempts increment an in-memory reason counter and
  log only the reason and count; they do not capture an image or write a frame.
- **User editing:** app/domain/title defaults are editable in `.env` through the
  `CORTEX_BLOCKED_*` lists. Client/company names are held in PostgreSQL
  `exclusions` rows and managed by `cortex blocklist add|remove|list`. The
  worker refreshes the database-backed compiled patterns at capture attempts
  and again before processing queued images.
- **Tests:** synthetic tests cover exclusions before screenshot calls, exact
  domain boundaries, title keyword boundaries, private-mode titles, configured
  defaults, blocklist redaction before sink writes, cache refresh, and
  rule/count-only logging. No real captured text or metadata is used in this
  report.

The optional `blocklist import-json <path>` command can seed the database from
an older `{"blocked_names": [...]}` file. No legacy JSON file was present at
the standard application path, and the user confirmed there is no file to
import. PostgreSQL is therefore the source of truth.

## 9. Reuse from activity-frames

The project brief identifies
[nossa-y/activity-frames](https://github.com/nossa-y/activity-frames) as MIT
licensed and describes porting its deterministic sessionization and entity
normalization concepts. The current implementation has local modules for
sessionization, app normalization, title cleanup, domain parsing, and
deterministic emission. PostgreSQL replaces the reference project's local
SQLite storage; the Windows recorder, OCR, vision fallback, privacy controls,
and vector search are CortexMCP-specific. The upstream project is not included
as a package dependency or source checkout here. This report preserves the
MIT attribution; exact upstream notices should accompany any verbatim code
that is later copied.

## 10. Windows install and run

The following is the documented setup path. `migrate`, `doctor`, CLI help, and
Docker Compose configuration validation were verified. Docker startup and a
fresh virtual-environment install were not repeated because the database and
editable environment already existed.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
Copy-Item .env.example .env
docker compose up -d
.\.venv\Scripts\python.exe -m cortex.cli migrate
.\.venv\Scripts\python.exe -m cortex.cli doctor
.\.venv\Scripts\python.exe -m cortex.cli consent
.\.venv\Scripts\python.exe -m cortex.cli record
.\.venv\Scripts\python.exe -m cortex.cli record --status
.\.venv\Scripts\python.exe -m cortex.cli record --stop
.\.venv\Scripts\python.exe -m cortex.cli compile
.\.venv\Scripts\python.exe -m cortex.cli search "array algorithm" --top-k 5
```

Set local database credentials in `.env` without sharing that file. Install
Tesseract and Ollama separately; pull the configured Ollama models before
recording. The Python-module form is used above instead of invoking the
generated executable directly.

## 11. CLI reference

All commands below are exposed by `cortex.cli`; command arguments use synthetic
names and query terms where applicable. Context commands read the configured
database and may display real stored titles and URLs, so run them only in a
private local terminal. In the examples, `cortex` is shorthand for
`.\.venv\Scripts\python.exe -m cortex.cli`.

| Command | Options and example |
| --- | --- |
| `doctor` | `cortex doctor` — checks PostgreSQL/pgvector, Tesseract, Ollama, and configured Ollama models. |
| `migrate` | `cortex migrate` — applies ordered SQL migrations. |
| `seed` | `cortex seed --count 25` — inserts deterministic synthetic frames; `--count` defaults to 25. |
| `record` | `cortex record`, `cortex record --status`, or `cortex record --stop`. Starting requires consent. |
| `consent` | `cortex consent` — records local capture consent. |
| `blocklist` | `cortex blocklist add "Example Client"`, `cortex blocklist list`, `cortex blocklist remove "Example Client"`, or `cortex blocklist import-json .\\legacy.json`. |
| `today` | `cortex today` — prints today's grouped frame metadata and input counts. |
| `day` | `cortex day 2026-01-02` — prints a UTC date's grouped metadata. |
| `apps` | `cortex apps` — prints the number of grouped app/title/URL rows for each application today. |
| `patterns` | `cortex patterns` — prints application names present today; it is not an activity-pattern model. |
| `context` | `cortex context --hours 2` — prints grouped metadata for a lookback window; `--hours` defaults to 2. |
| `compile` | `cortex compile` — reads persisted frames and upserts deterministic episodes. |
| `search` | `cortex search "array algorithm" --top-k 5 --day 2026-01-02 --app "Visual Studio Code"`; `--top-k` defaults to 10, and `--day` / `--app` are optional. |

The separate OCR runner is `python scripts\\eval_ocr.py`; it accepts
`--images-dir`, `--truth-dir`, `--crop-top`, and `--crop-bottom`.

## 12. Testing

Tests are organized under `tests/capture`, `tests/extract`,
`tests/privacy`, and top-level compiler, embedding, search, CLI, ingest,
configuration, and OCR-evaluator tests. The latest full run after the
event-trigger capture changes reported **73 passed**; Ruff also passed with
`ruff check cortex tests scripts`.

Also verified: CLI help and `blocklist --help`; `doctor` reported PostgreSQL /
pgvector, Tesseract, Ollama, and configured Ollama models available; `migrate`
ran twice successfully; the blocklist migration insert/select check succeeded
and its test row was rolled back. `pg_dump` produced a readable pre-migration
backup outside the repository. `docker compose config --quiet` passed.

## 13. Evaluation

PRD metrics are reported against their stated acceptance tests, not inferred
from partial unit tests:

| Metric | Result |
| --- | --- |
| M1: zero image files after 1,000 captures | **Not yet measured end-to-end.** A helper test closes 1,000 synthetic in-memory images and observes no files in its temporary directory; it does not run 1,000 real captures or watch system temp/data directories. |
| M2: zero of 50 synthetic secrets reach the database | **Not yet measured end-to-end.** Fifty synthetic redaction inputs are tested, but the corpus is not inserted through the complete pipeline into PostgreSQL. |
| M3: median OCR trigger-to-database latency under 5 s | **Not yet measured.** |
| M4: idle recorder CPU under 5% | **Not yet measured.** |
| M5: deterministic compile output | **Measured by unit test:** serialized episode JSON is equal byte-for-byte when the same frames are supplied in reverse order. |
| M6: eight-hour soak without crash or memory-growth trend | **Not yet measured.** |

No manually checked screenshots exist under `tests/ocr_eval/images` or
`tests/ocr_eval/truth`; the OCR comparison was not run and no OCR numbers are
reported. The runner pairs files by basename and is ready for user-provided
fixtures. Whitespace is normalized for CER/WER.

| OCR variant | CER | WER | Mean runtime/image |
| --- | --- | --- | --- |
| Baseline, PSM 11 | Not yet measured | Not yet measured | Not yet measured |
| Fixed top/bottom crop (8% each) | Not yet measured | Not yet measured | Not yet measured |
| PSM 3 | Not yet measured | Not yet measured | Not yet measured |
| PSM 6 | Not yet measured | Not yet measured | Not yet measured |
| Adaptive threshold | Not yet measured | Not yet measured | Not yet measured |
| Denoising | Not yet measured | Not yet measured | Not yet measured |
| Sharpening | Not yet measured | Not yet measured | Not yet measured |
| Upscale 1x | Not yet measured | Not yet measured | Not yet measured |
| Upscale 1.5x | Not yet measured | Not yet measured | Not yet measured |
| Upscale 2x | Not yet measured | Not yet measured | Not yet measured |
| Layout-preserving output | Not yet measured | Not yet measured | Not yet measured |

No variant was adopted as an OCR quality improvement. Defaults remain PSM 11
and baseline preprocessing. The evaluator's crop is a fixed fractional crop
from the top and bottom, not automatic detection of browser chrome or taskbar.
Crop fractions are configurable; the defaults are 8% each. The routing rule
currently considers text length,
characters per megapixel, mean confidence, low-confidence word ratio, and a
chart-edge heuristic. Defaults are 40 characters, 50 characters/MP, confidence
below 0.50, and at least 35% of words below confidence 40/100; chart-like means
an edge ratio above 0.12. These thresholds are provisional: routing tests use
synthetic text/metrics, not the missing screenshot set.

## 14. Limitations and risks

- Capture is event-triggered with a two-second minimum interval by default.
  Mouse and keyboard hooks store counts only; key names and coordinates are not
  retained.
- Only Chrome and Edge browser URLs are read. Query strings and fragments are
  removed, but URL paths remain stored. Other applications rely on title
  metadata.
- Regex redaction and configured exclusions reduce risk but do not prove that
  every sensitive value is detected. Domain and title defaults are not a
  substitute for reviewing the user's local policy.
- Blocklist database changes reload during capture; `.env` exclusion changes
  require restarting the worker. If the blocklist database read fails, queued
  processing is skipped and the image is closed.
- `doctor` does not test the sentence-transformer model cache or embedding
  compatibility. The first compile/search may need to download the configured
  model. Search warns and skips vectors whose stored model differs.
- The database has an `input_events` table, but current ingest stores counts on
  `frames`. The `exclusions` table's app/domain rows are not loaded by the
  worker; those lists are configured in `.env`.
- `today`, `day`, and `context` display window titles and URLs from local
  storage. They are intentionally not run as report-gathering commands.

## 15. v2 roadmap

The project brief defers fine-tuning, MCP tools, a REST API, a dashboard,
transparency UI, RBAC, accessibility-tree capture, multi-user storage, and
retention management. These remain future work; no v2 serving or UI code is
present in the current package.

## 16. References

- [Root project brief / PRD](../copilot-instructions.md)
- [README and setup commands](../README.md)
- [Python dependency ranges](../requirements.txt)
- [CortexMCP SQL migrations](../cortex/db/migrations/)
- [nossa-y/activity-frames (MIT)](https://github.com/nossa-y/activity-frames)
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract)
- [Sentence Transformers: all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- [pgvector](https://github.com/pgvector/pgvector)
- [Ollama](https://ollama.com/)
