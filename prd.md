# ReleaseIQ - Product Requirements Document

## 1. Project Scope
ReleaseIQ is a local, Gradio-based application that helps QA engineers assess software release readiness. It reads a test execution report and a current defect report, calculates release metrics in Python, and produces a deterministic Go / Conditional Go / No-Go recommendation. An OpenRouter AI model explains the risks and suggests actions, and the results appear in a dashboard. Version 1 is a capstone demonstration tool that processes data temporarily and stores nothing permanently.

## 2. Problem Statement
QA teams manually review test execution results and defect reports before every release. This is slow, error-prone, and makes it hard to see release risks quickly and consistently.

## 3. Target User
QA Engineers (and release coordinators who consume their assessment) using a local workstation.

## 4. Happy Path
1. Enter project name, release version, and planned release date.
2. Upload a test execution CSV or Excel file.
3. Upload a current defect CSV or Excel file.
4. ReleaseIQ validates the files and calculates test and defect metrics.
5. ReleaseIQ identifies unresolved Critical and High defects and failed or blocked tests.
6. ReleaseIQ produces a rule-based Go / Conditional Go / No-Go recommendation.
7. OpenRouter AI explains the risks and suggests actions (advisory only).
8. Results are displayed in the Gradio dashboard.

## 5. Functional Requirements
- **FR-1 Upload:** Users can upload one test execution report and one current defect report in .csv or .xlsx format.
- **FR-2 Validation:** The app checks required columns, empty files, unsupported formats, file size, blank and duplicate IDs, and unrecognised values, and shows understandable messages.
- **FR-3 Test metrics:** The app calculates total, passed, failed, blocked, not-run and unknown tests, and the pass percentage using the documented formula.
- **FR-4 Defect metrics:** The app counts total, open, and open Critical and High defects, and lists them by ID.
- **FR-5 Release criteria:** Users can configure the minimum pass rate and maximum open Critical, open High, and blocked counts (defaults: 95%, 0, 2, 0).
- **FR-6 Recommendation:** A Python rule engine returns GO, CONDITIONAL GO, or NO-GO, with triggered rules, reasons, and recommended actions. The AI cannot change this result.
- **FR-7 Dashboard:** The Gradio dashboard shows summary cards, the recommendation, and interactive Plotly charts (status distribution, defects by severity and module, module pass rate).
- **FR-8 AI analysis:** With a configured OpenRouter key, the app sends only minimal summaries to the model and shows its risk explanation, blockers, and actions, clearly marked as AI-generated and advisory.
- **FR-9 Error handling:** If the AI call fails (missing key, timeout, rate limit, bad response), the app shows a clear error and keeps the rule-based results working. No AI content is fabricated.
- **FR-10 Testing:** Automated pytest tests cover loading, validation, calculations, the decision rules, and AI error handling with a mocked API. The tests need no real API key.

## 6. Non-Functional Requirements
- **Privacy:** Uploaded files are processed in memory or temporary storage and are not kept permanently. Only minimal summaries are sent to OpenRouter.
- **Security:** The API key is read from `.env` and never shown in the UI or logs. Uploaded text is treated as untrusted data and never executed.
- **Determinism:** Release calculations and decisions are reproducible for the same input.
- **Reliability:** Bad input never crashes the app. Calls to OpenRouter have timeouts.
- **Usability:** Professional navy, white, and teal interface; clear status and loading messages.
- **Portability:** Runs locally on Windows and Linux with Python 3.11+ via `python app.py`.
- **Data:** Demonstration data is synthetic only. No customer data.

## 7. Out of Scope (Version 1)
- Jira or other issue-tracker integration
- Cloud deployment or public sharing
- Multi-user authentication
- Release comparison across versions
- Advanced RAG or vector databases (deferred; not implemented)
- Persistent database storage
- Multi-agent AI workflows

## 8. Three-Minute Acceptance Walkthrough
1. **0:00** Run `python app.py` and open the local URL. The navy-and-teal header and six tabs appear.
2. **0:30** In Release Analysis, enter a project name, version, and date, then upload the test and defect files.
3. **1:00** Click Analyze Release. Metric cards show total, passed, failed, blocked, and pass percentage, with the formula.
4. **1:30** The Release Dashboard shows the recommendation, triggered rules, and charts that match the numbers.
5. **2:00** Open AI Risk Insights and generate the analysis. The risk explanation and actions appear, marked as advisory.
6. **2:30** Remove the API key (or use an invalid one) and repeat. A clear error appears, and the rule-based results stay visible.
7. **2:45** Upload a file with a missing column. A readable error is shown and the app does not crash.

## 9. Approved Scope Additions

These additions were approved after the original scope above. They are specified in `specs/001-release-readiness/spec.md` and planned in `specs/001-release-readiness/plan.md`. They do not change the decision rules in section 5 (FR-6).

- **PDF Release Report (FR-023 to FR-026).** A downloadable PDF built in memory from the stored analysis and the stored AI result. It does not recalculate metrics or the decision and does not call the AI service. It is written only to a private temporary folder outside the project.
- **Demo Data Generator, Phase 1 (FR-027 to FR-033).** Creates SYNTHETIC DEMO DATA test execution and defect CSVs for four scenarios: Healthy, Moderate Risk, High Risk and Random. Python sets all counts, IDs, modules, statuses, severities and profiles. Files use the existing schemas, pass the existing validators, and are written to unique files in a private temporary folder.
- **Demo Data Generator, Phase 2 optional AI wording (FR-034 to FR-038).** Optional and off by default. When enabled, OpenRouter may only rewrite the `Test_Scenario` and defect `Description` text of synthetic demo data. Invalid or failed AI output falls back to the Python-generated dataset.

### AI data boundaries

AI may process only:

1. Minimal summaries of validated uploaded release data, for risk explanations (FR-8). Raw uploaded files and rows are never sent.
2. Synthetic demo data generated by ReleaseIQ, for the optional wording in the Demo Data Generator. Only synthetic IDs, module names and priority or severity are sent.

AI never changes metrics, the Go / Conditional Go / No-Go decision, or any value other than the two text fields listed above.

### Still deferred

Historical RAG / vector search and historical defect matching (section 7) remain deferred and are not implemented.
