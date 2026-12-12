# Research: Release Readiness Assessment

No NEEDS CLARIFICATION items remained after reviewing the spec and existing code.

## Decision 1: Charts with Plotly rendered in Gradio

- **Decision**: Build figures with `plotly.graph_objects` in `src/charts.py`; display with `gr.Plot`.
- **Rationale**: Interactive hover and zoom, native Gradio 6 support, already in the stack.
- **Alternatives considered**: Gradio native `gr.BarPlot` (less control over the fixed colour map
  and stacked open/closed bars); matplotlib (static images, not in the stack).

## Decision 2: Single AI interface module

- **Decision**: `src/ai_analyzer.py` exposes one public function, `analyze_release_risk(summary, settings)`,
  and one private transport function that calls OpenRouter with `requests.post`.
- **Rationale**: Constitution III requires one small interface. A single module is also the one
  place mocked in tests.
- **Alternatives considered**: An OpenRouter SDK (new dependency, not needed for one endpoint);
  LangChain (explicitly excluded).

## Decision 3: Structured JSON without provider-specific JSON mode

- **Decision**: Ask the model for JSON in the prompt; parse it (stripping code fences if present);
  validate it strictly against `contracts/ai-analysis.md`.
- **Rationale**: `response_format: json_object` is not supported by every OpenRouter model, and
  the default model is configurable. Strict local validation works for any model.
- **Alternatives considered**: JSON mode with retry on failure (more credits used, more complexity).

## Decision 4: Grounding through evidence IDs

- **Decision**: Every AI item must list `evidence` values that exist in the input summary
  (defect IDs, test IDs, module names, or metric keys). Items with unknown evidence are dropped
  and the count is shown to the user.
- **Rationale**: Directly enforces "AI explanations must be grounded in actual data" and "must not
  invent defects, metrics, or evidence".
- **Alternatives considered**: Trusting the prompt alone (not verifiable).

## Decision 5: Token and size limits

- **Decision**: Max 25 items per list in the summary; descriptions truncated to 200 characters;
  prompt capped at 12,000 characters; `max_tokens` 1,200; timeout 60 s.
- **Rationale**: Keeps cost and latency predictable; meets "send only minimum relevant summaries".
- **Alternatives considered**: Sending whole tables (violates privacy and cost goals).

## Decision 6: Session-only state

- **Decision**: Hold metrics, decision, and summaries in `gr.State` for the browser session.
- **Rationale**: Meets "no persistent upload storage" with no database.
- **Alternatives considered**: Writing a cache file (violates storage rule).

## Decision 7: Dependencies

- **Decision**: Keep gradio, pandas, openpyxl, plotly, requests, python-dotenv, numpy, pytest.
  Remove sentence-transformers and reportlab.
- **Rationale**: Those two belong to out-of-scope features; sentence-transformers alone pulls in
  torch (several GB).
- **Alternatives considered**: Keeping them for future use (violates scope and dependency rules).

## Decision 8: CI

- **Decision**: One GitHub Actions workflow on Ubuntu with Python 3.11 that runs pytest.
- **Rationale**: Demonstrates automated testing without secrets.
- **Alternatives considered**: Windows matrix (adds time; deferred).

## Decision 7 amendment: ReportLab restored for PDF reports

- **Decision**: Add `reportlab>=4.2,<6` back to `requirements.txt` for the approved PDF release report.
- **Rationale**: It is already in the approved stack (`CLAUDE.md`), is pure Python with no heavy
  dependencies (unlike `sentence-transformers`), and builds PDFs in memory. `sentence-transformers`
  stays removed.

