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

### Demo Data Generator (optional)

Open the Demo Data Generator tab, choose a scenario, keep the default sizes, and click Generate Demo Data.
Optionally tick Generate with AI (needs an OpenRouter key; otherwise a fallback message appears and the Python data is used). Download both CSVs and upload them on Release Analysis. Healthy normally gives GO, Moderate Risk usually
CONDITIONAL GO, and High Risk NO-GO. Clicking again gives different data.

## 3. Scenario A – GO

1. Release Analysis: project "Sample Banking", version "2.0.0", date "2027-01-15".
2. Upload `sample_data/healthy_test_execution.csv` and `sample_data/healthy_defects.csv`.
3. Click Analyze Release.

Expected: total 30 tests, passed 29, failed 1, pass percentage 96.67%, 0 open Critical, 1 open High,
recommendation **GO** (all four rules pass).

## 4. Scenario B – CONDITIONAL GO

Use `sample_data/moderate_test_execution.csv` and `sample_data/moderate_defects.csv`. Expected: pass
percentage 96.67%, 4 open High defects, recommendation **CONDITIONAL GO** with only rule R4 triggered
(open High defects above the limit of 2).

## 5. Scenario C – NO-GO

Use `sample_data/high_risk_test_execution.csv` and `sample_data/high_risk_defects.csv`. Expected:
pass percentage 80.00%, 4 open Critical defects, 3 blocked tests, recommendation **NO-GO**. Mandatory
rules R1 (pass rate), R2 (open Critical) and R3 (blocked) fail, and R4 (4 open High, limit 2) also fails.
Failing IDs are listed.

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
