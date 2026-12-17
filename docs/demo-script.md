# Run of show: ~22 minutes

**Before you go on:** `make reset`, open two tabs: Pulse (`:8000`) and Kestra (`:8080`, namespace `pulse`). AI coach **ON**.
Run `pulse/infra_check` once. Have Claude open with the MCP tool connected.

| Min | Do | Say / show |
|---|---|---|
| 0-2 | Pulse dashboard, five athletes with history, no coaching notes yet | "You wear a watch. When you finish a run, what happens to the data?" Point at Maya's low readiness ring. |
| 2-7 | Click **Finish a run**. Switch to Kestra: executions list, open `ingest_sync` then the `process_workout` subflow | Webhook trigger, Postgres as the landing zone, the execution graph, task logs, outputs. Back to Pulse: the card flashes, the activity feed fills, the AI coach note appears. |
| 7-11 | Click **Sync all 5 watches** | The new `Loop` fans out 5 uploads at once (`concurrencyLimit: 5`). Show the Gantt view: five subflows in parallel. |
| 11-14 | Click **Sensor glitch**, then **Send corrupted file** | Glitch: the 229 bpm spike and dropout are flagged and repaired. Corrupt: rejected with a precise reason, quarantined, recorded by the `errors:` handler. Nothing silent. |
| 14-16 | Click **Take profile service offline**, then **Finish a run** | Banner shows the outage. In Kestra, watch the retries with exponential backoff; the run recovers on its own. |
| 16-18 | Toggle **AI coach: OFF**, finish a run, then ON again | Same pipeline, rule-based note (amber). "The AI is optional by design: `AllowFailure` plus a fallback." Click **Run daily summary**. |
| 18-23 | In Claude: "How did Maya's week look, and should she rest tomorrow?" then "Who on the team needs a rest day?" | Show the tool call. In Kestra, open the new `athlete_report` execution (label `system.from: mcp`). "One trigger on a normal flow turned it into an agent tool." |

---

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
- Notes all show *Rule-based*: the Claude API call is failing (venue Wi-Fi). Continue and present it as the fallback demo.
- Claude cannot see the tool: restart Claude, re-run `make mcp-config`, or use the Claude Code command from *Claude and MCP*.
- Do not click the same athlete's sync twice within a couple of seconds, or the coach note can quote stale readiness.

---

## If something goes wrong

- Don't sync the *same* athlete twice within a second or two (for example **Sync all 5** immediately followed by one athlete's own button): two runs race and the coach note can quote a slightly stale readiness. Stats stay correct. Wait for the first run to finish.

- Dashboard stuck on "Waiting for Kestra": Kestra is slow or down; check `make status`, then `make reset`.
- AI notes all show "Rule-based": Claude API unreachable (conference Wi-Fi). Carry on: that is the fallback demo. Say so.
- Claude cannot see the tool: re-check `mcp/claude_desktop_config.json`, restart Claude; as a backup run `claude -p` with the Claude Code command.
- Worst case: show the recorded clip of the MCP segment (record one during rehearsal).

