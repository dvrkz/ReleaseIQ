# Contract: AI Risk Analysis (OpenRouter)

The only external interface. Implemented in `src/ai_analyzer.py`.

## Request

- Endpoint: `POST https://openrouter.ai/api/v1/chat/completions`
- Headers: `Authorization: Bearer <OPENROUTER_API_KEY>`, `Content-Type: application/json`
- Body: `model` = `OPENROUTER_MODEL`; `max_tokens` = 1200; `temperature` = 0.2;
  one system message (rules) and one user message containing the summary JSON between
  `<data>` and `</data>` delimiters.
- Timeout: 60 seconds.

### Input summary (the only data sent)

```json
{
  "project": "<name, max 100 chars>",
  "release_version": "<max 50 chars>",
  "planned_date": "YYYY-MM-DD",
  "decision": {"status": "GO|CONDITIONAL GO|NO-GO", "triggered_rules": ["R1", "..."]},
  "metrics": {"pass_rate": 0.0, "total_tests": 0, "passed": 0, "failed": 0, "blocked": 0,
              "open_critical": 0, "open_high": 0, "total_defects": 0},
  "failed_tests": [{"id": "", "scenario": "<=200 chars>", "module": "", "priority": ""}],
  "blocked_tests": [{"id": "", "scenario": "", "module": "", "priority": ""}],
  "open_critical_defects": [{"id": "", "description": "<=200 chars>", "module": ""}],
  "open_high_defects": [{"id": "", "description": "", "module": ""}],
  "module_table": [{"module": "", "pass_rate": 0.0, "failed": 0, "blocked": 0, "open_high": 0}],
  "repeated_descriptions": [{"description": "<=200 chars>", "defect_ids": [""]}]
}
```

Limits: at most 25 entries per list (the rest are counted in `omitted_counts`); total prompt ≤ 12,000 characters.
Allowed evidence values are every `id`, every `module` name, and metric keys
`pass_rate`, `failed`, `blocked`, `open_critical`, `open_high`.

## Response (model must return JSON only)

```json
{
  "overall_risk_explanation": {"text": "<=800 chars>"},
  "top_release_blockers":          [ITEM],
  "high_risk_modules":             [ITEM],
  "possible_defect_patterns":      [ITEM],
  "suggested_corrective_actions":  [ITEM],
  "recommended_retesting_priorities": [ITEM],
  "executive_summary": "<=800 chars>"
}
```

`ITEM` = `{"text": "<=300 chars", "type": "confirmed" | "hypothesis", "evidence": ["<allowed value>", "..."]}`

## Validation rules (applied locally)

1. Strip Markdown code fences; parse as JSON. Failure → error `unusable_response`.
2. All seven top-level keys present with correct types. Failure → error `unusable_response`.
3. Each ITEM: `type` in the enum; `text` non-empty; `evidence` non-empty list.
4. An ITEM whose evidence contains any value not in the allowed set is dropped; the dropped count
   is returned as `dropped_items`.
5. Text is cleaned (control characters removed) before display.
6. A `confirmed` item must reference at least one evidence value; otherwise it is downgraded to
   `hypothesis`.

## Result returned to the UI

- `status`: `ok` | `error`
- `error_code`: `missing_key` | `timeout` | `unauthorized` | `rate_limited` | `service_error` |
  `connection_error` | `unusable_response` (only when `error`)
- `message`: user-readable text (never contains the key or prompt contents)
- `sections`: validated content (only when `ok`)
- `dropped_items`: integer

## Error messages (examples)

| Code | Message shown |
|------|---------------|
| missing_key | Add your OpenRouter key to the `.env` file (see README). The rule-based results are unaffected. |
| timeout | The AI service did not respond within 60 seconds. Try again later. |
| unauthorized | The OpenRouter key was rejected. Check `OPENROUTER_API_KEY` in `.env`. |
| rate_limited | The AI service rate limit was reached. Wait a minute and try again. |
| service_error | The AI service returned an error. Try again later. |
| connection_error | Could not reach the AI service. Check your internet connection. |
| unusable_response | The AI response could not be validated, so no AI insights are shown. |
