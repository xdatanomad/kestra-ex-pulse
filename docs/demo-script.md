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

## If something goes wrong

- Don't sync the *same* athlete twice within a second or two (for example **Sync all 5** immediately followed by one athlete's own button): two runs race and the coach note can quote a slightly stale readiness. Stats stay correct. Wait for the first run to finish.

- Dashboard stuck on "Waiting for Kestra": Kestra is slow or down; check `make status`, then `make reset`.
- AI notes all show "Rule-based": Gemini unreachable (conference Wi-Fi). Carry on: that is the fallback demo. Say so.
- Claude cannot see the tool: re-check `mcp/claude_desktop_config.json`, restart Claude; as a backup run `claude -p` with the Claude Code command.
- Worst case: show the recorded clip of the MCP segment (record one during rehearsal).

---

For the click-by-click walkthrough (what to show and what to click at each step), see
[Run the demo, step by step](../README.md#run-the-demo-step-by-step) in the README.
