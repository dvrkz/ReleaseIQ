# ReleaseIQ

ReleaseIQ is a local Gradio app that helps QA engineers assess software release readiness. It reads a test execution report and a current defect report, calculates release metrics in Python, and returns a deterministic **GO**, **CONDITIONAL GO** or **NO-GO** recommendation. An optional OpenRouter AI model explains the risks and suggests actions. The AI is advisory only and never changes metrics or decisions.

It is a capstone demonstration tool. It processes uploads in memory or temporary storage and stores nothing permanently.

## Features

- Upload one test execution file and one defect file (`.csv` or `.xlsx`).
- Validation with plain-language messages for missing columns, empty files, blank or duplicate IDs, and unrecognised values.
- Test metrics (total, passed, failed, blocked, not run, unknown, pass rate) and defect metrics (total, open, open Critical and High).
- Four release rules with configurable limits (defaults: pass rate ≥ 95%, open Critical ≤ 0, open High ≤ 2, blocked ≤ 0).
- Dashboard with summary cards and four interactive Plotly charts.
- Optional AI risk insights through OpenRouter, clearly marked as AI-generated and advisory.
- PDF release report built from the results already on screen.
- Demo Data Generator: creates downloadable **SYNTHETIC DEMO DATA** test and defect CSVs in four scenarios (Healthy, Moderate Risk, High Risk, Random), with an optional AI wording step.
- Claude Code project tooling: a SessionStart welcome hook, a CSV validation hook, a read-only filesystem MCP server, and a custom skill.

## Current status

| Area | Status |
|---|---|
| Upload, validation, metrics, rule engine, dashboard | Implemented |
| AI risk insights (OpenRouter) | Implemented, optional |
| PDF release report | Implemented |
| Historical Defect Intelligence tab | Placeholder ("coming soon") |
| Demo Data Generator tab | Implemented (deterministic synthetic data; optional AI wording) |
| Historical RAG / vector search | Deferred: not implemented; out of v1 scope (`prd.md` §7) |
| Gmail MCP | Not implemented |
| GitHub Actions CI | Not implemented (no `.github/` workflow file) |
| Custom skill `release-test-gap-detective` | Implemented |
| Claude Code hooks (SessionStart welcome, CSV validation) | Implemented |
| Filesystem MCP `releaseiq-files` (read-only, `sample_data/`) | Implemented |

## Requirements

- Python 3.11 or newer
- An OpenRouter API key, only if you want AI insights. The rest of the app works without one.

## Setup

Run all commands from the project root.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Optional: AI configuration

Create a `.env` file in the project root (copy from `.env.example`) and set:

```ini
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=openai/gpt-4o-mini   # optional; this is the default
```

`.env` is git-ignored. Real environment variables take priority over the file. Never commit your key, and the key is never shown in the UI or written to logs.

## Running the app

```bash
python app.py
```

Open **http://127.0.0.1:7860** in a browser. The app binds to localhost only.

The interface has six tabs: Release Analysis, Release Dashboard, AI Risk Insights, Historical Defect Intelligence, Release Report, and Demo Data Generator.

## Usage

1. **Release Analysis:** enter the project name, release version and planned date.
2. Upload the test execution file and the defect file.
3. Click **Analyze Release**. Metric cards and the recommendation appear, with triggered rules and reasons.
4. **Release Dashboard:** review the summary and charts (status distribution, defects by severity, defects by module, module pass rate).
5. **AI Risk Insights:** click **Generate AI Insights**, with a key configured. Without one, you get a clear message and the rule-based results stay visible.
6. **Release Report:** click **Generate PDF Report** to download a report built from the current results.

### Input file format

Column names are matched case-insensitively. Spaces and hyphens are treated as underscores.

| File | Required columns |
|---|---|
| Test execution | `Test_Case_ID`, `Test_Scenario`, `Module`, `Status`, `Priority` |
| Defects | `Defect_ID`, `Description`, `Module`, `Severity`, `Status` |

Limits: 10 MB per file and 20,000 rows.

### Sample data

Synthetic files are in `sample_data/`. Each set has a test file and a defect file:

| Set | Files | Expected decision (default criteria) |
|---|---|---|
| Healthy | `healthy_test_execution.csv`, `healthy_defects.csv` | GO (pass rate 96.67%) |
| Moderate | `moderate_test_execution.csv`, `moderate_defects.csv` | CONDITIONAL GO (4 open High defects) |
| High risk | `high_risk_test_execution.csv`, `high_risk_defects.csv` | NO-GO (pass rate 80.00%, 4 open Critical, 3 blocked) |

`hook_demo_invalid.csv` is an intentionally invalid file for testing the validation hook.

## How the decision works

Metrics and decisions are calculated in Python (`src/release_analyzer.py`, `src/risk_engine.py`). The same input always gives the same result.

| Rule | Check | Type |
|---|---|---|
| R1 | Pass rate ≥ minimum (default 95%) | Mandatory |
| R2 | Open Critical defects ≤ maximum (default 0) | Mandatory |
| R3 | Blocked tests ≤ maximum (default 0) | Mandatory |
| R4 | Open High defects ≤ maximum (default 2) | Advisory |

- Any mandatory rule fails → **NO-GO**
- Only the advisory rule fails → **CONDITIONAL GO**
- All rules pass → **GO**

Pass rate = passed ÷ total tests × 100, rounded to two decimals. A defect counts as open unless its status is Closed (or an equivalent closed status). Unknown statuses count as open.

## Running the tests

```bash
pytest -q
```

The suite has 277 tests across 12 files. AI tests (including the demo data AI tests) mock OpenRouter, so no API key or network access is needed.

## Project structure

```
app.py                  Gradio UI and application entry point
src/
  config.py             Settings, limits, defaults, .env handling
  data_loader.py        CSV and XLSX reading
  data_validator.py     Column, value and ID validation
  release_analyzer.py   Test and defect metrics
  risk_engine.py        Release rules and GO / CONDITIONAL GO / NO-GO
  ai_analyzer.py        OpenRouter client, prompt summaries, reply validation
  charts.py             Plotly figures
  report.py             ReportLab PDF builder
  demo_generator.py     Synthetic demo data (scenarios, CSV export, optional AI wording)
tests/                  pytest suite
sample_data/            Synthetic CSV files (committed; the generator never writes here)
scripts/validate_csv.py Hook script used by Claude Code
specs/                  Feature specification, plan, contracts and quickstart
prd.md                  Product requirements
```

## Claude Code project tooling

These files support development in Claude Code. They are not needed to run the app.

- **Hook** (`.claude/settings.json`): a `PostToolUse` hook runs `scripts/validate_csv.py` after Write or Edit. It reuses the app's own loader and validators, warns only, and never blocks or changes the file.
- **SessionStart hook** (`.claude/settings.json`): prints a short welcome message when a session starts.
- **Filesystem MCP** (`.mcp.json`): a read-only server (`@modelcontextprotocol/server-filesystem`, pinned to 2.4.3) scoped to `sample_data/`, which contains no `.env` file. Write, edit, move, copy and directory-creation tools are denied in `.claude/settings.json`, and Claude Code's built-in Read of `.env` files is denied there too.
- **Custom skill** (`.claude/skills/release-test-gap-detective/`): `/release-test-gap-detective <test_execution.csv> <defects.csv>` reports evidence-based testing gaps with Given/When/Then scenarios. It does not produce a Go/No-Go decision.

## Privacy and security

- Uploaded files are not stored permanently.
- Only minimal summaries (counts, IDs and module rows) are sent to OpenRouter for risk insights.
- Demo data AI requests contain only synthetic IDs, module names and priorities or severities, never uploaded files.
- The API key is read from `.env` and never displayed or logged.
- Uploaded text is treated as data and never executed.
- Data in the repository is synthetic only. Demo Data Generator output is fictional and kept only in a private temporary folder.

## Known limitations

- Single user, local use only. There is no authentication.
- No Jira or other issue-tracker integration.
- No persistent storage and no release comparison across versions.
- AI output depends on the chosen model and is advisory only.
- The Historical Defect Intelligence tab is a placeholder. Historical RAG / vector search is deferred and not implemented.
- No GitHub Actions CI workflow yet. Run `pytest -q` locally.
- Demo Data Generator AI wording is optional and limited to test scenario and defect description text.

## Demo Data Generator

The **Demo Data Generator** tab creates **SYNTHETIC DEMO DATA**: fictional test execution and defect reports for trying the app. No customer or production data is used.

### Using the tab

1. Choose a **Scenario**: Healthy, Moderate Risk, High Risk or Random.
2. Set **Number of test cases** (1 to 500, default 30) and **Number of defects** (1 to 300, default 12).
3. Optionally tick **Generate with AI (optional)** (see below).
4. Click **Generate Demo Data**. The status message confirms what was made.
5. Download **Download Test Execution CSV** and **Download Defect Report CSV**, then upload both on Release Analysis.

Each click creates different data. The random seed is internal and is never shown, so there is no seed field.

### Scenario profiles

| Scenario | What it produces |
|---|---|
| Healthy | Mostly passing tests, no open Critical defects and few open High defects. Usually GO. |
| Moderate Risk | Some failed tests and moderate defect exposure. Usually CONDITIONAL GO. |
| High Risk | More failed and blocked tests, and open Critical and High defects. NO-GO. |
| Random | Picks one of the three profiles at random. The status message says which one. |

Python sets the row counts, unique IDs (`TC-001`, `DEF-001`, ...), module names, test statuses, priorities, defect severities and defect statuses. Defects only use modules that appear in the test file. The rule engine calculates the decision from the generated files, as it does for any upload.

### Output files

- Files go into a new private temporary folder outside the project. They are never written to `sample_data/`, and the folder is removed when the app exits.
- File names are unique and start with `SYNTHETIC_DEMO_`.
- Both files are checked with the app's own loader and validators before they are offered for download.
- The files use the standard ReleaseIQ schemas. The SYNTHETIC label appears in the tab notice, the status message and the file names, not as a CSV column.

### Optional AI wording

**Generate with AI** is off by default. When ticked:

- Python builds the whole dataset first. OpenRouter is then asked only to rewrite `Test_Scenario` and defect `Description` text for up to the first 25 rows of each file (at most 1500 output tokens).
- The request contains only synthetic IDs, module names and priorities or severities. Uploaded reports and existing wording are never sent.
- Each reply is validated: only requested IDs, text only, no emails or links, control characters removed, length capped. Leading `= + - @`, tab and space are stripped so spreadsheet formulas cannot run.
- The enriched files must pass the same validation as the Python files before they are offered. If they do not, they are deleted.
- If the key is missing, the request times out, the service fails, or the reply is invalid, the Python-generated dataset is used. The tab shows an "AI enrichment unavailable" message, and the downloads still work.
- AI never changes counts, IDs, statuses, severities or the Go / CONDITIONAL GO / NO-GO decision.

The Claude Code CSV validation hook is a development tool. The app does not run it.

## Documentation

- [prd.md](prd.md): product requirements and acceptance walkthrough
- [specs/001-release-readiness/](specs/001-release-readiness/): specification, plan, data model, AI contract and tasks
- [CLAUDE.md](CLAUDE.md): development rules for this repository
