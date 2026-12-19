# Tasks: Release Readiness Assessment

**Input**: `specs/001-release-readiness/` (spec.md, plan.md, data-model.md, research.md, contracts/ai-analysis.md, quickstart.md)

**Tests**: Requested. Constitution II and spec FR-022 require pytest tests for every implementation task. All OpenRouter calls are mocked.

**Organization**: Phases follow plan.md Phases A–G, grouped by user story (spec.md priorities: US1–US4 and US7 are P1, US5 and US6 are P2).

**Status**: `[x]` = implemented and checked on 2026-12-08 (imports verified; `app.py` served HTTP 200), plus the three alternatives listed in the Status Register at the end. `[ ]` = remaining. The Status Register (2026-12-12) classifies every task.

## Format: `- [ ] T### [P?] [US?] Description with file path`

- `[P]` = can run in parallel (different files, no unfinished dependency)
- `[US#]` = user story phases only
- Paths are relative to the project root `ReleaseIQ/`

---

## Phase 1: Setup (plan Phase A)

- [x] T001 Verify existing files: `app.py`, `src/__init__.py`, `src/config.py`, `src/data_loader.py`, `src/data_validator.py`, `src/release_analyzer.py`, `src/risk_engine.py`, `requirements.txt`
- [x] T002 [P] Update `requirements.txt`: set `gradio>=6.33,<7`; remove `sentence-transformers` (and `reportlab`, restored later by T054); keep `pandas`, `numpy`, `openpyxl`, `plotly`, `requests`, `python-dotenv`, `pytest`, `pyyaml`. Test: T003
- [ ] T003 [P] Create `tests/test_project_files.py::test_requirements_pins`: asserts `requirements.txt` contains `gradio>=6.33,<7` and does NOT contain `sentence-transformers` (`reportlab>=4.2,<6` is now expected, see T054)
- [ ] T004 [P] Create `.gitignore` (lines: `.env`, `.venv/`, `outputs/`, `__pycache__/`, `.pytest_cache/`) and `.env.example` (`OPENROUTER_API_KEY=` placeholder, `OPENROUTER_MODEL=openai/gpt-6-luna-pro`, comment "never commit a real key"). Test: T003 adds `test_gitignore_and_env_example` asserting `.env` and `.venv/` are in `.gitignore` and `.env.example` contains no string starting with `sk-`
- [x] T005 Create `tests/conftest.py` with fixtures: `write_csv(tmp_path, name, text)`, `write_xlsx(tmp_path, name, rows)` (openpyxl), `valid_test_df()` and `valid_defect_df()` returning clean DataFrames of 4 tests and 3 defects. Test: `pytest -q --collect-only` reports no errors

## Phase 2: Foundational (blocks all stories)

- [x] T006 Verify `src/config.py`: release defaults 95 / 0 / 2 / 0, `get_openrouter_settings()`, placeholder key detection, `OpenRouterSettings.__repr__` hides the key
- [x] T007 Add AI constants to `src/config.py`: `AI_MAX_OUTPUT_TOKENS = 1200`, `AI_TIMEOUT_SECONDS = 60`, `AI_PROMPT_MAX_CHARS = 12000`, `AI_MAX_ITEMS_PER_LIST = 25`, `AI_TEXT_MAX_CHARS = 200`. Test: create `tests/test_config.py` asserting these values, that `repr(OpenRouterSettings(api_key="sk-or-secret123456", model="m"))` does not contain `secret123456`, and that a placeholder key gives `configured == False`

## Phase 3: User Story 1 – Upload and Validate Reports (P1)

**Goal**: Reject bad uploads with readable messages; never crash. **Independent test**: upload valid and invalid files in the Release Analysis tab.

- [x] T008 [US1] Verify `src/data_loader.py` `load_table()`: CSV and XLSX read as text, 10 MB limit, empty-file and unsupported-format checks
- [x] T009 [P] [US1] Create `tests/test_data_loader.py`: CSV loads all cells as text; XLSX loads via `write_xlsx`; `.pdf` raises `DataLoadError` mentioning `.csv or .xlsx`; 0-byte file → "empty"; header-only → "no data rows"; 11 MB file → "exceeds the 10 MB limit"; missing path → "could not be found"; all-blank rows removed
- [x] T010 [US1] Verify `src/data_validator.py`: `validate_test_report`, `validate_defect_report`, `validate_release_info`, `clean_text` apply rules in data-model.md
- [x] T011 [P] [US1] Create `tests/test_data_validator.py`: missing `Status` → error naming `Status` and listing found columns; header `test case id` maps to `Test_Case_ID`; blank ID row skipped with a warning giving the row number; duplicate `Test_Case_ID` keeps first and warns with the ID; test status `Pass`→Passed, `Done`→Unknown with warning; defect status `Closed`/`Fixed`→Closed, `In Progress`→Open, `Done`→Closed, unrecognised→Open with warning; date `2027-13-01` → error mentioning YYYY-MM-DD; blank project name → error
- [x] T012 [P] [US1] Create `tests/test_app.py` upload cases against `app.run_release_analysis`: missing test file → output contains "Please fix" and "no file was provided"; empty file → "is empty"; `.txt` file → "unsupported file format". No code change to `app.py`

## Phase 4: User Story 2 – Test Execution Analysis (P1)

**Goal**: Correct counts and pass percentage with formula. **Independent test**: 4 Passed, 1 Failed, 1 Blocked → total 6, pass 66.7%.

- [x] T013 [US2] Verify `src/release_analyzer.py` `analyze_release()` test metrics: counts, `pass_rate`, `PASS_RATE_FORMULA`, failed/blocked lists sorted by priority, module table
- [x] T014 [P] [US2] Create `tests/test_release_analyzer.py::test_test_metrics`: 4 Passed + 1 Failed + 1 Blocked → `total_tests == 6`, `pass_rate == 66.67`; `PASS_RATE_FORMULA` contains "Passed tests ÷ Total unique test cases"; Not Run and Unknown count in total but not passed; `failed_tests` has Critical before Low; `module_table` has one row per module with correct `Total_Tests`

## Phase 5: User Story 3 – Defect Severity Analysis (P1)

**Goal**: Open defects and open Critical/High counts with IDs. **Independent test**: 2 open Critical + 1 open High + 3 closed → open 3, critical 2, high 1.

- [x] T015 [US3] Verify defect counts in `src/release_analyzer.py`: `open_defects`, `open_critical`, `open_high`, `open_critical_defects`, `open_high_defects`, `severity_counts_all`
- [x] T016 [P] [US3] Add `test_defect_counts` to `tests/test_release_analyzer.py`: 2 open Critical + 1 open High + 3 closed → `total_defects == 6`, `open_defects == 3`, `open_critical == 2`, `open_high == 1`, `open_critical_defects` IDs match; Unknown status counted as open; Unknown severity counted in `open_unknown_severity` and not in Critical/High
- [x] T017 [P] [US3] Add `test_repeated_descriptions` to `tests/test_release_analyzer.py`: "Payment timeout" and "payment timeout!" → one group with `count == 2`; "(no description)" is ignored

## Phase 6: User Story 4 – Go / Conditional Go / No-Go (P1)

**Goal**: One deterministic recommendation with triggered rules and actions. **Independent test**: data for each outcome gives the expected result.

- [x] T018 [US4] Verify `src/risk_engine.py`: `evaluate_release()` rules R1–R4, precedence NO-GO > CONDITIONAL GO > GO, reasons, `_recommended_actions`, `ADVISORY_NOTE`
- [x] T019 [P] [US4] Create `tests/test_risk_engine.py::test_decision_outcomes`: all rules pass → GO; open High 3 with limit 2 → CONDITIONAL GO (R4 triggered); pass rate 94.9 → NO-GO; 1 open Critical → NO-GO; 1 blocked → NO-GO; R2 and R4 both fail → NO-GO; each triggered rule has `actual` and `limit`; `advisory_note` contains "human release team". Build metrics with `analyze_release` from `conftest` fixtures
- [x] T020 [P] [US4] Add `test_validate_criteria` to `tests/test_risk_engine.py`: pass rate 101 → error; -1 critical → error; "abc" → error; 2.5 high → error ("whole number"); valid values return a `ReleaseCriteria`
- [x] T021 [P] [US4] Add `test_module_risk_table` to `tests/test_risk_engine.py`: module with open Critical → "High"; module with open High only → "Moderate"; clean module → "Low"; each row has a non-empty `Risk_Reason`

## Phase 7: User Story 7 – Error Handling and Safe Operation (P1)

**Goal**: Unexpected failures show a safe message; no permanent storage; local-only. **Independent test**: force an exception and check the message.

- [ ] T022 [US7] Update `app.py` `run_release_analysis`: wrap the analysis block in `try/except Exception`; return a red box "An unexpected error occurred. Check your files and try again." and log only the exception class name via `logging` (no file contents, no traceback text in the UI)
- [ ] T023 [P] [US7] Create `tests/test_safety.py`: (a) monkeypatch `app.analyze_release` to raise `RuntimeError("secret C:/x")` → output contains "unexpected error" and not "secret C:/x"; (b) running the analysis on temp CSVs creates no new files in the project `outputs/` folder; (c) `clean_text` removes control characters and turns a 600-char string into 500 chars ending with "…"; (d) `app.py` source contains `server_name="127.0.0.1"` and `share=False`

## Phase 8: User Story 5 – AI-Powered Risk Explanation (P2)

**Goal**: Validated, evidence-grounded AI sections, or a clear error. **Independent test**: mocked API success and each failure code.

- [x] T024 [US5] Create `src/ai_analyzer.py::build_ai_summary(metrics, decision, project_info)`: returns the input summary in `specs/001-release-readiness/contracts/ai-analysis.md`; caps each list at `AI_MAX_ITEMS_PER_LIST` (records `omitted_counts`); truncates descriptions to `AI_TEXT_MAX_CHARS`; keeps only `id`, `scenario`, `module`, `priority`, `description`, `defect_ids` fields; returns `_allowed_evidence` (all IDs, module names, metric keys) which is removed before sending. Depends on T007
- [x] T025 [P] [US5] Create `tests/test_ai_analyzer.py::test_summary`: 30 failed tests → 25 entries and `omitted_counts["failed_tests"] == 5`; 300-char description → 200 chars; summary has no fields beyond the allowed set; `_allowed_evidence` contains the test IDs and `pass_rate`
- [x] T026 [US5] Add `call_openrouter(messages, settings)` to `src/ai_analyzer.py`: `requests.post` to `OPENROUTER_URL` with `Authorization: Bearer`, JSON `model`, `messages`, `max_tokens=AI_MAX_OUTPUT_TOKENS`, `temperature=0.2`, `timeout=AI_TIMEOUT_SECONDS`; no key → raise `AIError("missing_key")` before any request; HTTP 401→`unauthorized`, 429→`rate_limited`, ≥500→`service_error`; `requests.Timeout`→`timeout`; `requests.ConnectionError`→`connection_error`. Depends on T007
- [x] T027 [P] [US5] Add `test_transport` to `tests/test_ai_analyzer.py` using `monkeypatch` on `src.ai_analyzer.requests.post` (no real network): success returns content; captured payload has `max_tokens == 1200` and `timeout == 60`; missing key → post never called; each error code maps correctly; no error message contains the key string
- [x] T028 [US5] Add `parse_ai_response(raw_text, allowed_evidence)` to `src/ai_analyzer.py` per contract rules 1–6: strip code fences; parse JSON; require all seven top-level keys; item `type` in {confirmed, hypothesis}; drop items whose evidence is outside `allowed_evidence` and count them as `dropped_items`; `confirmed` with no evidence → `hypothesis`; remove control characters; cap item text at 300 chars and section text at 800 chars. Depends on T024
- [x] T029 [P] [US5] Add `test_parse` to `tests/test_ai_analyzer.py`: valid JSON → sections ok; fenced JSON parsed; missing key → `unusable_response`; evidence `BUG999` (not allowed) → item dropped, `dropped_items == 1`; type `fact` → dropped; confirmed without evidence → hypothesis; control characters removed
- [x] T030 [US5] Add `analyze_release_risk(summary, settings)` and `AIResult` dataclass to `src/ai_analyzer.py`: builds system rules plus `<data>…</data>` user message from the summary without `_allowed_evidence`; if the serialized prompt exceeds `AI_PROMPT_MAX_CHARS`, reduce each list to 10 items and re-check; calls `call_openrouter`; calls `parse_ai_response`; returns `AIResult(status, error_code, message, sections, dropped_items)`; never raises. Depends on T026, T028
- [x] T031 [P] [US5] Add `test_token_limits_and_never_raises` to `tests/test_ai_analyzer.py`: 500 items with 500-char text → captured prompt ≤ 12,000 chars; every error path returns `status == "error"` with a message and no `sections`; an unexpected `RuntimeError` inside `requests.post` still returns an `AIResult` (no exception escapes)
- [x] T032 [US5] Update `app.py`: replace the AI Risk Insights "Coming Soon" block with a "Generate AI Insights" button and a `gr.HTML` output; add `gr.State` holding the summary from the last analysis; handler shows "Run Analyze Release first" when no state; renders sections with "Confirmed" and "Hypothesis" labels, an "AI-generated · advisory" banner, dropped-item count, and the error message on failure; shows the missing-key message when no key is set. Depends on T030. (Sequential with T036; both edit `app.py`)
- [x] T033 [P] [US5] Add `test_ai_rendering` to `tests/test_app.py`: `render_ai_result` for an ok result contains "AI-generated", "advisory", and "Hypothesis"; for an error result shows the message and no section text; the no-analysis handler returns "Run Analyze Release first"

## Phase 9: User Story 6 – Dashboard Visualization (P2)

**Goal**: Summary cards and four interactive charts that update after each analysis. **Independent test**: charts match the numbers on the summary cards.

- [x] T034 [US6] Create `src/charts.py` with colours GREEN `#16A34A`, AMBER `#D97706`, RED `#DC2626`, NAVY `#0B1F3A`, TEAL `#0D9488`, GREY `#94A3B8`, and four functions returning `plotly.graph_objects.Figure`: `status_distribution_fig(metrics)` (Passed green, Blocked amber, Failed red, Not Run and Unknown grey); `defects_by_severity_fig(metrics)` (stacked open vs closed); `defects_by_module_fig(metrics)`; `module_pass_rate_fig(metrics, criteria)` (green ≥ min, amber within 5 points below min, red lower). Depends on T013
- [x] T035 [P] [US6] Create `tests/test_charts.py`: each function returns a `go.Figure`; status figure has 5 categories and Passed bar is `#16A34A`; module pass-rate colours follow the rules; module with NaN pass rate is excluded without error; zero defects does not raise
- [x] T036 [US6] Update `app.py` Release Dashboard tab: replace "Coming Soon" with summary cards (existing `_summary_html`), decision banner (existing `_decision_html`), and four `gr.Plot` components from `src/charts.py`; `run_release_analysis` also returns the figures and stores metrics, decision, and criteria in `gr.State`. Depends on T034, T032 (sequential edits to `app.py`)
- [x] T037 [P] [US6] Update `tests/test_app.py`: `run_release_analysis` on sample CSVs returns four `go.Figure` objects and a non-empty state; update earlier assertions in T012 for the new return shape; `build_app()` returns Blocks with tab labels "Release Analysis", "Release Dashboard", "AI Risk Insights", "Historical Defect Intelligence", "Release Report", "Demo Data Generator"

## Phase 9b: PDF Release Report (approved amendment, FR-023 to FR-026)

**Goal**: Downloadable PDF built from the stored analysis and stored AI result. **Independent test**: the PDF text shows the stored metrics, rules, recommendation and the correct AI state, with no recalculation or AI call.

- [x] T054 Add `reportlab>=4.2,<6` to `requirements.txt`
- [x] T055 Create `src/report.py` (`build_release_report`, `ai_report_status`, `save_report_temp`) using ReportLab, in memory, reading stored results only
- [x] T056 Update `app.py`: store `analysed_at`; add an `ai_state` holding the validated `AIResult`; replace the Release Report "Coming Soon" with a Generate PDF Report button, status message and `gr.File`; clear the AI result and PDF on a new analysis
- [x] T057 Create `tests/test_report.py`: PDF content, AI present/absent/failed, long and special text, no AI call, no recalculation, stale clearing
- [x] T058 Update `tests/test_app.py` for the new state key, output counts and AI handler (`run_ai_insights`)

## Phase 9c: Demo Data Generator, Phase 1 (approved amendment, FR-027 to FR-033)

**Goal**: Downloadable synthetic test and defect CSVs for four scenarios, different on every click. **Independent test**: generated files pass the validators, can be loaded and analysed, and the same seed reproduces the same data.

- [x] T059 Add demo limits to `src/config.py`
- [x] T060 Create `src/demo_generator.py` (`generate_demo_data`, `validate_request`, `write_demo_csvs`, `create_demo_files`) with Healthy, Moderate Risk, High Risk and Random profiles, fresh internal seed and optional fixed seed, unique IDs and consistent modules
- [x] T061 Update `app.py`: replace the Demo Data Generator "Coming Soon" with scenario dropdown, test and defect counts, Generate Demo Data button, status message and two `gr.File` downloads; no seed field
- [x] T062 Create `tests/test_demo_generator.py`: schemas, four scenarios, seeds, unique IDs, row counts, loadable and analysable CSVs, temp storage outside the project, no network, UI wiring
- [x] T063 Update `specs/001-release-readiness/` (spec FR-027 to FR-033, this plan amendment, these tasks), `README.md`, and `quickstart.md`

## Phase 9d: Demo Data Generator, Phase 2 optional AI wording (approved amendment, FR-034 to FR-038)

**Goal**: Optionally reword test scenarios and defect descriptions with OpenRouter without changing any number or decision. **Independent test**: with a mocked transport, valid replies change only the two text columns, every failure keeps the Python dataset, and decisions are identical.

- [x] T064 Add optional `max_tokens` and `temperature` to `call_openrouter` in `src/ai_analyzer.py` (defaults unchanged) and `AI_DEMO_*` limits to `src/config.py`
- [x] T065 Add `sanitize_ai_text`, `enrich_with_ai` and `create_demo_files(use_ai=...)` to `src/demo_generator.py`
- [x] T066 Update `app.py`: "Generate with AI (optional)" checkbox (default off) and warning-styled fallback message
- [x] T067 Create `tests/test_demo_generator_ai.py` (mocked): valid reply, invalid JSON, missing key, timeout, 401/403, other service errors, formula injection, offline fallback, request bounds, unchanged decisions, UI wiring
- [x] T068 Update spec (FR-034 to FR-038), plan, tasks, quickstart and README

## Phase 10: Polish – Samples, CI, Documentation (plan Phases F–G)

- [ ] T038 [P] Create synthetic sample files in `sample_data/`: `go_test_execution.csv` (20 tests, 19 Passed, 1 Failed), `go_test_execution.xlsx` (same rows), `go_current_defects.csv` (0 open Critical, 1 open High); `conditional_test_execution.csv` (19 Passed of 20), `conditional_current_defects.csv` (3 open High, 0 open Critical); `nogo_test_execution.csv` (16 Passed, 2 Failed, 2 Blocked), `nogo_current_defects.csv` (1 open Critical). IDs TC001…TC020 and BUG001…. Test: `tests/test_sample_data.py` loads each file via `load_table` and the validators with no errors, and asserts decisions GO, CONDITIONAL GO, NO-GO
- [ ] T039 [P] Create `sample_data/README.md` listing each file, its expected recommendation, and stating the data is synthetic. Test: `tests/test_sample_data.py::test_readme_says_synthetic`
- [ ] T040 [P] Create `.github/workflows/ci.yml`: triggers on `push` and `pull_request`; `ubuntu-latest`; Python `3.11`; `pip install -r requirements.txt`; env `OPENROUTER_API_KEY: ""`; step `pytest -q`. Test: `tests/test_project_files.py::test_ci_workflow` loads the YAML and asserts the Python version, a pytest step, and no reference to an AI secret
- [ ] T041 [P] Rewrite `README.md`: overview; features; tech stack; folder structure; PowerShell install (`python -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, `pip install -r requirements.txt`); `.env` from `.env.example`; `python app.py`; uploads; AI setup; "no database" privacy note; `pytest -q`; troubleshooting. Test: `tests/test_project_files.py::test_readme_sections` checks headings and the strings `python app.py`, `PowerShell`, `pytest -q`
- [ ] T042 [P] Add a "Demo walkthrough" section to `README.md` using the scenarios in `specs/001-release-readiness/quickstart.md` and the `sample_data/` files. Test: `test_readme_sections` also asserts `go_test_execution.csv` appears
- [ ] T043 Verify full suite: run `pytest -q` until all tests pass; run `python app.py` and confirm HTTP 200 at `http://127.0.0.1:7860`. Fix failures before continuing (this task is the verification step for phases 1–10)

## Phase 11: Capstone Deliverables (Claude Code skill, hooks, MCP, evidence)

Hook scripts are Python so they run unchanged on Windows PowerShell. Claude Code passes JSON on stdin (fields such as `tool_name`, `tool_input.command`, `tool_input.file_path`, `tool_input.content`); exit code 2 blocks the action and sends stderr back to Claude.

- [ ] T044 [P] Create `.claude/skills/releaseiq-readiness-check/SKILL.md` with frontmatter `name: releaseiq-readiness-check` and a one-line `description`. Steps: run `pytest -q`; evaluate each `sample_data` pair with `evaluate_release`; output a table of decision, pass rate, and open defect counts. Test: `tests/test_capstone.py::test_custom_skill_frontmatter` parses the frontmatter and checks both fields
- [ ] T045 [P] Create standard hook `.claude/hooks/block_destructive.py` (PreToolUse, matcher `Bash`): blocks commands containing `rm -rf`, `git push --force`, or `del /s` with exit 2 and a stderr reason. Test: `tests/test_hooks.py`: `rm -rf /tmp/x` → exit 2; `ls` → exit 0
- [ ] T046 [P] Create standard hook `.claude/hooks/check_python_syntax.py` (PostToolUse, matcher `Write|Edit`): if `file_path` ends in `.py`, run `py_compile`; on failure exit 2 with the error text. Test: `tests/test_hooks.py`: broken `.py` → exit 2; valid `.py` → exit 0; `.md` file → exit 0
- [ ] T047 [P] Create standard hook `.claude/hooks/run_tests_on_stop.py` (Stop): runs `pytest -q --tb=line` and writes the last summary line to stderr; always exits 0; skips immediately when env `RELEASEIQ_IN_HOOK=1` is set (prevents recursion). Test: `tests/test_hooks.py`: script compiles; with `RELEASEIQ_IN_HOOK=1` it exits 0 without running pytest
- [ ] T048 [P] Create project-specific hook `.claude/hooks/secret_guard.py` (PreToolUse, matcher `Write|Edit`): blocks writes to any file named `.env` (not `.env.example`) and any content matching `sk-or-[A-Za-z0-9_-]{10,}`; exits 2 with a reason that never repeats the matched text. Test: `tests/test_hooks.py`: `.env` path → exit 2; fake key `sk-or-TESTKEY1234567890` → exit 2 and stderr does not contain the key; `OPENROUTER_API_KEY=` placeholder → exit 0
- [ ] T049 Register the four hooks in `.claude/settings.json`: PreToolUse `Bash` → block_destructive; PreToolUse `Write|Edit` → secret_guard; PostToolUse `Write|Edit` → check_python_syntax; Stop → run_tests_on_stop. Commands use `python .claude/hooks/<name>.py`. Depends on T045–T048. Test: `tests/test_hooks.py::test_settings_registers_hooks` loads the JSON and asserts four entries whose script paths exist
- [ ] T050 [P] Create `.mcp.json` at project root with server `releaseiq-files`: command `npx`, args `["-y", "@modelcontextprotocol/server-filesystem", "./sample_data", "./specs"]`. Requires Node.js (not a Python dependency). Test: `tests/test_capstone.py::test_mcp_config` checks valid JSON, the server key, that args include `sample_data`, and that the file contains no `sk-` or `OPENROUTER` strings
- [ ] T051 Record MCP usage evidence: start Claude Code in the project; run `/mcp` to confirm `releaseiq-files` is connected; ask Claude to list `sample_data` through that server; save the command, the output excerpt, and the date to `docs/evidence/mcp-usage.md`. Depends on T050. Test: `tests/test_capstone.py::test_mcp_evidence` asserts the file exists and names `releaseiq-files`
- [ ] T052 [P] Create `docs/evidence/README.md` as an index of: `pytest-output.txt`, `ci-run-link.md`, `screenshots/` (dashboard, AI error state, GO/CONDITIONAL/NO-GO), `skill-transcript.md`, `hook-evidence.md`, `mcp-usage.md`. Test: `tests/test_capstone.py::test_evidence_index` asserts each name appears in the index
- [ ] T053 Collect submission evidence: `pytest -q > docs/evidence/pytest-output.txt`; screenshots to `docs/evidence/screenshots/`; record one blocked hook run and one passing run in `docs/evidence/hook-evidence.md`; record the skill run in `docs/evidence/skill-transcript.md`; record the CI run URL in `docs/evidence/ci-run-link.md`. Depends on T043–T052. Test: `tests/test_capstone.py::test_pytest_evidence` asserts `pytest-output.txt` contains "passed" and no "failed"

---

## Dependencies & Execution Order

- Phase 1 and 2 block everything else. T002/T004 can run in parallel; T005 needs nothing else.
- US1 → US2 → US3 → US4 are sequential by priority but their tests are independent of one another; all reuse `tests/conftest.py`.
- US7 (T022) must follow US1 (T012) because both edit `app.py`.
- US5 (P2): T024 → T026 → T028 → T030 → T032. Tests (T025, T027, T029, T031, T033) can be written alongside each implementation.
- US6 (P2): T034 needs only the metrics module; T036 follows T032 because both edit `app.py`.
- Polish (T038–T043) follows all user stories. Capstone (T044–T053) follows polish; T049 follows T045–T048.

**Parallel examples**:
- After T005: run T002, T003, T004 together.
- Within US4: run T019, T020, T021 together (same file, add test functions only; coordinate merges).
- Capstone hooks T045–T048 can be written in parallel.

## Implementation Strategy

- **MVP**: Phases 1–7 (US1–US4 and US7). This is the complete rule-based Go/No-Go assessment with validation and error handling, and most of it already works. The remaining work is the tests.
- **Increment 2**: US5 (AI) then US6 (dashboard).
- **Increment 3**: Polish (samples, CI, README) and capstone deliverables.
- **Stop conditions**: each phase ends with `pytest -q` passing. Never commit `.env`.

## Status Register (2026-12-12)

Each task is in exactly one category. Checked against the repository on 2026-12-12; no application code, tests or hooks were changed to produce this register.

- **Completed (45):** T001, T002, T005 to T018, T020, T021, T024 to T028, T030, T032 to T037, T054 to T068.
- **Satisfied by alternative implementation (3, checked):** T019, T029, T031. The behaviour is covered by tests with different names: `tests/test_risk_engine.py` (`test_all_rules_pass_gives_go`, `test_open_high_above_limit_gives_conditional_go`, `test_open_critical_and_blocked_give_no_go`, `test_pass_rate_just_below_minimum_gives_no_go`); `tests/test_ai_analyzer.py` (`test_valid_json_is_accepted`, `test_fenced_json_is_parsed`, `test_unparseable_reply_is_unusable`, `test_unknown_evidence_drops_the_item`, `test_prompt_is_capped`, `test_every_error_path_returns_an_error_result`).
- **Deferred (0 tasks):** no task in this file has a recorded deferral. The following are deferred by `prd.md` section 7 and `spec.md` (not tasks): historical RAG / vector search, historical defect matching (Historical Defect Intelligence is a placeholder), Gmail MCP, multi-user authentication, release comparison, persistent storage. Whether CI (T040) or the evidence collection (T051 to T053) should be deferred to submission is a decision for the project owner. It has not been made here.
- **Remaining required (20 open):**
  - T003: create `tests/test_project_files.py::test_requirements_pins`.
  - T004: `.gitignore` and `.env.example` exist. The test is missing. The contents of `.env.example` were not verified in this audit.
  - T022: unexpected-error wrapper in `run_release_analysis` is not implemented.
  - T023: `tests/test_safety.py` does not exist.
  - T038: partly satisfied. `healthy_*`, `moderate_*` and `high_risk_*` CSVs exist and give GO, CONDITIONAL GO and NO-GO. Still required: the `go_*`, `conditional_*` and `nogo_*` files as named, the `.xlsx` variant, and `tests/test_sample_data.py`.
  - T039: `sample_data/README.md` does not exist.
  - T040: `.github/workflows/ci.yml` does not exist. CI is not implemented.
  - T041: partly satisfied. `README.md` covers install, `.env`, running, uploads, AI setup, privacy and `pytest -q`. Still required: a troubleshooting section and `test_readme_sections`.
  - T042: partly satisfied. The README has a sample-data table and the quickstart has a walkthrough, but no "Demo walkthrough" section. Test missing.
  - T043: the 277-test suite passes. `python app.py` returning HTTP 200 was not verified in this audit.
  - T044: `releaseiq-readiness-check` is not built. `release-test-gap-detective` is not a substitute, because its SKILL.md says it does not produce a Go/No-Go decision. Decision needed: build T044, or amend it.
  - T045 to T048: the four standard hooks are not built. `.claude/hooks/` does not exist.
  - T049: `.claude/settings.json` registers the SessionStart welcome hook and the PostToolUse CSV validation hook. It does not register the four hooks above.
  - T050: partly satisfied. `.mcp.json` runs a read-only `releaseiq-files` server on `sample_data/`, pinned to 2.4.3. It differs from T050: absolute path, no `./specs`, `--read-only` added. `tests/test_capstone.py::test_mcp_config` is missing.
  - T051 to T053: `docs/` does not exist, so the evidence files are missing.

**Implemented but not traced to a task:** `.claude/skills/release-test-gap-detective/` (skill); SessionStart welcome hook and PostToolUse CSV validation hook (`scripts/validate_csv.py`, tested in `tests/test_validate_csv_hook.py`); the revised AI Risk Insights panel (main view plus a closed "View Detailed Evidence" accordion), with changes to `tests/test_app.py` and `tests/test_report.py`. The panel change is not yet in `spec.md` or the tasks. FR-008 is still met.

## Completion Summary (for `/speckit-tasks` report)

- Total tasks: 68 (T001 to T068). Completed: 45. Satisfied by alternative (checked): 3. Deferred: 0. Open: 20, all listed under Remaining required. T038 and T050 are partly satisfied by alternatives.
- MVP scope (Phases 1 to 7): not yet complete. T003, T004, T022 and T023 are open.
- Phases 9b, 9c and 9d (PDF report; Demo Data Generator Phase 1 and Phase 2): all tasks completed.
- Parallel opportunities: 32 tasks marked `[P]`.
