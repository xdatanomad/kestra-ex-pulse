# Pulse: a Kestra 2.0 demo

A fictional fitness-watch platform. Watches upload workouts, Kestra turns raw data into insight, a live
dashboard shows the result, and at the end Claude queries the same data through a Kestra-published MCP tool.

**Audience:** developers and data engineers, mixed Kestra experience. **Length:** 20-25 min, presenter-driven.
**Needs:** Docker, Python 3, a Kestra 2.0 EE license, a Gemini API key (the AI coach falls back to rules without it).
**Version:** Kestra EE `v2.0-latest` (pinned in `kestra/.env`).

## The story

> You wear a watch. When you finish a run, what happens to the data?

```mermaid
flowchart TB
    CL(["Claude"])

    subgraph APP["Pulse app (FastAPI, :8000)"]
        UI["Dashboard and control panel"]
        SIM["Watch simulator"]
        PROF["Profile service<br/>(can be taken offline)"]
    end

    subgraph K["Kestra 2.0 EE (:8080)"]
        ING["ingest_sync<br/>Webhook trigger + Loop"]
        PW["process_workout<br/>one subflow per upload"]
        PY["Python in Docker<br/>validate, repair, score"]
        COACH["coach_note<br/>AI with rule-based fallback"]
        SUM["daily_summary<br/>schedule + webhook"]
        MCP["athlete_report<br/>McpToolTrigger = MCP tool"]
    end

    GEM(["Gemini"])

    subgraph PG["Demo Postgres (:5433)"]
        RAW[("raw_syncs<br/>landing zone")]
        CUR[("workouts, daily_stats, anomalies,<br/>coach_notes, events")]
    end

    UI -->|buttons| SIM
    SIM -->|"(1) raw upload"| RAW
    SIM -->|"(2) webhook"| ING
    ING -->|"Loop, up to 5 in parallel"| PW
    PW -->|read upload| RAW
    PW -->|"enrich, exponential retry"| PROF
    PW --> PY
    PW -->|"store, readiness"| CUR
    PW --> COACH
    COACH -->|prompt| GEM
    COACH -->|note| CUR
    SUM -->|roll-up| CUR
    CL -->|"MCP tool call"| MCP
    MCP -->|"7-day report"| CUR
    CUR -.->|"polled every 1.5s"| UI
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

## Run the demo, step by step

About 22 minutes. The timing table and recovery tips live in [docs/demo-script.md](docs/demo-script.md); this is the click-by-click version.

### Before you go on stage

1. `make status`: four containers up (`pulse-app`, `pulse-db`, `pulse-kestra-kestra-1`, `pulse-kestra-postgres-1`). If not, `make up`.
2. `make reset`: restores the starting state (10 days of history, AI coach ON, no coaching notes yet).
3. `make check`: the preflight must end in `SUCCESS`.
4. Open two browser tabs side by side: **Pulse** at http://localhost:8000 and **Kestra** at http://localhost:8080, namespace `pulse`, Executions tab.
5. Have Claude open with the Kestra MCP tool connected (see *Claude and MCP* above) and the question ready.

### 1. Set the scene (2 min)

- **Show:** the Pulse tab. Five athletes, each with a week of training and a readiness ring. Point at **Maya Chen**: low readiness after a heavy week.
- **Say:** "You wear a watch. When you finish a run, what happens to the data?" None of the cards have a coaching note yet.

### 2. One workout, end to end (5 min)

- **Click:** **Finish a run** in Pulse.
- **Show in Pulse:** a card flashes, its chip goes *Waiting for Kestra* then *Processed*, the activity feed fills, and an AI coach note appears.
- **Switch to Kestra** (Executions): open `ingest_sync`, then its `process_workout` subflow. Walk the graph: load upload, enrich from the profile service, clean and score (Python in a Docker container), store, update stats, `coach`.
- **Point out:** the Webhook trigger, Postgres as the landing zone (`raw_syncs`), task logs and outputs.

### 3. Fan out (4 min)

- **Click:** **Sync all 5 watches**.
- **Show in Kestra:** open the new `ingest_sync` execution and its **Gantt** view: the `Loop` runs five `process_workout` subflows at once (`concurrencyLimit: 5`). Mention `Loop` is 2.0's replacement for `ForEach`.
- **Show in Pulse:** all five cards update and the counters move.

### 4. Bad data (3 min)

- **Click:** **Sensor glitch**. Show the *data-quality flag* badge and the feed entries: a 229 bpm spike and a signal dropout, flagged and repaired. The workout is kept, marked *flagged*.
- **Click:** **Send corrupted file**. The upload is *Rejected*, with the exact reason in the feed, quarantined in `raw_syncs`. In Kestra, the execution is red and the `errors:` handler ran. "Nothing fails silently."

### 5. A dependency goes down (2 min)

- **Click:** **Take profile service offline (20s)**, then immediately **Finish a run**.
- **Show:** the orange banner in Pulse, and in Kestra the `athlete_profile` task retrying with exponential backoff. When the service returns, the run completes on its own. Click **Reset demo** if you need a clean slate before the next step.

### 6. AI is optional by design (2 min)

- **Click:** **AI coach: ON** to switch it **OFF**, then **Finish a run**. The new note is amber, labelled *Rule-based coach (fallback)*.
- **Say:** "The AI call sits in `AllowFailure` with a rule-based fallback, so the pipeline never blocks on a model." Switch AI back **ON**.
- **Click:** **Run daily summary**: a roll-up line appears in the feed (the flow is also scheduled nightly).

### 7. Claude calls the workflow (5 min)

- **Show in Kestra:** open the `athlete_report` flow, and the `McpToolTrigger` at the bottom. "One trigger turned a normal flow into an agent tool."
- **In Claude, ask:** *"How did Maya's week look, and should she rest tomorrow?"* Show the tool call it makes.
- **Then ask:** *"Who on the team needs a rest day?"* (leave the name empty: the whole team comes back).
- **Back in Kestra:** open the latest `athlete_report` execution and show the label `system.from: mcp`.

### Wrap up

Tie it together: event trigger, parallel fan-out, retries, error handling, optional AI, and an MCP tool, all declared in YAML on one platform. Offer to share the repo.

### If something goes wrong

- Dashboard stuck on *Waiting for Kestra*: check `make status`, then `make reset`.
- Notes all show *Rule-based*: the Gemini call is failing (venue Wi-Fi). Continue and present it as the fallback demo.
- Claude cannot see the tool: restart Claude, re-run `make mcp-config`, or use the Claude Code command from *Claude and MCP*.
- Do not click the same athlete's sync twice within a couple of seconds, or the coach note can quote stale readiness.
