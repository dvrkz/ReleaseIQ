# Implementation Plan: Release Readiness Assessment

**Branch**: `001-release-readiness` | **Date**: 2026-12-08 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-release-readiness/spec.md`

## Summary

Complete ReleaseIQ v1: keep the working upload, validation, metrics, and Go/No-Go code, then add
interactive Plotly dashboard charts, one OpenRouter AI interface that returns validated,
evidence-grounded JSON, automated pytest tests with mocked AI calls, GitHub Actions CI, and
README and demo instructions. Nothing in this plan changes deterministic calculations.

## Verification of Existing Implementation

Checked on 2026-12-08:

- `app.py` imports, builds the six-tab Gradio interface, and serves HTTP 200 on the local URL.
- The analyze handler produced the expected summary and decision on sample CSVs, and it
  shows readable errors for missing inputs.
- `src/` modules import cleanly. Loader, validator, analyzer, and rule engine match
  spec FR-001 to FR-015.

Gaps found:

1. `tests/` is empty. No automated tests exist yet (FR-022).
2. `requirements.txt` has `gradio>=4.44`. The code uses Gradio 6 APIs (`theme`, `css`,
   `max_file_size` on `launch()`), so the pin must be `gradio>=6.33,<7`.
3. `requirements.txt` includes `sentence-transformers` (pulls in torch) and `reportlab`.
   Both are for out-of-scope features and must be removed.
4. Missing files: `.gitignore`, `.env.example`, `README.md`, `.github/workflows/ci.yml`,
   `src/charts.py`, `src/ai_analyzer.py`, `tests/`.
5. `run_release_analysis` lives in `app.py`. Keep it there and test it by import, so working code
   is not rewritten.

Status update (2026-12-12), checked against the code:

- Gaps 1 and 2 are resolved: 277 tests in 12 files pass; `requirements.txt` has `gradio>=6.33,<7`.
- Gap 3 is resolved: `sentence-transformers` is absent; `reportlab>=4.2,<6` is present for the approved PDF amendment.
- Gap 4 is partly resolved: `.gitignore`, `.env.example`, `README.md`, `src/charts.py`, `src/ai_analyzer.py` and `tests/` exist.
  `.github/workflows/ci.yml` still does not exist, so CI is not implemented.
- Gap 5 still holds: `run_release_analysis` is in `app.py`.

## Technical Context

**Language/Version**: Python 3.11+ (verified locally on 3.14)

**Primary Dependencies**: gradio 6.33, pandas, openpyxl, plotly, requests, python-dotenv, numpy

**Storage**: None. Uploads are read into memory and held only in the Gradio session state.

**Testing**: pytest. All OpenRouter calls are mocked; no network or key is needed.

**Target Platform**: Local Windows and Linux machine via `python app.py`, bound to 127.0.0.1.

**Project Type**: Local web application (Gradio single-page app).

**Performance Goals**: Analysis of two 20,000-row files under 60 seconds (SC-001). Charts render
within the same interaction.

**Constraints**: AI request timeout 60 s. AI response cap 1,200 output tokens. AI prompt capped at
12,000 characters of summaries. No full files sent to the AI.

**Scale/Scope**: One release analysed at a time; about 7 modules; up to 20,000 rows per file.

## Constitution Check

| Principle | Status | How the plan complies |
|-----------|--------|-----------------------|
| I. Security | PASS | Key read from `.env` only (`src/config.py`). `.env` in `.gitignore`; `.env.example` has placeholders. Key never printed or shown in UI. |
| II. TDD | PASS | Tests for each feature and for existing modules are phases 2–5. All OpenRouter calls mocked. |
| III. AI Reliability | PASS | One module, `src/ai_analyzer.py`, is the only model access. Output validated against a JSON contract; every evidence reference must exist in the input summary. Errors surface with no fabricated fallback. |
| IV. Data Accuracy | PASS | Metrics and decision stay in `release_analyzer.py` and `risk_engine.py`. AI receives the decision but cannot change it. |
| V. Scope Control | PASS | Removing `sentence-transformers` and `reportlab` complies. No database, no new frameworks. Out-of-scope items excluded. |
| VI. Privacy | PASS | Summaries only sent to AI. Logs record error class only, never prompts, keys, or uploaded text. Uploads not written to disk. |

Gate result: no violations. Complexity Tracking is not needed.

## Project Structure

### Documentation (this feature)

```text
specs/001-release-readiness/
├── spec.md
├── plan.md              # this file
├── research.md          # Phase 0 decisions
├── data-model.md        # Phase 1 entities and rules
├── quickstart.md        # Phase 1 validation guide
├── contracts/
│   └── ai-analysis.md   # AI JSON contract (the only external interface)
└── checklists/requirements.md
```

### Source Code (repository root)

```text
app.py                     # Gradio UI (exists; extended with charts and AI tab)
src/
├── config.py              # exists; add AI limits constants
├── data_loader.py         # exists, unchanged
├── data_validator.py      # exists, unchanged
├── release_analyzer.py    # exists, unchanged
├── risk_engine.py         # exists, unchanged
├── charts.py              # NEW: Plotly figure builders
└── ai_analyzer.py         # NEW: single OpenRouter interface + JSON validation
tests/
├── conftest.py            # NEW: sample CSV/XLSX fixtures in tmp_path
├── test_data_validator.py # NEW: loading and validation (spec US1)
├── test_release_analyzer.py
├── test_risk_engine.py
├── test_charts.py
├── test_ai_analyzer.py    # mocked OpenRouter: success, errors, limits
└── test_app.py            # analyze handler and UI build
sample_data/
├── README.md
└── *.csv / *.xlsx         # small hand-written synthetic examples
.github/workflows/ci.yml   # NEW
.gitignore                 # NEW
.env.example               # NEW
README.md                  # NEW
requirements.txt           # UPDATED (pins, remove unused)
```

**Structure Decision**: Single flat project; existing `src/` layout kept. Two new modules only.

## Implementation Phases

1. **Phase A – Setup (no feature change)**: pin `gradio>=6.33,<7`; remove `sentence-transformers`
   and `reportlab`; add `.gitignore` (`.env`, `.venv/`, `outputs/`, `__pycache__/`) and
   `.env.example`.
2. **Phase B – Tests for existing code**: `conftest.py` and tests for loader, validator, analyzer,
   and risk engine, including every decision outcome (spec US2–US4). `test_app.py` covers the
   analyze handler.
3. **Phase C – Dashboard charts**: `src/charts.py` with four figure builders using the fixed
   colour map (green passed/low, amber blocked/moderate, red failed/high). Replace the Dashboard
   "Coming Soon" tab with summary cards, decision banner, and charts. Store results in
   `gr.State` so they update after each analysis. Tests in `test_charts.py`.
4. **Phase D – AI integration**: `src/ai_analyzer.py` with `analyze_release_risk(summary)`.
   Build the minimal summary, call OpenRouter with timeout and token cap, parse JSON, and
   validate it against the contract. Wire the AI Risk Insights tab with a button, showing
   confirmed and hypothesis items separately.
5. **Phase E – AI error handling and limits**: map every failure (no key, timeout, 401, 429,
   5xx, bad JSON, schema violation, unknown evidence) to a user-readable message. Tests use
   mocked `requests.post` only.
6. **Phase F – CI**: `.github/workflows/ci.yml` runs on push and pull request: setup Python 3.11,
   install `requirements.txt`, run `pytest`. Sets `OPENROUTER_API_KEY` to empty to prove tests
   need no key.
7. **Phase G – Documentation**: `README.md` (install, `.env` setup, run, upload, demo, tests,
   troubleshooting) and `sample_data/README.md` with the demo walkthrough.

## Complexity Tracking

Not applicable; no constitution violations.

## Amendment: PDF release report (approved)

`reportlab` was removed in Phase A as out of scope. PDF reporting is now approved and ReportLab is part
of the stack in `CLAUDE.md`, so `requirements.txt` pins `reportlab>=4.2,<6`. Principle V (Scope Control)
still passes: no database or extra framework. Design:

- `src/report.py`: `build_release_report(analysis_state, ai_result, generated_at) -> bytes` builds the PDF
  in memory from stored results only (principles III and IV: no recalculation, no AI call).
  `save_report_temp` writes to a private temporary folder, never the project folder (principle VI).
- `app.py`: `analysis_state` gains `analysed_at`; a second `gr.State` keeps the validated `AIResult`; the
  Release Report tab has a Generate PDF Report button, a status message and a `gr.File`. A new analysis
  clears the stored AI result and PDF.

## Amendment: Demo Data Generator, Phase 1 (approved)

Replaces the Demo Data Generator "Coming Soon" tab. No new dependency; Principle V still passes (no database,
no extra framework) and Principle IV is unchanged (decisions come only from `risk_engine.py`). Design:

- `src/demo_generator.py`: `generate_demo_data(scenario, test_count, defect_count, seed=None)` builds
  pandas tables with `random.Random(seed)`; a fresh `secrets` seed is drawn when no seed is given.
  Profiles (Healthy, Moderate Risk, High Risk) set test-status, severity and open-rate weights, with
  per-generation jitter. Random picks a profile. Defects use only modules present in the test table.
  `create_demo_files` writes unique `SYNTHETIC_DEMO_*.csv` files into a private `tempfile.mkdtemp` folder
  outside the project (removed on exit). `validate_request` bounds the sizes (limits in `src/config.py`).
- `app.py`: scenario dropdown, two number inputs, Generate Demo Data button, status HTML, two `gr.File`
  downloads. There is no seed field and the seed is never shown.
- Not changed: `risk_engine.py`, `release_analyzer.py`, `data_validator.py`, the report, hooks, skills, MCP.

## Amendment: Demo Data Generator, Phase 2 optional AI wording (approved)

No new dependency. Principles III and IV hold: AI only words text and Python owns every number and decision.

- `src/demo_generator.py`: `enrich_with_ai(dataset, settings)` runs after the Python dataset exists. It sends only
  `{id, module, priority|severity}` for the first 25 rows of each table through the existing `call_openrouter`, then
  `sanitize_ai_text` validates each reply item (formula leaders stripped, control characters removed, length capped,
  no emails or links). Only `Test_Scenario` and `Description` can change. The result is re-checked with the existing
  validators; any problem returns the unchanged Python dataset and an "AI enrichment unavailable" message.
  `create_demo_files(..., use_ai=False)` is the single entry point. `csv_files_valid` then re-reads the written
  files with `load_table` and the same validators (what `scripts/validate_csv.py` uses) before download; failure
  deletes them and falls back to the Python dataset. The hook, its settings and `scripts/` are unchanged and never run by the app.
- `src/ai_analyzer.py`: `call_openrouter` gains optional `max_tokens` and `temperature` (defaults unchanged).
- `src/config.py`: `AI_DEMO_*` limits (25 items per table, 1500 output tokens, 8 to 110 characters, temperature 0.9).
- `app.py`: a "Generate with AI (optional)" checkbox, default off; fallback shows as a warning box.
- Tests: `tests/test_demo_generator_ai.py` mocks the HTTP layer and blocks any real request.
