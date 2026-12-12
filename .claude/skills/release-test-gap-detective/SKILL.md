---
name: "release-test-gap-detective"
description: "Compare a ReleaseIQ test execution CSV with a defect CSV to find evidence-based testing gaps, then suggest prioritized Given/When/Then test scenarios. Does not produce a Go/No-Go decision."
argument-hint: "<test_execution.csv> <defects.csv>"
compatibility: "Requires ReleaseIQ CSV schemas (see sample_data/)"
metadata:
  author: "ReleaseIQ"
user-invocable: true
disable-model-invocation: true
allowed-tools: Read Grep Glob
---

## Input

`$ARGUMENTS` = two CSV paths: test execution file, then defect file. If either is missing, unreadable, or lacks required columns, stop and say what is needed. Never guess paths.

- Tests: `Test_Case_ID, Test_Scenario, Module, Status, Priority`
- Defects: `Defect_ID, Description, Module, Severity, Status` (optional historical: `Release_Version, Resolution`)

## Rules

- Read only the two given CSVs. Never read `.env`, never print secrets, never call OpenRouter, never run or edit code.
- Do not compute pass rate or issue Go/No-Go; that belongs to `risk_engine.py`. If asked, point to the app.
- Use only evidence in the files. Cite IDs. Never invent modules, IDs, counts, or history.
- Match columns case-insensitively; treat spaces/hyphens as `_`. Match modules case-insensitively.
- Status: Failed, Blocked, Not Run count as unexecuted/failing; unrecognised test status = Unknown. Defect statuses Closed/Fixed/Resolved/Verified/Done/Rejected/Duplicate/Cancelled/Won't Fix are closed; anything else (including unrecognised) is treated as **open**.

## Steps

1. **Modules with test problems:** per module, list Failed, Blocked, Not Run test IDs.
2. **Modules with open Critical/High defects:** list defect IDs and severity.
3. **Repeated patterns:** group defects whose descriptions are identical after lowercasing and stripping punctuation (2+ IDs). If a `Release_Version` column exists, note modules recurring across versions; otherwise say history is unavailable.
4. **Findings.** Classify each as exactly one of:
   - **Confirmed Execution Issue:** a test row is explicitly `Failed` or `Blocked`. Cite the test ID.
   - **Potential Coverage Gap:** a scenario appears missing from the test descriptions for an open defect or repeated pattern. Never label missing coverage as confirmed unless the data shows it directly; state what to verify.
   - **Coverage Verification Needed:** a related test is `Passed`, but an open defect suggests a possible mismatch. State what to verify (e.g. what the test actually exercises).
   Always state the evidence behind the label. Scenario relevance is a judgment from `Test_Scenario` text; flag it as such.
5. **Scenarios:** for each gap, suggest tests. Priority:
   - **High:** open Critical defect, or open High defect combined with failed/blocked tests in the same module
   - **Medium:** open High defect alone, repeated pattern, or failed/blocked tests alone
   - **Low:** Medium/Low severity only, or Not Run only

## Output (concise)

1. Evidence table: Module | Failed/Blocked/Not Run IDs | Open Critical/High IDs | Repeated patterns
2. Gaps, grouped High → Medium → Low. For each:
   - **[Confirmed Execution Issue|Potential Coverage Gap|Coverage Verification Needed]:** one line
   - **Evidence:** IDs
   - **Why recommended:** one line
   - **Scenario:**
     ```
     Given <precondition>
     When <action>
     Then <expected result>
     ```
3. Limitations: data not provided (e.g. no history), assumptions made, and that this is not a release decision.

Given/When/Then must describe behavior grounded in the defect or test text only; do not add features or steps the data does not support.
