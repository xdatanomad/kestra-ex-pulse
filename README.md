# Pulse: a Kestra 2.0 demo

A fictional fitness-watch platform. Watches upload workouts, Kestra turns raw data into insight, a live
dashboard shows the result, and at the end Claude queries the same data through a Kestra-published MCP tool.

**Audience:** developers and data engineers, mixed Kestra experience. **Length:** 20-25 min, presenter-driven.
**Needs:** Docker, Python 3, a Kestra 2.0 EE license, a Gemini API key (the AI coach falls back to rules without it).
**Version:** Kestra EE `v2.0.7` (pinned in `kestra/.env`).

## The story

> You wear a watch. When you finish a run, what happens to the data?

```
 watch upload                    Postgres (landing)            Kestra 2.0
 [Pulse app] --- raw JSON ---->  raw_syncs  <----------------  webhook trigger
     |                                                          Loop (5 in parallel)
     |  live dashboard (polls)                                    -> process_workout (subflow)
     +<------- workouts, stats, anomalies, coach notes <---------   enrich (HTTP, retries)
                                                                   clean + score (Python in Docker)
   Claude --- MCP tool call ---> Kestra MCP server (default)       store, readiness, AI coach
                                  -> athlete_report flow
```

## Run it

```bash
cp kestra/.env.example kestra/.env   # fill in license, passwords, Gemini key (never committed)
make up                              # Kestra 2.0 + Postgres + demo services, deploys flows, loads history
make check                           # preflight (also: flow pulse/infra_check in the Kestra UI)
```

| What | Where |
|---|---|
| Dashboard / control panel | http://localhost:8000 |
| Kestra UI | http://localhost:8080 (credentials in `kestra/.env`) |
| Demo database | `localhost:5433` (`pulse` / `pulse`) |

Day of the demo: `make reset` returns everything to the starting state in 2 seconds.

## Flows (namespace `pulse`)

| Flow | Kestra features it shows |
|---|---|
| `ingest_sync` | **Webhook trigger**, **`Loop`** (2.0's replacement for `ForEach`) with `concurrencyLimit`, **Subflow** |
| `process_workout` | JDBC queries, HTTP with **exponential retry**, **Python in a Docker task runner**, `If`, `errors:` handler, `Fail` |
| `coach_note` | **AI `ChatCompletion` (Gemini)** with `AllowFailure` and a rule-based fallback, **secrets** |
| `daily_summary` | **Schedule trigger** + on-demand webhook |
| `athlete_report` | **`McpToolTrigger`**: published as an MCP tool on the default MCP server |
| `infra_check` | Preflight: DB, app, Docker runner |

Landing zone is Postgres (`raw_syncs`); curated tables are `workouts`, `daily_stats`, `anomalies`, `coach_notes`.
Readiness = `100 - 30 x (last 3 days load / (3 x avg daily load of the prior week))`, clamped to 0-100.

## Claude and MCP

```bash
make mcp-config   # writes mcp/claude_desktop_config.json (gitignored, contains credentials)
```

- **Claude Code** (verified): `claude mcp add --transport http pulse-kestra http://localhost:8080/api/v1/main/mcp/default --header "Authorization: Basic ..."`
- **Claude Desktop** (config generated, *not yet verified on this machine*): merge the generated file into
  `~/Library/Application Support/Claude/claude_desktop_config.json` and restart. It uses the `mcp-remote` bridge.

Try: *"How did Maya's week look, and should she rest tomorrow?"* and *"Who on the team needs a rest day?"*

## Kestra 2.0 gotchas hit while building this

- `ForEach` is now `io.kestra.plugin.core.flow.Loop` (current item: `{{ item.value }}`).
- No flow-level `pluginDefaults`: use flow `variables` (`{{ vars.x }}`) instead.
- Input type is `BOOL`, not `BOOLEAN`. An input with a `default` must be `required`.
- `Fail` uses `errorMessage`. `Subflow` has `transmitFailed`.
- Kestra's JDBC named parameters (`:name`) clash with Postgres `::` casts: use `CAST(x AS type)` in those queries.
- Flows listed on the MCP server must declare a unique `toolName`; the tool's schema comes from the flow `inputs`/`outputs`.

## Layout

```
app/        Pulse simulator + dashboard (FastAPI, one HTML page, no external assets)
db/         Postgres schema + athletes seed
flows/      Kestra flows (deployed by scripts/kapi.py)
kestra/     Self-contained Kestra 2.0 EE compose (secrets in .env, gitignored)
scripts/    kapi.py (deploy/run/secret), bootstrap.sh, make_mcp_config.py
docs/       demo-script.md (minute-by-minute run of show)
```
