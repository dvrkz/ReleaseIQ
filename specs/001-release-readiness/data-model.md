# Data Model: Release Readiness Assessment

All data is held in memory for the browser session. Nothing is persisted.

## Test Case (validated test row)

| Field | Type | Rules |
|-------|------|-------|
| Test_Case_ID | text | Required; unique (first occurrence kept); max 500 chars after cleaning |
| Test_Scenario | text | Required |
| Module | text | Required; blank becomes "Unspecified"; case-insensitive grouping |
| Status | enum | Passed, Failed, Blocked, Not Run, Unknown |
| Priority | enum | Critical, High, Medium, Low, Unknown |

## Defect (validated defect row)

| Field | Type | Rules |
|-------|------|-------|
| Defect_ID | text | Required; unique (first occurrence kept) |
| Description | text | Required; blank becomes "(no description)" |
| Module | text | As for Test Case |
| Severity | enum | Critical, High, Medium, Low, Unknown |
| Status | enum | Open, Closed, or Unknown; unrecognised values are labelled Unknown, counted as open, and reported |

## Release Criteria

| Field | Default | Rule |
|-------|---------|------|
| min_pass_rate | 95 | 0 to 100 |
| max_open_critical | 0 | Whole number ≥ 0 |
| max_open_high | 2 | Whole number ≥ 0 |
| max_blocked | 0 | Whole number ≥ 0 |

## Release Metrics (calculated)

- Counts: total tests, passed, failed, blocked, not run, unknown; total, open, closed defects;
  open Critical, High, Medium, Low, Unknown severity.
- `pass_rate` = Passed ÷ Total tests × 100.
- Module table: per module totals, pass rate (NaN when no tests), failed, blocked, open defects.
- Lists: failed tests, blocked tests, open Critical defects, open High defects (sorted by priority or ID).
- Repeated descriptions: normalised text shared by two or more defects.

## Decision (calculated)

- Status: GO, CONDITIONAL GO, or NO-GO.
- Rules R1 to R4 (see `src/risk_engine.py`); each has actual, limit, passed, explanation.
- Reasons and recommended actions derived from triggered rules.

## AI Analysis Result (validated)

- Seven sections; each item has `text`, `type` (confirmed or hypothesis), and `evidence` list.
- Item count after validation and the number of dropped items are stored.
- Status: `ok`, or `error` with a user-readable reason. No partial fabricated content.

## State transitions

`idle` → (Analyze, valid input) → `analysed` → (AI request) → `ai_ok` | `ai_error`.
Invalid input returns to `idle` with errors shown. A new Analyze resets AI results.
