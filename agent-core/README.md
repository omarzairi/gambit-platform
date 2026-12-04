# Agent Core

A LangGraph + FastAPI service: it chats with the user, calls the tools of four MCP
servers (infra, CI/CD, code-intel, observability), and **requires explicit human confirmation before any
destructive action** (`terraform_apply` / `terraform_destroy`).

## Graph

```
START -> agent -> route
                   |-- no tool calls ------------------> END
                   |-- read-only tools ----------------> tools -> agent
                   |-- apply / destroy ----------------> human_gate
                                                            |-- "yes" -> tools -> agent
                                                            |-- else  -> agent (action NOT run)
```

`human_gate` calls LangGraph's `interrupt()`; the graph pauses and the API
surfaces a confirmation payload (including the latest `terraform_plan` output).
Destructive tools can only reach the executor through this gate — that is the
Phase 1 safety guarantee.

## Pluggable LLM

The model is built with `init_chat_model(LLM_MODEL, model_provider=LLM_PROVIDER)`.
Defaults: `anthropic` / `claude-sonnet-4-6`. Swap providers via env vars only.

## API

| Method | Path | Body | Returns |
|--------|------|------|---------|
| GET | `/` | — | chat UI (static files in `api/static/`, no build step) |
| GET | `/servers` | — | which MCP servers are reachable |
| GET | `/health` | — | `{"status":"ok"}` |
| GET | `/metrics` | — | Prometheus metrics (`metrics.py`) |
| POST | `/chat` | `{thread_id, message}` | `{"status":"complete","response":...}` **or** `{"status":"awaiting_confirmation","interrupt":{...}}` |
| POST | `/confirm` | `{thread_id, decision}` | resumes the paused graph; same response shapes |

State is keyed by `thread_id` via the graph checkpointer (in-memory for Phase 1,
single process — swap in a persistent checkpointer for multi-worker/production).

Both POST responses also include `steps`: the tools that ran in the turn, each `done`, `declined` or `error`.

## Chat UI

Plain HTML, CSS and ES modules in `api/static/`, with no build step and no third-party requests.
Asset sources and licenses are in [`CREDITS.md`](api/static/CREDITS.md). Test it with
`node --test ui-tests/*.test.mjs` (Node 22+).

## Run

```bash
pip install -r requirements.txt
# needs ANTHROPIC_API_KEY set, and all four MCP servers reachable (URLs in config.py)
uvicorn api.app:app --host 0.0.0.0 --port 8080
```

Usually run via the root `docker-compose.yml` alongside the MCP servers.

## Test

```bash
pip install -r requirements.txt
pytest        # needs no LLM or MCP connection; test_gate.py scripts the model
```

## Example

```bash
curl -s localhost:8080/chat -H 'content-type: application/json' \
  -d '{"thread_id":"demo","message":"Plan and create a dev AKS cluster."}'
# -> agent runs terraform_plan, then asks to apply:
#    {"status":"awaiting_confirmation","thread_id":"demo","interrupt":{...plan...}}

curl -s localhost:8080/confirm -H 'content-type: application/json' \
  -d '{"thread_id":"demo","decision":"yes"}'
```
