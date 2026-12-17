# Pulse: a Kestra 2.0 demo

A fictional fitness-watch platform. Watches upload workouts, Kestra turns raw data into insight, a live
dashboard shows the result, and at the end Claude queries the same data through a Kestra-published MCP tool.

**Audience:** developers and data engineers, mixed Kestra experience. **Length:** 20-25 min, presenter-driven.
**Needs:** Docker, Python 3, a Kestra 2.0 EE license, an Anthropic API key (the AI coach falls back to rules without it).
**Version:** Kestra EE `v2.0.15` (pinned in `kestra/.env`).

## The story

> You wear a watch. When you finish a run, what happens to the data?

### The pieces

Four moving parts. Kestra sits in the middle of everything.

```mermaid
flowchart LR
    W["Pulse app<br/>fake watches + live dashboard"]
    K["Kestra 2.0<br/>the orchestrator"]
    D[("Postgres<br/>the data, read by the dashboard")]
    G(["Claude API<br/>writes coach notes"])
    C(["Claude<br/>asks questions"])

    W -->|"workout uploads"| K
    K -->|"clean data, stats, notes"| D
    K -->|"prompt"| G
    C -->|"calls an MCP tool"| K
```

### What happens to one workout

From the watch to the dashboard, including what happens when the data is bad.

```mermaid
flowchart TB
    U["Watch upload lands in Postgres (raw_syncs)<br/>and a webhook starts ingest_sync"]
    P["Loop: one process_workout run<br/>per upload, up to 5 in parallel"]
    E["Enrich from the profile service<br/>retries if it is down"]
    S["Validate, repair, score<br/>Python in Docker"]
    V{"Valid upload?"}
    ST["Store workout, stats<br/>and readiness"]
    C["AI coach note<br/>(rule-based fallback)"]
    X["Reject and quarantine<br/>errors: handler records why"]
    D["Dashboard updates"]

    U --> P --> E --> S --> V
    V -->|yes| ST --> C --> D
    V -->|no| X --> D
```

### What you will see in the demo

Six acts, about 22 minutes. Each one adds a Kestra capability to the same pipeline.

```mermaid
flowchart LR
    A1["Act 1<br/>One workout<br/>watch to dashboard"] --> A2["Act 2<br/>Fan out<br/>5 uploads in parallel"]
    A2 --> A3["Act 3<br/>Bad data<br/>flag, repair, reject"]
    A3 --> A4["Act 4<br/>Dependency down<br/>retry and recover"]
    A4 --> A5["Act 5<br/>AI is optional<br/>fallback note"]
    A5 --> A6["Act 6<br/>Claude calls<br/>a Kestra flow"]
```

### Detailed architecture (reference)

The full picture, for questions and the deep dive.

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

    GEM(["Claude API"])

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
cp kestra/.env.example kestra/.env   # fill in license, passwords, Anthropic key (never committed)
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
| `coach_note` | **AI `ChatCompletion` (Claude)** with `AllowFailure` and a rule-based fallback, **secrets** |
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

## Layout

```
app/        Pulse simulator + dashboard (FastAPI, one HTML page, no external assets)
db/         Postgres schema + athletes seed
flows/      Kestra flows (deployed by scripts/kapi.py)
kestra/     Self-contained Kestra 2.0 EE compose (secrets in .env, gitignored)
scripts/    kapi.py (deploy/run/secret), bootstrap.sh, make_mcp_config.py
docs/       demo-script.md (minute-by-minute run of show)
```
