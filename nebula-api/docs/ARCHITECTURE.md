# Architecture

Two rules decide where new code goes. Everything else follows from them.

## Rule 1: `agentkit` is the reusable half, `game` is the Nebula half

`app/agentkit/` holds the Agent machinery that has nothing to do with Nebula:
model construction and fallback, output guardrails, per-request tracing,
retrieval, MCP clients. It is meant to be lifted out into a standalone package
later, so it must never import from `app.game`.

`app/game/` holds everything that only makes sense inside Nebula: who Sakura is,
what a quest is, how mood works.

If you cannot describe a piece of code without naming a Nebula character, item
or rule, it belongs in `game`. Otherwise it belongs in `agentkit`.

## Rule 2: dependencies point one way

```
api  ->  game  ->  agentkit  ->  infra / config / shared
```

`api` knows about `game`. `game` knows about `agentkit`. Nothing points back up.
The one deliberate exception is `app/config/__init__.py` importing
`agentkit.observability.logging` to wire logging at startup — that is the
composition root doing its job, not a layer violation.

## Runtime boundary

Unity renders and sends intent. It does not write the ledger.

```mermaid
flowchart LR
  Unity[Unity renders and sends intent]
  API[FastAPI]
  LLM[LLM chooses a tool]
  Svc[quest_service and inventory_service]
  DB[(SQLite)]
  Unity -->|HTTP| API
  API --> LLM
  LLM -->|tool call only| Svc
  Svc -->|only writers| DB
  API -->|text and read models| Unity
```

A talk turn can ask the soul agent to mark a quest ready or claim a reward. The tool runs Python that checks the item catalog and quest status, then writes quest status and the reward in one transaction. The bag is a read of that table. Naming an item in the reply does not insert a row. Unknown, inactive, or non-grantable ids are rejected before any write. `[[GIFT:]]` is a client cue after a successful grant. While tokens stream, an unclosed `[[` is held and an illegal tag is dropped. A legal `[[ANIM:WAVE]]` or catalog `[[GIFT:]]` is forwarded in the same shape. The server still appends `[[MOOD:]]` and, on a real local fallback, `[[SYSTEM:OFFLINE]]` after the model text.

## Where new things go

| You are adding | Server location | Notes |
|---|---|---|
| A gameplay domain (battle, party, crafting) | `app/game/<domain>/` | Own `service.py`, `defs.py`, and a graph if it needs one |
| HTTP routes for that domain | `app/api/v1/<domain>.py` | Register in `app/api/v1/__init__.py`; `main.py` never changes |
| Request/response models | `app/schemas/<domain>.py` | One module per domain |
| New database tables | `app/infra/models.py` | Single `Base` so `create_all` stays complete |
| A new LLM provider or fallback strategy | `app/agentkit/llm/` | Keep it parameterized, no Nebula names |
| A new guardrail | `app/agentkit/guardrails/` | |
| Authored content (lore, dialogue text) | `app/content/` | Committed to git |
| Anything generated at runtime | `var/` | Gitignored; never commit |

## When a chat turn looks wrong

Every log line is prefixed `rid=<request_id> sid=<session_id>`. Grep one `rid=` to see that turn.

At the end of `/completions`, one line starts with `chat_turn_complete`. Its fields answer:

| Field | Question |
|---|---|
| `route` | Which path ran (`angry`, `world`, or `soul`) |
| `tool_rejections` | Did a tool pre-check refuse a call, or `none` |
| `fallbacks` | Did a model or node fall back, or `none` |
| `guardrail_violation_count` | How many output-guardrail hits (names in `guardrail_violations`) |
| `duration_ms` | How long the turn took |

Guardrail hits are not fallbacks. A stripped `[[ANIM:]]` tag does not mean the cloud model failed.

## Model time budget

There is no wall-clock timeout on a model call. A cutoff would drop a slow reply that was about to succeed. The budget is retries, then the next provider:

- Google, the primary: `max_retries=2` for a transient failure, then the runnable moves to Groq.
- Groq: `max_retries=1`.
- If the soul cloud agent still raises, the node calls local Ollama and marks `soul_local_ollama`. The saved reply and the live stream then include `[[SYSTEM:OFFLINE]]` once. Unity already treats that tag as the offline state. A model-written copy of the tag is removed on any other turn, so a normal cloud reply cannot turn the client gray. Groq catching a Gemini failure is a row in `llm_calls` (`fallback=true`); it does not emit the offline tag, because that reply is still from a cloud model.

Each attempt is a row in `var/llm_calls.db` (provider, model, latency, token counts when the provider returns them, and whether that hop is a fallback). `calls_for_request(request_id)` lists one turn oldest-first, so Google then Groq then Ollama stays in order. `recent_llm_calls(n)` is the last n attempts. `daily_llm_summary()` groups by UTC day and provider. Prices are not computed here.

## Tests and evals mirror the source tree

`tests/agentkit/`, `tests/game/`, `tests/api/`, `tests/shared/`, `tests/evals/`.
A test for `app/game/quests/service.py` goes in `tests/game/`.

Golden cases live in `evals/cases/`, one YAML per suite. `load_cases()` reads
the whole directory, so adding `battle.yaml` requires no code change.

## Battle system, concretely

When multi-agent turn-based combat lands, it is a new domain and nothing else
moves:

- `app/game/battle/` — turn resolution, intent blackboard, teammate agents
- `app/api/v1/battle.py` — routes, registered in the v1 aggregate router
- `app/schemas/battle.py` — request/response models
- `evals/cases/battle.yaml` — golden cases for decision quality
- `tests/game/test_battle_*.py`

The coordination logic that turns out to be domain-agnostic (blackboard,
conflict resolution, planning loops) graduates into
`app/agentkit/orchestration/` once a second consumer exists — not before.
