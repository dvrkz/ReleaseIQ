<!--
SYNC IMPACT REPORT (temporary scratch for review; remove before committing)
Version change: (unversioned template) → 1.0.0 (initial ratification)
Modified principles: all template placeholders replaced (initial adoption, no prior principles)
  - I. Security
  - II. Test-Driven Development
  - III. AI Reliability
  - IV. Data Accuracy
  - V. Scope Control
  - VI. Privacy
Added sections: Technology & Operational Constraints; Development Workflow; Governance
Removed sections: none
Deferred TODOs: none
-->

# ReleaseIQ Constitution

## Core Principles

### I. Security
API keys MUST be read only from `.env` (or real environment variables). Keys MUST NOT be
hardcoded in source, tests, sample data, or documentation, and MUST NOT appear in the UI,
logs, or error messages. `.env` MUST be listed in `.gitignore`; `.env.example` MUST contain
placeholders only.
Rationale: a leaked key exposes the owner's account and costs money.

### II. Test-Driven Development
Every feature MUST have automated pytest tests, written first or alongside the implementation,
and the tests MUST pass before the feature is considered complete. All OpenRouter calls MUST be
mocked in automated tests. No test may require a real API key or network access.

### III. AI Reliability
All model access MUST go through one small interface module. AI prompts MUST contain only
minimal summaries of the actual uploaded data. AI output MUST be labelled as AI-generated and
advisory, and MUST separate confirmed findings from hypotheses. When the API fails, the app
MUST show a clear error and MUST NOT fabricate replacement content.

### IV. Data Accuracy
All metrics (counts, pass percentage) and Go / Conditional Go / No-Go decisions MUST be
calculated by deterministic Python code from the uploaded data. AI MUST NOT alter metrics or
decisions. Identical inputs MUST produce identical outputs. Duplicate IDs and unknown values
MUST be handled by documented rules.

### V. Scope Control
The project MUST follow `prd.md`. Version 1 MUST NOT add databases, vector databases, or
frameworks beyond the stack listed in `CLAUDE.md`. Features listed as out of scope in `prd.md`
MUST NOT be built without a constitution amendment.

### VI. Privacy
Demo and test data MUST be synthetic. Uploaded reports MUST be processed temporarily and MUST
NOT be stored permanently. Logs MUST NOT contain personal data, confidential defect content, or
secrets.

## Technology & Operational Constraints

- Python 3.11+ with Gradio for the user interface; runs locally by default. Public sharing MUST
  NOT be enabled automatically.
- Uploads MUST be size-limited and validated before any processing.
- Dependencies MUST be listed in `requirements.txt`.

## Development Workflow

- Work on one feature at a time. Verify and run its tests before starting the next.
- Existing working code MUST be preserved. Existing files MUST NOT be overwritten without asking.
- Each feature plan and change MUST be checked against Principles I–VI.

## Governance

This constitution supersedes other development practices. `prd.md` and `CLAUDE.md` MUST stay
consistent with it.

- **Amendments**: changes MUST be made in this file, state the reason in the commit message,
  and update the version and dates below.
- **Versioning**: MAJOR for removing or redefining a principle; MINOR for a new principle or
  section, or materially expanded guidance; PATCH for wording clarifications.
- **Compliance**: every feature plan and change MUST be reviewed against this constitution.
  Violations MUST be fixed, or justified in writing before merging.

**Version**: 1.0.0 | **Ratified**: 2026-12-08 | **Last Amended**: 2026-12-08
