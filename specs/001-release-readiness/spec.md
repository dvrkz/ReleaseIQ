# Feature Specification: Release Readiness Assessment

**Feature Branch**: `001-release-readiness` (not created; branch hooks not configured)

**Created**: 2026-12-08

**Status**: Draft

**Input**: User description: "Create the functional specification for ReleaseIQ" (see `prd.md`, `CLAUDE.md`, `.specify/memory/constitution.md`)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Upload and Validate Release Reports (Priority: P1)

A QA engineer enters the project name, release version, and planned release date, then uploads a test execution report and a current defect report. The application checks each file and tells the engineer exactly what must be fixed before analysis can run.

**Why this priority**: Nothing else works without valid input. This is the entry point of the workflow.

**Independent Test**: Upload valid and invalid files and confirm that valid files are accepted and invalid files produce a readable message without any crash.

**Acceptance Scenarios**:

1. **Given** a valid CSV or Excel test report and defect report with all release details, **When** the engineer clicks Analyze Release, **Then** the files are accepted and analysis proceeds.
2. **Given** a file with a missing required column, **When** it is uploaded, **Then** the message names the missing column(s) and lists the columns that were found.
3. **Given** an empty file or a file with only headers, **When** it is uploaded, **Then** the message states that the file is empty and no analysis runs.
4. **Given** a file in an unsupported format (for example .pdf), **When** it is uploaded, **Then** the message lists the accepted formats (.csv, .xlsx).
5. **Given** a file larger than 10 MB, **When** it is uploaded, **Then** the message states the size limit and no analysis runs.
6. **Given** a missing project name, release version, or a release date not in YYYY-MM-DD format, **When** Analyze Release is clicked, **Then** each missing or invalid field is named in the message.

---

### User Story 2 - Test Execution Analysis (Priority: P1)

The engineer sees how many test cases were executed and their outcomes, so they can judge how far testing has progressed and how well it is passing.

**Why this priority**: Test pass rate is the primary evidence of release quality.

**Independent Test**: Analyze a known test report and compare the counts and pass percentage to values counted by hand.

**Acceptance Scenarios**:

1. **Given** a test report with 4 passed, 1 failed, and 1 blocked test cases, **When** analysis runs, **Then** the total is 6, passed is 4, failed is 1, blocked is 1, and the pass percentage is 66.7%.
2. **Given** a test report containing Not Run or unrecognised statuses, **When** analysis runs, **Then** those tests count toward the total and are never counted as passed, and the data warning lists the unrecognised values.
3. **Given** a test report where the same Test_Case_ID appears more than once, **When** analysis runs, **Then** only the first occurrence is counted and a warning lists the duplicate IDs.
4. **Given** any analysis, **When** the dashboard shows the pass percentage, **Then** the pass-rate formula is displayed beside it.

---

### User Story 3 - Defect Severity Analysis (Priority: P1)

The engineer sees how many defects are unresolved and, above all, how many unresolved Critical and High defects exist, with their IDs.

**Why this priority**: Open Critical and High defects are the most common reasons a release must be stopped or made conditional.

**Independent Test**: Analyze a defect report with known open and closed defects of each severity and check the counts and ID lists.

**Acceptance Scenarios**:

1. **Given** a defect report with 2 open Critical, 1 open High, and 3 closed defects, **When** analysis runs, **Then** the total is 6, open defects are 3, open Critical is 2, and open High is 1, with the IDs listed.
2. **Given** a defect with status "Unknown" or an unrecognised status, **When** analysis runs, **Then** it is labelled Unknown, counted as open (unresolved) in the risk assessment, and a validation warning names the unrecognised value.
3. **Given** a defect report with unrecognised severity values, **When** analysis runs, **Then** those defects are shown as Unknown severity and are not counted as Critical or High.

---

### User Story 4 - Go / Conditional Go / No-Go Recommendation (Priority: P1)

The engineer receives one clear release recommendation (GO, CONDITIONAL GO, or NO-GO) with the rules that were triggered, the supporting numbers, the reasons, and recommended actions. The recommendation is the same every time for the same data.

**Why this priority**: The recommendation is the primary decision output of the application.

**Independent Test**: Use test data designed to produce each outcome and confirm the correct recommendation, triggered rules, and actions.

**Acceptance Scenarios**:

1. **Given** pass rate at or above the minimum, zero open Critical defects, zero blocked tests, and open High defects at or below the limit, **When** analysis runs, **Then** the recommendation is GO.
2. **Given** all mandatory rules pass but open High defects exceed the limit, **When** analysis runs, **Then** the recommendation is CONDITIONAL GO and the High-severity rule is listed as triggered.
3. **Given** pass rate below the minimum, or open Critical defects above the limit, or blocked tests above the limit, **When** analysis runs, **Then** the recommendation is NO-GO and each triggered rule is listed with its actual and allowed values.
4. **Given** the engineer changes a release criterion (for example minimum pass rate 90%), **When** analysis is run again, **Then** the recommendation reflects the new criterion.
5. **Given** any recommendation, **When** it is displayed, **Then** it is labelled as an advisory assessment and states that the final decision rests with the human release team.

---

### User Story 5 - AI-Powered Risk Explanation (Priority: P2)

The engineer can request an AI-generated explanation of the release risks and suggested corrective actions. The explanation is clearly separated from confirmed findings and never changes the recommendation.

**Why this priority**: Adds explanation and guidance on top of the rule-based results, but the release can still be assessed without it.

**Independent Test**: Request the AI analysis with the service available and unavailable, and confirm the output and error handling.

**Acceptance Scenarios**:

1. **Given** analysis has completed and the AI service is available, **When** the engineer requests AI insights, **Then** the output contains: overall risk explanation, top release blockers, high-risk modules, possible defect patterns, suggested corrective actions, recommended retesting priorities, and an executive summary.
2. **Given** the AI output, **When** it is displayed, **Then** confirmed findings (taken from the data) are visually separated from possible explanations (hypotheses), and the output is labelled as AI-generated and advisory.
3. **Given** the AI service is unavailable, times out, rejects the request, or returns an unusable response, **When** the engineer requests AI insights, **Then** a clear error explaining the reason is shown, no AI-written content is invented, and the metrics and recommendation remain visible.
4. **Given** the AI service is not configured (no key), **When** the engineer opens AI insights, **Then** a message explains how to configure it, and the rest of the application works normally.
5. **Given** the AI output and the rule-based recommendation disagree, **When** both are displayed, **Then** the rule-based recommendation is shown as the official result.

---

### User Story 6 - Dashboard Visualization (Priority: P2)

The engineer views summary cards and interactive charts that update after each analysis, so the release status can be understood at a glance.

**Why this priority**: Improves comprehension and demonstration value, but the numbers and recommendation are already available in text form.

**Independent Test**: Run an analysis and check that every card and chart matches the calculated values.

**Acceptance Scenarios**:

1. **Given** a completed analysis, **When** the dashboard opens, **Then** summary cards show total test cases, passed, failed, blocked, pass percentage, total defects, open Critical, and open High.
2. **Given** a completed analysis, **When** the dashboard opens, **Then** four interactive charts appear: test status distribution, defects by severity, defects by module, and module-wise pass percentage.
3. **Given** the charts, **When** they are shown, **Then** colours are consistent: green for passed and low risk, amber for blocked and moderate risk, red for failed and high risk.
4. **Given** a new analysis is run, **When** it completes, **Then** the dashboard updates automatically without a page reload.

---

### User Story 7 - Error Handling and Safe Operation (Priority: P1)

The engineer can use the application without fear that bad input or an external failure will crash it. Uploaded data is never kept permanently.

**Why this priority**: Required for a reliable and trustworthy tool; affects every other story.

**Independent Test**: Feed invalid, malicious, and oversized inputs and confirm the application stays responsive and shows understandable messages.

**Acceptance Scenarios**:

1. **Given** any invalid input, **When** it is submitted, **Then** the application shows a message and continues running.
2. **Given** an uploaded cell containing control characters or very long text, **When** it is processed, **Then** the text is cleaned and shortened for display and is never executed.
3. **Given** an analysis has finished or the application is closed, **When** the engineer checks the project folder, **Then** no uploaded report is kept permanently.
4. **Given** the application is running, **When** it is reached from another computer on the network, **Then** it is not accessible unless the user deliberately enables sharing.

---

### Edge Cases

- What happens when a file has only blank rows? The file is treated as empty and rejected.
- How does the system handle a test report where every ID is blank? No usable rows remain, and the engineer is told to correct the IDs.
- What happens when the module name differs only in capitalisation (for example "Payments" and "payments")? They are grouped as one module using the most common spelling.
- What happens when there are no defects at all? The defect report is rejected because it contains no data rows.
- What happens when a test report has a Priority value that is not recognised? The test is kept and shown with Unknown priority, with a warning.
- What happens when the release criteria contain a negative number or a pass rate above 100? The criteria are rejected with a message, and the default values are not silently substituted.
- What happens when the AI service takes longer than the timeout? The request is stopped, a timeout message is shown, and the rule-based results remain visible.

## Requirements *(mandatory)*

### Functional Requirements

**Input and validation**

- **FR-001**: System MUST accept test execution and current defect reports in .csv or .xlsx format only.
- **FR-002**: System MUST reject files larger than 10 MB with a message stating the limit.
- **FR-003**: System MUST require the test report columns Test_Case_ID, Test_Scenario, Module, Status, and Priority, and the defect report columns Defect_ID, Description, Module, Severity, and Status. Column names MUST be matched case-insensitively.
- **FR-004**: System MUST reject empty files and files with no data rows, with a message stating the problem.
- **FR-005**: System MUST require project name, release version, and a planned release date in YYYY-MM-DD format.
- **FR-006**: System MUST skip rows with a blank ID and report how many were skipped.
- **FR-007**: System MUST keep only the first occurrence of a duplicate ID and report the duplicate IDs, so each item is counted once.
- **FR-008**: System MUST label unrecognised test statuses as Unknown. Unknown tests MUST count toward the total and MUST NOT count as passed.
- **FR-009**: System MUST label defects with an unrecognised status as Unknown, MUST count Unknown-status defects as open (unresolved) in the risk assessment, and MUST show a validation warning naming the unrecognised values.

**Calculations and recommendation**

- **FR-010**: System MUST calculate total, passed, failed, blocked, not-run, and unknown test counts, and the pass percentage as Passed ÷ Total × 100, shown with the formula.
- **FR-011**: System MUST calculate total, open, and closed defect counts, and open Critical and open High counts, listing their IDs.
- **FR-012**: System MUST let the user set the release criteria: minimum pass rate (default 95%), maximum open Critical defects (default 0), maximum open High defects (default 2), and maximum blocked tests (default 0).
- **FR-013**: System MUST produce exactly one of GO, CONDITIONAL GO, or NO-GO using the rules: NO-GO if the pass rate is below the minimum, open Critical defects exceed the limit, or blocked tests exceed the limit; otherwise CONDITIONAL GO if open High defects exceed the limit; otherwise GO.
- **FR-014**: System MUST show, for each recommendation, the triggered rules, the actual and allowed values, the reasons, and recommended actions drawn from the data.
- **FR-015**: System MUST calculate the recommendation without AI, so identical inputs and criteria always produce identical results.

**AI and dashboard**

- **FR-016**: System MUST send the AI service only summaries of the analysis (counts, and IDs with short descriptions of failed, blocked, and open critical/high items), never the full uploaded files.
- **FR-017**: System MUST show AI output with its seven sections (risk explanation, top blockers, high-risk modules, possible defect patterns, corrective actions, retesting priorities, executive summary), separating confirmed findings from hypotheses and labelling the output as AI-generated and advisory.
- **FR-018**: System MUST show a clear error and MUST NOT invent content when the AI service is unconfigured, unreachable, times out, rejects the request, or returns unusable output.
- **FR-019**: System MUST show the summary cards and four interactive charts (test status distribution, defects by severity, defects by module, module-wise pass percentage) after each analysis, with colours consistent across charts.

**Safety and testing**

- **FR-020**: System MUST NOT store uploaded reports permanently after analysis, and MUST NOT expose the AI credentials in the interface, logs, or error messages.
- **FR-021**: System MUST run locally by default and MUST NOT enable public sharing automatically.
- **FR-022**: System MUST have automated tests covering loading, validation, calculations, each recommendation outcome, and AI error handling with the AI service mocked; these tests MUST NOT require a real AI key or network access.

**PDF release report** (approved amendment)

- **FR-023**: The Release Report tab MUST let the engineer download a PDF containing: project name, release version, planned release date, analysis and report-generation timestamps, the recommendation with its reasons, test execution metrics, a module-wise summary, a defect severity summary, the open Critical and High defects, every risk rule with triggered rules marked and explained, the recommended actions, and the AI insights section. It MUST show "Please analyze a release first." when no analysis exists.
- **FR-024**: The report MUST reuse the stored analysis and the stored, validated AI result. It MUST NOT recalculate metrics or the decision and MUST NOT call the AI service.
- **FR-025**: The report MUST state clearly whether AI insights were generated (labelled AI-generated and advisory), were not generated, or failed (showing the failure message). It MUST NOT invent AI content.
- **FR-026**: A new analysis MUST clear the stored AI result and any previous PDF, and generating new AI insights MUST clear any previous PDF. The PDF MUST be built in memory and written only to a private temporary folder outside the project folder; report content MUST NOT be logged.
- **FR-027**: The Demo Data Generator tab MUST let the user choose a scenario (Healthy, Moderate Risk, High Risk, Random), the number of test cases and the number of defects, and MUST offer a Generate Demo Data button, a status message, and downloads for a Test Execution CSV and a Defect Report CSV.
- **FR-028**: Generated files MUST use the existing test and defect schemas, MUST pass the existing validators with no errors or warnings, MUST have unique IDs, MUST contain exactly the requested row counts, and MUST use module names that appear in both files.
- **FR-029**: Scenarios MUST differ in risk: Healthy has mostly passing tests and few serious open defects; Moderate Risk has some failures and moderate defect exposure; High Risk has more failures and open Critical and High defects; Random picks one of these three. The release decision for the data is still calculated only by the existing rule engine.
- **FR-030**: Each generation MUST use a fresh internal random seed so repeated clicks give different data. The generator MUST accept an optional fixed seed for tests and reproducibility (same seed, same data). The UI MUST NOT show a seed field or display the seed.
- **FR-031**: Generated data MUST be clearly labelled SYNTHETIC DEMO DATA (status message, tab notice and file names), MUST be fictional, and MUST NOT use real customer or production data.
- **FR-032**: CSV files MUST be written only to a new private temporary folder outside the project folder, MUST have unique file names, and MUST NOT be written to `sample_data/` or overwrite any existing dataset. Generated content MUST NOT be logged.
- **FR-033**: Generation MUST NOT call OpenRouter or any network service unless the user ticks Generate with AI (FR-034), and requested sizes MUST be validated (1 to 500 test cases, 1 to 300 defects) with a readable error when invalid.
- **FR-034**: The Demo Data Generator tab MUST offer an unticked-by-default "Generate with AI (optional)" checkbox. The Python dataset MUST be generated first; when ticked, OpenRouter MAY only rewrite `Test_Scenario` and defect `Description` text. Row counts, IDs, modules, test statuses, priorities, defect severities, defect statuses and the scenario profile MUST come only from Python.
- **FR-035**: The AI request MUST reuse the existing OpenRouter transport (`call_openrouter`), MUST contain only synthetic IDs, module names and priorities or severities (never uploaded reports or existing wording), and MUST be bounded: at most 25 test scenarios and 25 defect descriptions per generation, at most 1500 output tokens, text of 8 to 110 characters, and the existing 60-second timeout.
- **FR-036**: Every AI reply MUST be validated before any CSV is written: valid JSON, only requested IDs, text only, no emails or links, control characters removed, length capped. Spreadsheet formula injection MUST be neutralised by removing leading `=`, `+`, `-`, `@`, tab, carriage return and space. Items that fail keep the Python text. The enriched tables MUST still pass the existing validators with no errors or warnings, otherwise the AI result is discarded. The written CSV files MUST also be re-read with the existing `load_table` and validators before they are offered for download; if they fail, they are deleted and the Python dataset is used. The app MUST NOT duplicate validation rules and MUST NOT run or trigger Claude Code hooks.
- **FR-037**: If the key is missing or rejected, the request times out or fails, or the reply is invalid, the Python-generated dataset MUST be used and a clear "AI enrichment unavailable" message MUST be shown. Downloads MUST still work. AI-worded data MUST be labelled AI-generated and synthetic, and neither the key, prompts nor AI content MUST be logged.
- **FR-038**: AI wording MUST NOT change release metrics or the Go / Conditional Go / No-Go decision for the same dataset.

### Key Entities

- **Release**: Project name, release version, planned release date, and the release criteria used for the assessment.
- **Test Case**: Identifier, scenario, module, status (Passed, Failed, Blocked, Not Run, or Unknown), and priority.
- **Defect**: Identifier, description, module, severity (Critical, High, Medium, Low, or Unknown), and status (Open, Closed, or Unknown; Unknown is counted as open).
- **Release Assessment**: Calculated metrics, triggered rules, recommendation, reasons, and actions for one analysis run.
- **AI Insight**: Generated explanation sections, labelled as advisory, with the error reason if generation failed.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A QA engineer can complete an analysis of two valid reports (up to 20,000 rows each) and see the recommendation in under 60 seconds.
- **SC-002**: 100% of the counts and pass percentages match values counted independently from the same test data.
- **SC-003**: The recommendation for each of the three outcomes (GO, CONDITIONAL GO, NO-GO) is correct on every dedicated test dataset.
- **SC-004**: Repeating an analysis with identical files and criteria produces identical numbers and recommendations 100% of the time.
- **SC-005**: 100% of invalid uploads (missing columns, empty, wrong format, oversized) show a message that names the problem, with no crash.
- **SC-006**: When the AI service is unavailable, an error appears within 60 seconds and the metrics and recommendation remain visible 100% of the time.
- **SC-007**: A user can identify the release status and the top blockers from the dashboard within 1 minute without reading the raw files.

## Assumptions

- The planned release date is used for labelling only and does not change any calculation.
- The AI service is OpenRouter, configured through a local `.env` file, as decided in `CLAUDE.md` and `prd.md`. Requirements above describe behaviour only.
- Test and defect reports are supplied in a single sheet or CSV file each; the first sheet is read for Excel files.
- Demonstration data is synthetic. Users supply their own reports for real analyses.
- Only one release is analysed at a time; no history is kept between runs.
- Historical defect matching is not part of this specification and will be specified separately.
- A downloadable PDF release report is part of this specification (FR-023 to FR-026, approved amendment). It only formats results that already exist.
- The Demo Data Generator is part of this specification (FR-027 to FR-033 for the deterministic Phase 1, FR-034 to FR-038 for the optional AI wording of Phase 2). AI never creates or changes counts, IDs, modules, statuses, severities, priorities or decisions.

## Out of Scope

- Advanced retrieval-augmented search of historical defects (historical RAG is deferred and not implemented)
- Jira or other issue-tracker integration
- Release comparison across versions
- Cloud deployment or public sharing
- Multi-user authentication
- Multi-agent AI workflows
- Persistent storage of reports or analysis history
