# CLAUDE.md - ReleaseIQ Development Instructions

1. **Purpose:** ReleaseIQ is a local Gradio capstone app that assesses software release readiness from test and defect reports (see `prd.md`).
2. **Stack:** Python 3.11+, Gradio 6.x, Pandas, Plotly, OpenPyXL, ReportLab, python-dotenv, pytest, OpenRouter API (via HTTP).
3. **Structure:** `app.py` (Gradio UI), `src/` (config, data_loader, data_validator, release_analyzer, risk_engine; AI, RAG, charts, report, demo modules planned), `tests/`, `sample_data/`, `requirements.txt`.
4. **Specs:** Follow `prd.md` and any Spec Kit specs under `.specify/`.
5. **Preserve working code:** Do not modify, delete, or regenerate existing files unless the task requires it. Ask before overwriting.
6. **One feature at a time:** Implement and verify one feature before starting the next.
7. **Tests:** Write and run pytest tests for every feature.
8. **Mock AI in tests:** Mock OpenRouter calls. Automated tests must not need a real API key or network.
9. **Secrets:** Never hardcode API keys. Read them from `.env` (template: `.env.example`).
10. **Logging:** Never log API keys, uploaded file contents, or other confidential data.
11. **Determinism:** Release metrics and Go/No-Go decisions are calculated in Python and must be reproducible.
12. **AI scope:** Use AI only for risk explanations and recommendations. AI must not change metrics or decisions.
13. **Dependencies:** Do not add frameworks or databases beyond the stack above (no Streamlit, Flask, FastAPI, SQLite, ChromaDB, LangChain).
14. **Concise output:** Keep responses short to save tokens.
