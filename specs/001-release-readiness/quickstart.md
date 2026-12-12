# Quickstart: Validate Release Readiness Assessment

Use this guide to confirm the feature works end-to-end. Run all commands from the project root.

## Prerequisites

- Python 3.11 or newer
- A virtual environment with `requirements.txt` installed
- Optional: an OpenRouter key in `.env` for the AI steps (see `.env.example`)

## 1. Automated tests (no key needed)

```powershell
.\.venv\Scripts\Activate.ps1
pytest -q
```

Expected: all tests pass. AI tests use mocked responses, so they run offline.

## 2. Start the application

```powershell
python app.py
```

Expected: the terminal shows a local URL (http://127.0.0.1:7860). Open it in a browser. Six tabs
appear: Release Analysis, Release Dashboard, AI Risk Insights, Historical Defect Intelligence,
Release Report, Demo Data Generator.

## 3. Scenario A – GO

1. Release Analysis: project "Sample Banking", version "2.0.0", date "2027-01-15".
2. Upload `sample_data/go_test_execution.csv` and `sample_data/go_current_defects.csv`.
3. Click Analyze Release.

Expected: total 20 tests, passed 19, failed 1, pass percentage 95.0%, recommendation **GO**
(see the rule checks: all pass because failed tests do not break R1 at the default 95% threshold).

## 4. Scenario B – CONDITIONAL GO

Use `sample_data/conditional_*` files. Expected: **CONDITIONAL GO** with rule R4 triggered
(open High defects above the limit of 2).

## 5. Scenario C – NO-GO

Use `sample_data/nogo_*` files. Expected: **NO-GO** with R2 (open Critical defects) and R3
(blocked tests) triggered, listed with IDs.

## 6. Scenario D – Invalid input

Upload a CSV missing the `Status` column. Expected: a message names the missing column and lists
the columns found; the application keeps running.

## 7. Scenario E – Dashboard

After Scenario A, open Release Dashboard. Expected: summary cards match the numbers above; four
interactive charts are present; colours are green (passed), amber (blocked), red (failed or high risk).

## 8. Scenario F – AI insights

1. With a valid key in `.env`, run Scenario A and open AI Risk Insights. Click Generate.
   Expected: seven sections; each item labelled confirmed or hypothesis, with evidence IDs.
2. Remove the key from `.env`, restart, and repeat. Expected: a message naming the missing key;
   the dashboard and recommendation stay visible.

## Troubleshooting

- Port in use: stop the other program using port 7860.
- Excel "could not be read": save the file as .xlsx or .csv and try again.
