# CortexMCP: Product Requirements Document

*Checkpoint 1 (v1.0): Windows capture, extraction and PostgreSQL storage*

*Team CortexMCP, PVGCOET (SPPU) | Guide: Prof. S. A. Deshpande | Author: Aryan Deepak Dhamdhere | 4 December 2026*

## 1. Document control

| Item | Value |
| --- | --- |
| Version | 1.0 (Checkpoint 1) |
| Status | Draft for team review |
| Target platform | Windows 10/11 (primary for this checkpoint) |
| Pipeline covered | Event trigger -> screenshot -> OCR / Vision-LM -> delete-on-extract -> redaction -> PostgreSQL (+ compile into activity frames) |
| Deferred to v2 | Model fine-tuning, MCP server, dashboard, RBAC manager view, accessibility-tree capture |
| Reference repo | github.com/nossa-y/activity-frames (MIT licence) |

## 2. Product summary

CortexMCP turns a user's real screen activity into structured episodic memory so an AI agent already knows what the user has been doing, and the user never has to re-explain it. Everything runs on the user's own machine, and raw screenshots are deleted the moment text has been extracted from them.

This checkpoint delivers the **data foundation**: a Windows capture engine, text and visual extraction, a privacy layer, and a PostgreSQL store that already holds compiled, agent-ready activity frames. The expensive work (fine-tuning the local models) and the serving layer (MCP, dashboard) build directly on top of it in v2.

## 3. Problem, goals and non-goals

**Problem.** Every new AI conversation starts blank, so users re-explain their context each time. Pasting screenshots or logs as a workaround risks leaking credentials and confidential content to a third-party service.

**Goals for Checkpoint 1**

- G1. Capture screen activity on Windows using event triggers, not fixed-interval polling.
- G2. Extract on-screen text with OCR, and describe charts or diagrams with a vision-language model fallback.
- G3. Guarantee that no raw screenshot is ever written to disk (delete-on-extract), and prove it with automated tests.
- G4. Redact sensitive patterns with a deterministic rule-based layer before anything is stored.
- G5. Store measured data in PostgreSQL (with pgvector columns ready for semantic search).
- G6. Compile stored snapshots into activity frames (Tier-1, deterministic) using logic ported from activity-frames.

**Non-goals for Checkpoint 1:** fine-tuning any model, the MCP server, the dashboard, RBAC, accessibility-tree click resolution, mobile, audio, multi-tenant deployment.

**Success metrics** (targets to calibrate on your own laptop)

| ID | Metric | Target |
| --- | --- | --- |
| M1 | Raw image files left on disk after 1,000 captures | 0 (automated test) |
| M2 | Seeded synthetic secrets reaching the database | 0 of 50 |
| M3 | Trigger-to-database latency on the OCR path | median under 5 s |
| M4 | Recorder CPU overhead while idle | under 5 percent |
| M5 | Compile determinism | same input window gives byte-identical JSON |
| M6 | Soak test | 8 hours continuous capture, no crash, no memory growth trend |

## 4. Scope of this checkpoint

| Area | Checkpoint 1 (build now) | v2 (next version) |
| --- | --- | --- |
| Capture | Event-driven screenshot capture on Windows, active-window and URL metadata, key and click counters | Accessibility-tree (UI Automation) capture, per-app plugins |
| Extraction | Tesseract OCR, Vision-LM fallback for charts | Fine-tuned Qwen2-VL-2B |
| Parsing | Deterministic parser ported from activity-frames, optional prompted (not fine-tuned) Qwen2.5-1.5B for Tier-2 labels | Fine-tuned Qwen2.5-1.5B (LoRA/QLoRA via Unsloth), regex vs LLM evaluation |
| Privacy | Delete-on-extract, regex/blocklist redaction, app and domain exclusion | LLM-based filter before redaction, consent flow UI |
| Storage | PostgreSQL schema, pgvector columns and embeddings, episode compile | Retention policies, multi-user schema |
| Serving | Command-line tool to inspect and print context | MCP server (get\_context, get\_activity, get\_day\_summary, get\_patterns), REST API |
| UI | None (CLI and pgAdmin) | Dashboard, timeline, transparency panel, RBAC manager view |

## 5. What activity-frames actually is

I read the repository code before writing this section. Four findings shape the whole plan.

1. **It targets macOS, not iOS.** The package metadata lists macOS and Linux, and the only prebuilt capture binaries it knows how to download are darwin-arm64 and darwin-x64.
2. **It has two halves.** The capture engine is a separate binary (nocta-recorder) that capture.py downloads and launches. The Python package itself contains no screen-capture code: it is a **compiler** that reads the recorder's SQLite database (tables frames, ui\_events, elements) and turns snapshot rows into activity frames.
3. **The compiler is portable.** It is pure Python with zero dependencies, db.py already handles Windows file URIs, and CI runs it on Linux. The macOS-specific part is only capture.py.
4. **So the Windows port is: build our own recorder, write the same data shape into PostgreSQL, swap the database class.** That recorder, with OCR, a vision fallback and delete-on-extract, is a genuine original contribution. activity-frames keeps what the recorder sees in a plain local SQLite file; CortexMCP redacts first and stores only filtered text.

Because the repo is MIT licensed, ported code must keep the original copyright notice and be cited in the report.

## 6. System architecture

&#91;embedded content: CortexMCP architecture · 5 layers plus v2\]

Each layer passes only what the next one needs: raw pixels stay inside layers 1 and 2, and only redacted text and metadata reach the database.

## 7. End-to-end data flow

```
[Trigger] -> [Exclusion?] --yes--> drop, log counter only
                 |no
                 v
          [Screenshot in RAM] -> [Perceptual hash: same as last? skip]
                 |
                 v
          [OCR] --text sparse or chart-like?--> [Vision-LM description]
                 |
                 v
          [Delete image, verify] -> [Redact text] -> [Insert frame row]
                 |
                 v
          [Compile job every N min: frames -> episodes + embeddings]
```

**Capture rules**

1. A trigger fires on foreground-window change, window-title change, mouse click, scroll, or a keystroke pause of about 1.5 s.
2. A debounce (minimum about 2 s between captures) prevents bursts.
3. The exclusion check runs **before** the screenshot is taken. Excluded apps and domains (banking, password managers, health, personal mail) produce only a counter, never an image.
4. A perceptual hash skips frames visually identical to the previous one.
5. The vision model runs only when OCR returns little text or the window looks chart-like, because it is the slowest step.

**Tier model.** Tier-1 fields are measured by deterministic code (app, title, URL, timestamps, durations, input counts). Tier-2 fields (intent label, summary) are optional, tagged with confidence (high / medium / speculative) and evidence, and live in a separate jsonb column that can be stripped to leave a purely measured record.

## 8. Functional requirements

Priority: **M** = must, **S** = should, **C** = could.

**Capture engine**

| ID | Requirement | Pri |
| --- | --- | --- |
| FR-C1 | Run as a background process with start, stop and status commands and a PID file | M |
| FR-C2 | Detect foreground-window changes and window-title changes via Win32 events | M |
| FR-C3 | Detect click, scroll and keystroke-pause triggers using global input hooks | M |
| FR-C4 | Record key and click counts only, never key content | M |
| FR-C5 | Capture the screenshot of the active monitor in memory (no file) | M |
| FR-C6 | Read browser URL for Chrome and Edge, with window-title fallback | M |
| FR-C7 | Support multi-monitor by tagging each frame with device\_name | S |
| FR-C8 | Be DPI-aware so coordinates and OCR are correct on scaled displays | S |

**Extraction**

| ID | Requirement | Pri |
| --- | --- | --- |
| FR-E1 | Pre-process image (grayscale, upscale small text) and run Tesseract OCR | M |
| FR-E2 | Return text plus an OCR confidence score; drop low-confidence noise | M |
| FR-E3 | Route to the Vision-LM when OCR text is sparse or the window is chart-like | M |
| FR-E4 | Keep the extraction backends behind an interface so models can be swapped in v2 | M |
| FR-E5 | Prompted (non-fine-tuned) Qwen2.5-1.5B produces Tier-2 labels, off by default | S |

**Privacy and retention**

| ID | Requirement | Pri |
| --- | --- | --- |
| FR-P1 | Never write the screenshot to disk or temp storage; release the buffer immediately after extraction | M |
| FR-P2 | Verify deletion: a test fails if any image file appears under the data or temp directories | M |
| FR-P3 | Redact emails, phone numbers, Aadhaar, PAN, card numbers (Luhn-checked), bank and IFSC strings, API keys and tokens (for example sk-, AKIA, ghp\_, JWT), password= style fields and private-key blocks | M |
| FR-P4 | Apply a user-editable blocklist of client or company names | M |
| FR-P5 | Apply an app and domain exclusion list before capture | M |
| FR-P6 | Log redactions as counts and rule names only, never the redacted value | M |
| FR-P7 | Show a first-run notice and require explicit consent before capture starts | S |

**Storage and compile**

| ID | Requirement | Pri |
| --- | --- | --- |
| FR-S1 | Create the schema through versioned migrations | M |
| FR-S2 | Insert frames in batches with idempotent keys | M |
| FR-S3 | Compile frames into activity frames using the ported sessionizer (dwell cap 90 s, session gap 300 s, flicker merge 20 s) | M |
| FR-S4 | Persist compiled episodes with evidence pointers (first and last frame id) | M |
| FR-S5 | Generate embeddings for episodes and store them in a pgvector column | S |
| FR-S6 | Support similarity search over episodes | S |
| FR-S7 | Compiler connects through a read-only database role | S |

**Command-line tool (stand-in for the v2 UI)**

| ID | Requirement | Pri |
| --- | --- | --- |
| FR-V1 | Commands: record, record --stop, record --status, today, day DATE, context --hours N, apps, patterns, doctor | M |
| FR-V2 | doctor checks PostgreSQL, pgvector, Tesseract, Ollama and models, and permissions | S |

## 9. Windows capture design

| Signal | Windows mechanism | Python library |
| --- | --- | --- |
| Foreground window change | SetWinEventHook, EVENT\_SYSTEM\_FOREGROUND | pywin32 / ctypes |
| Window title | GetWindowText on the foreground handle | pywin32 |
| Process / app name | Process id of the window, then executable name | psutil |
| Browser URL | UI Automation read of the address bar (Chrome, Edge) | uiautomation or pywinauto |
| Click, scroll, key-pause events | Low-level global hooks | pynput |
| Screenshot | Desktop Duplication / GDI into a memory buffer | mss + Pillow |
| Visual de-duplication | Perceptual hash | imagehash |
| OCR | Tesseract engine | pytesseract |
| Vision description | Local multimodal model | ollama client |

App-name normalisation is needed: Windows reports chrome.exe, msedge.exe or Code.exe, while activity-frames expects display names such as Google Chrome. Ship a small mapping table and strip suffixes like ' - Google Chrome' from window titles (the role of clean\_name in sessionize.py).

## 10. Data model (PostgreSQL)

The schema mirrors the three tables the activity-frames compiler expects (frames, ui\_events), so ported queries need only small edits.

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE frames (
  id            BIGSERIAL PRIMARY KEY,
  ts            TIMESTAMPTZ NOT NULL,
  device_name   TEXT,
  app_name      TEXT NOT NULL,
  window_name   TEXT,
  browser_url   TEXT,
  focused       BOOLEAN DEFAULT TRUE,
  text_content  TEXT,          -- redacted OCR text
  vision_desc   TEXT,          -- redacted chart/diagram description
  text_source   TEXT,          -- ocr / vision / both
  ocr_conf      REAL,
  redaction_hits INT DEFAULT 0
);
CREATE INDEX frames_ts_idx ON frames (ts);

CREATE TABLE input_events (
  id          BIGSERIAL PRIMARY KEY,
  ts          TIMESTAMPTZ NOT NULL,
  event_type  TEXT NOT NULL,   -- click / key / scroll / app_switch
  n           INT DEFAULT 1,   -- counts only, never content
  x INT, y INT
);

CREATE TABLE episodes (
  id             BIGSERIAL PRIMARY KEY,
  schema_version INT DEFAULT 1,
  day            DATE NOT NULL,
  app            TEXT NOT NULL,
  site           TEXT,
  start_ts       TIMESTAMPTZ NOT NULL,
  end_ts         TIMESTAMPTZ NOT NULL,
  duration_min   REAL,
  pages          JSONB,        -- typed page references
  input_stats    JSONB,        -- keys, clicks counts
  interruptions  JSONB,
  evidence_from  BIGINT,       -- first frames.id
  evidence_to    BIGINT,       -- last frames.id
  summary_text   TEXT,         -- redacted text used for embedding
  embedding      VECTOR(384),
  inferred       JSONB         -- Tier-2 only, with confidence + evidence
);
CREATE INDEX episodes_day_idx ON episodes (day);
CREATE INDEX episodes_emb_idx ON episodes
  USING hnsw (embedding vector_cosine_ops);

CREATE TABLE exclusions (
  id SERIAL PRIMARY KEY, kind TEXT, pattern TEXT, enabled BOOLEAN DEFAULT TRUE
);
CREATE TABLE redaction_log (
  id BIGSERIAL PRIMARY KEY, ts TIMESTAMPTZ, frame_id BIGINT,
  rule TEXT, hits INT                -- no raw values stored
);
```

The vector dimension of 384 matches the all-MiniLM-L6-v2 embedding model; change it if you pick another model. Store timestamps as TIMESTAMPTZ (UTC); the ported \_time.py helpers then handle local-day conversion.

## 11. activity-frames function inventory and Windows plan

Every function and class in the package (src/activity\_frames), with what it does and what to do for Windows. **Reuse** = copy with attribution, **Adapt** = small changes (usually SQL), **Replace** = rewrite, **Defer** = v2.

| Module | Functions / classes | Purpose | Windows plan |
| --- | --- | --- | --- |
| **init**.py | ActivityLog: **init**, day, recent, window, context, day\_context, patterns, apps, communications, close | High-level facade over the capture DB | Adapt: constructor takes a PostgreSQL DSN |
| \_time.py | parse\_epoch, utc\_string, now\_utc\_string, local\_day\_string, local\_day\_window\_utc, hours\_ago\_window\_utc, fmt\_local\_hm, fmt\_local\_hms | Timestamp parsing, UTC windows, local-day boundaries | Reuse (install the tzdata package on Windows) |
| db.py | find\_default\_db, RecorderDBNotFound, Database: **init**, rows, scalar, table\_exists, close, **enter**, **exit** | Read-only SQLite wrapper | Replace: PostgresDatabase with the same interface (psycopg; ? becomes %s; sqlite\_master check becomes information\_schema) |
| capture.py | CaptureError, \_platform\_key, engine\_path, \_find\_system\_engine, \_verify\_sha256, ensure\_engine, \_pid\_is\_engine, \_read\_pid, \_last\_frame\_age\_s, status, start, stop | Download and manage the macOS recorder binary | Replace: our own Windows recorder; keep the PID-file and status logic using psutil, keep SHA-256 verification for model downloads |
| sessionize.py | clean\_name, \_domain, RawFrame, Interruption, Segment (key, frame\_ids, wall\_seconds), \_has\_column, load\_frames, segments, \_segment\_stream, Gap (minutes), Coverage, coverage, AppUsage, app\_ledger; constants DWELL\_CAP, SESSION\_GAP, MERGE\_FLICKER | Turns snapshot rows into (app, site) segments, dwell time, flicker merging, coverage gaps, per-app ledger | Adapt: SQL changes, plus Windows app-name and title normalisation |
| entities.py | PageRef (**post\_init**, label), \_host, \_parts, \_query, \_apex, \_slug, parse\_url, \_heuristic, and 29 site parsers: \_linkedin, \_github, \_google, \_google\_docs, \_gmail, \_youtube, \_x, \_instagram, \_reddit, \_stackoverflow, \_calendly, \_luma, \_partiful, \_producthunt, \_google\_meet, \_google\_calendar, \_vercel, \_supabase, \_stripe, \_discord, \_slack, \_notion, \_figma, \_chat\_ai, \_linear, \_gitlab, \_localhost, \_crunchbase, \_atlassian | Deterministic URL to typed page reference (profile, repo, doc, email...) | Reuse as-is (pure URL logic). This regex parser is also your **baseline** for the v2 LLM-vs-regex evaluation |
| frames.py | PageView, InputStats, ActivityFrame (to\_dict), ActivityDocument (to\_dict), \_pages\_for\_segment, \_top\_windows, build\_frames, build\_day, build\_recent; SCHEMA\_VERSION | Compiles a window into an ActivityDocument | Reuse; add a step that writes frames into the episodes table |
| emit.py | to\_json, to\_yaml, to\_markdown, context\_block | Output formats and the compact agent context block | Reuse |
| patterns.py | WorkPattern, detect, repeated\_clicks, url\_patterns, action\_sequences, app\_switching, repeated\_text, daily\_habits; MIN\_FREQUENCY | Six deterministic repetitive-workflow detectors | Adapt: url\_patterns, app\_switching, daily\_habits work from frames now; repeated\_clicks and action\_sequences need element names (v2); repeated\_text stays off for privacy |
| enrich.py | decode\_text, EnrichedEvent, \_detect\_screen, nearest\_index, enrich\_events, \_resolve\_click, \_clean, \_confidence | Cleans raw input events, fixes keyboard layout, resolves clicks to named UI elements | Defer: needs the accessibility tree (Windows UI Automation) in v2; nearest\_index can be reused |
| steps.py | \_columns, \_utc\_str, \_window\_from\_evidence, \_Resolver (**init**, resolve), steps\_for\_frame, find\_frame | Click-by-click replay script for one frame | Defer (depends on enrich and element data) |
| communications.py | TitleItem (to\_dict), CommSurface (to\_dict), surfaces | Email and messaging surfaces from window titles only | Adapt: add Windows apps (Outlook, Teams, WhatsApp Desktop, Slack) |
| mcp\_server.py | MCPServer: **init**, log, get\_context, get\_activity, get\_steps, get\_day\_summary, get\_patterns, get\_communications, handle, serve; \_result, \_error, \_write, main | Hand-written MCP JSON-RPC server over stdio exposing six tools | v2: rebuild on the official MCP Python SDK, keep the tool schemas. CortexMCP's design needs four of the six tools |
| cli.py | \_add\_common, \_emit, main; commands today, day, context, apps, patterns, communications, mcp, steps, record | The aframes command line | Adapt into the cortex CLI (see FR-V1) |

Outside the package: **tests/** (nine test files plus a conftest that builds a synthetic database) is worth porting to PostgreSQL fixtures. **examples/** (agent\_context, daily\_standup, mcp\_agent) are good references for the v2 MCP client demo. **benchmark/** and **research/** (overhead measurement, replay executor, routine database) are research material, not needed for this checkpoint.

## 12. Technology stack

| Layer | Technology | Checkpoint |
| --- | --- | --- |
| Language | Python 3.11 | 1 |
| OS integration | pywin32, psutil, pynput, uiautomation (or pywinauto) | 1 |
| Screenshot | mss, Pillow, imagehash | 1 |
| OCR | Tesseract 5 via pytesseract (OpenCV for pre-processing) | 1 |
| Vision-LM | Local multimodal model served by Ollama behind an interface. Target is Qwen2-VL-2B-Instruct; start with a small Ollama vision model (for example moondream) if Qwen2-VL is not available in your Ollama build | 1 |
| Text LLM | Qwen2.5-1.5B-Instruct via Ollama, prompted only (no fine-tuning) | 1 (optional) |
| Redaction | Python re, Luhn check, Presidio-style recognisers | 1 |
| Database | PostgreSQL 15+, pgvector, psycopg 3 | 1 |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2, 384 dim) | 1 |
| Migrations | Plain SQL files or Alembic | 1 |
| Testing | pytest, a synthetic-secret corpus | 1 |
| Fine-tuning | Unsloth (LoRA/QLoRA), GGUF export | 2 |
| Serving | MCP Python SDK, FastAPI | 2 |
| Dashboard | React or Vue, RBAC | 2 |

## 13. Non-functional requirements

- **Privacy:** nothing leaves the machine; PostgreSQL listens on localhost only; the app uses a least-privilege database role.
- **Performance:** capture must not visibly slow the user's machine; OCR and vision run in a worker thread or process, never on the input-hook thread.
- **Reliability:** if OCR, the vision model or the database is unavailable, the recorder logs a counter and continues; it never crashes the user's session.
- **Determinism:** the compile step must be a pure function of the database window (no model output in Tier-1).
- **Transparency:** every stored frame can be traced to its evidence range, and a blind-spots list is attached to compiled documents, as in the activity-frames spec.
- **Portability:** keep OS-specific code in one capture module so macOS and Linux can be added later.

## 14. Testing and acceptance

| Test | Method | Pass condition |
| --- | --- | --- |
| Zero image retention | Run 1,000 captures, scan data and temp folders and a file-system watcher log | No image files created (M1) |
| Redaction corpus | 50 or more synthetic secrets (Aadhaar, PAN, cards, keys, emails) placed on screen | None reach the database (M2) |
| OCR quality | 30 labelled screenshots | Report character accuracy; set a baseline |
| Vision routing | Chart screenshots versus plain text pages | Vision runs only on chart-like frames |
| Compile determinism | Compile the same window twice and hash the JSON | Hashes equal (M5) |
| Ported-logic regression | Port the activity-frames sessionize and entities tests to PostgreSQL fixtures | All pass |
| Exclusion | Open a blocked app or domain | No frame, counter incremented |
| Soak | 8 hours of normal use | No crash, stable memory (M6) |

**Checkpoint 1 is done when** a live demo shows: recorder running, a few minutes of normal work captured, rows visible in pgAdmin with redacted text, no images on disk, and `cortex context --hours 2` printing a correct activity block.

## 15. Milestones and ownership

Suggested plan of about six weeks (adjust to your calendar).

| Milestone | Deliverable | Owner |
| --- | --- | --- |
| M1, week 1 | Environment ready, schema migrated, activity-frames code read and compiler running on a synthetic PostgreSQL dataset | P3 (all help) |
| M2, week 2 | Capture engine: triggers, active window, URL, counters, screenshot in memory | P1 |
| M3, week 3 | OCR pipeline, vision fallback and routing, delete-on-extract tests | P1 + P2 |
| M4, week 4 | Redaction backstop and exclusions with the synthetic-secret corpus | P2 |
| M5, week 5 | Ingest to PostgreSQL, ported compiler writing episodes, embeddings | P3 |
| M6, week 6 | CLI, soak test, evaluation numbers, demo and report | P4 + all |

## 16. Risks and mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| pgvector is awkward to install on Windows | Blocks storage work | Build from source with Visual Studio Build Tools, or run the pgvector Docker image on another port |
| OCR is slow or noisy on high-DPI screens | Latency and bad text | Crop to the window, upscale small text, skip duplicate frames |
| Vision model too heavy for 8 to 16 GB RAM | Laptop slowdown | Run only on chart-like frames, use a small model, quantised |
| Browser URL read fails | Weaker entities | Fall back to window title and domain hints |
| Antivirus flags global input hooks | Recorder blocked | Count events only, document the behaviour, add an allow-list note |
| Redaction misses a secret | Privacy failure | Layered patterns, blocklist, exclusion list, and the v2 LLM filter |
| Legal or ethical objection (keylogging) | Review risk | Counts only, consent screen, delete-on-extract, local-only storage |

## 17. Windows laptop setup: everything to download

**A. Core tools**

1. **Python 3.11 (64-bit)** from python.org. Tick Add python.exe to PATH.
2. **Git for Windows.**
3. **VS Code** (or your editor), with the Python extension.
4. **PostgreSQL** (already installed). Note the version, the port (default 5432), and the bin folder path. pgAdmin comes with the installer.

**B. pgvector (the fiddly one)**

5. **Option 1:** install Visual Studio Build Tools with the Desktop development with C++ workload, open the x64 Native Tools Command Prompt as administrator, set PGROOT to your PostgreSQL folder, clone the pgvector repository and build it with nmake as described in its README. Then run `CREATE EXTENSION vector;` in your database.
6. **Option 2:** install Docker Desktop and run the pgvector/pgvector image on port 5433, leaving your existing PostgreSQL untouched.

**C. OCR**

7. **Tesseract OCR for Windows** (the UB Mannheim installer). Install it under Program Files and add its folder to PATH. Verify with `tesseract --version`.

**D. Local models**

8. **Ollama for Windows.** Then pull models: `ollama pull qwen2.5:1.5b` and a small vision model such as `ollama pull moondream`. If you want Qwen2-VL-2B itself, download its GGUF build and run it with llama.cpp, or check the Ollama library for a Qwen vision variant.
9. Disk space: keep about 15 GB free for models, data and the database.

**E. Python packages** (inside a virtual environment: `python -m venv .venv`)

```
pip install mss pillow imagehash opencv-python pytesseract
pip install pywin32 psutil pynput uiautomation
pip install psycopg[binary] pgvector python-dotenv pyyaml tzdata
pip install sentence-transformers ollama
pip install pytest
```

For v2 add: `mcp`, `fastapi`, `uvicorn`, `unsloth`. As a code reference only you can also run `pip install activity-frames` or clone the repo (its `aframes record` will not work on Windows).

**F. Optional**

10. Node.js LTS (dashboard, v2), Postman, draw.io, DBeaver (alternative to pgAdmin), Label Studio (v2 labelling).

**G. Windows settings to check**

- Set display scaling consistently and note the value (affects OCR and click coordinates).
- Run the recorder as a normal user, not administrator, to match real deployment.
- Allow PostgreSQL and Python through the firewall for localhost only.

**Hardware:** 16 GB RAM recommended (8 GB minimum), i5 or Ryzen 5 class CPU. A GPU is optional now and needed in v2 only for fine-tuning (8 GB VRAM or cloud credits).

## 18. Next version (v2) roadmap

1. Build the labelled dataset (Label Studio) from captured data and fine-tune Qwen2.5-1.5B (and Qwen2-VL-2B) with Unsloth.
2. Evaluate the fine-tuned parser against the ported regex parser on a held-out set.
3. Add the LLM filter layer in front of the redaction backstop and measure false-negative rates.
4. Build the MCP server and REST API on the stored episodes.
5. Build the dashboard, consent flow and RBAC manager view.
6. Add Windows UI Automation element capture to unlock click resolution and replay steps.

## References

- nossa-y, activity-frames (MIT): github.com/nossa-y/activity-frames, including SPEC.md
- CortexMCP Review-I Deliverables document and Final Consolidated Technical Context
- Model Context Protocol specification
- Tesseract OCR, pgvector, Ollama documentation
