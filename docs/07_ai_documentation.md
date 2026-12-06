# 07 · AI (Generative AI) Documentation

## 1. AI features (guide requires three)
| # | Feature | Where | Technique |
|---|---------|-------|-----------|
| 1 | **AI Chat Assistant** – ask questions in plain English about the fleet | `/assistant` | Few-shot routing + role/context-based answer |
| 2 | **AI Maintenance Recommendation** per asset | Asset page → "AI recommendation" | Role-based + zero-shot, grounded in facts |
| 3 | **AI Report Generator** – executive summaries (fleet / maintenance / cost) | `/reports` | Context-based, written only from computed stats |

A zero-shot explainer (`ZERO_SHOT_EXPLAIN`) is also available for short condition explanations.

## 2. Model / API
Anthropic Messages API via `httpx`; model name from env `LLM_MODEL` (default `claude-sonnet-5-5`),
`temperature=0.2`, `max_tokens=600`, timeout configurable. The key is read from `ANTHROPIC_API_KEY`
(never committed; `.env` is git-ignored; on AWS it comes from Secrets Manager).
**Without a key, or if a call fails, every feature falls back to an offline mode** (keyword router and
grounded text templates), so the application and the demo work without internet. The UI and API
response show which `engine` produced the text (`llm` or `offline`).
Note: the live-LLM path was exercised in tests with a stubbed HTTP call only; it has not been run against the real API by the author of this repository.

## 3. AI workflow (diagram: `docs/diagrams/ai_flow.png`)
1. User question → **Router** (LLM with few-shot prompt, else keyword router) picks ONE tool name + args.
2. Application validates the tool against an **allow-list of 10 read-only tools** and accepts only string arguments.
3. The tool queries MongoDB and returns records (the *context*).
4. **Answer prompt** (role + context) turns the records into a short answer; if no LLM, a template renders them.
5. Disclaimer appended; response returned with the tool used and engine.
The LLM never writes queries and never sees the database directly.

Tools: `count_fleet_overview, assets_by_condition, assets_needing_review, asset_details, recent_readings, open_maintenance, overdue_maintenance, downtime_summary, cost_summary, fault_categories`.

## 4. Prompt engineering (source: `backend/app/ai/prompts.py`)
| Technique | Prompt | Idea |
|-----------|--------|------|
| **Few-shot** | `ROUTER_SYSTEM` | Tool catalogue + 4 worked Q→JSON examples, including a "none" case |
| **Role-based** | `ANSWER_SYSTEM`, `RECOMMEND_SYSTEM`, `REPORT_SYSTEM` | "You are AssetPulse… / a reliability-engineering assistant / a maintenance analyst" |
| **Context-based** | `ANSWER_SYSTEM`, `REPORT_SYSTEM` | Retrieved records/statistics are inserted; "use ONLY the DATA provided" |
| **Zero-shot** | `RECOMMEND_SYSTEM`, `ZERO_SHOT_EXPLAIN` | Plain instruction, constraints but no examples |

Key constraints in the prompts: answer ≤150 words; never invent IDs, values, dates, costs; describe predictions as
"estimated"; no safety-critical instructions; state when data does not contain the answer.
Recommendations are built from facts such as deviation of each sensor from the Healthy baseline
(p05/p95, e.g. vibration 1.66–4.31 mm/s, temperature 59.79–77.92 °C) so numbers quoted are verifiable.

## 5. Responsible AI
- **Grounding**: answers only from database records; offline fallback is deterministic.
- **Human in the loop**: every AI output and prediction carries a disclaimer that a qualified technician must review.
- **No safety instructions** or claims that a machine "will fail".
- **Least privilege**: read-only allow-listed tools; string-only args; no free-form DB access; RBAC still applies.
- **Prompt-injection resistance**: the model's tool choice is validated; data are passed as context, not as instructions; the model cannot call anything outside the catalogue. This reduces, but cannot eliminate, the risk.
- **Privacy / secrets**: no personal data is sent beyond asset records; keys only via environment/Secrets Manager.
- **Transparency**: engine label shown; ML limitations shown; synthetic-data notice.

## 6. Limitations
LLM text can still be wrong or vague; router may choose a wrong tool for unusual phrasing (falls back to "none");
offline mode is less fluent; no conversation memory across questions; English only; cost and latency depend on the API.
Tests (`test_ai.py`) cover routing, allow-list, grounding and fallback, not language quality.
