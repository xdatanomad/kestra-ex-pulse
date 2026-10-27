"""Pulse: fake wearable platform. Simulates watches syncing workouts and shows what Kestra did with them.

The app never processes data itself: it writes raw uploads to Postgres (landing zone),
pokes a Kestra webhook, and renders whatever Kestra has written back.
"""
import os
import random
import time
from datetime import date, datetime, timedelta, timezone

import httpx
import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

DATABASE_URL = os.environ["DATABASE_URL"]
KESTRA_URL = os.environ.get("KESTRA_URL", "http://kestra:8080")
WEBHOOK_KEY = os.environ.get("KESTRA_WEBHOOK_KEY", "pulse-demo-key")
WEBHOOK = f"{KESTRA_URL}/api/v1/main/executions/webhook/pulse/ingest_sync/{WEBHOOK_KEY}"

app = FastAPI(title="Pulse")
outage = {"until": 0.0}  # profile service chaos switch
ai = {"on": True}         # AI coach switch (off = Kestra uses the rule-based fallback)

SPORT = {  # intensity (fraction of hr_max), speed km/h, cadence steps/min
    "run": (0.82, 10.5, 165),
    "ride": (0.72, 24.0, 0),
    "hiit": (0.86, 0.0, 90),
    "swim": (0.78, 2.2, 0),
    "walk": (0.60, 5.0, 105),
}


def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=True)


def event(cur, kind, message, athlete_id=None):
    cur.execute("INSERT INTO events (kind, message, athlete_id) VALUES (%s,%s,%s)", (kind, message, athlete_id))


# ---------------------------------------------------------------- simulator

def gen_hr(athlete, duration_s, sport, rng):
    """One HR sample every 30s: warm-up ramp, steady state with drift, cool-down."""
    n = max(4, duration_s // 30)
    target = SPORT[sport][0] * athlete["hr_max"] * rng.uniform(0.96, 1.04)
    low = 0.55 * athlete["hr_max"]
    hr, out = low, []
    for i in range(n):
        if i < 6:
            goal = low + (target - low) * i / 6
        elif i >= n - 4:
            goal = 0.62 * athlete["hr_max"]
        else:
            goal = target
        hr += (goal - hr) * 0.35 + rng.uniform(-2.5, 2.5)
        out.append(int(round(min(hr, athlete["hr_max"] - 2))))
    return out


def gen_payload(athlete, mode="normal", rng=None):
    rng = rng or random.Random()
    sport = athlete["sport"]
    dur_s = int(rng.uniform(1500, 3900))
    hr = gen_hr(athlete, dur_s, sport, rng)
    _, speed, cadence = SPORT[sport]
    w = {
        "sport": sport,
        "started_at": (datetime.now(timezone.utc) - timedelta(seconds=dur_s)).isoformat(),
        "duration_s": dur_s,
        "distance_m": int(speed * 1000 * dur_s / 3600 * rng.uniform(0.95, 1.05)),
        "calories": int(dur_s / 60 * (sum(hr) / len(hr) / athlete["hr_max"]) * 14),
        "steps": int(cadence * dur_s / 60) if cadence else 0,
        "hr_interval_s": 30,
        "hr_samples": hr,
    }
    if mode == "glitch":  # valid upload, but the optical sensor misbehaved
        start = rng.randint(8, max(9, len(hr) - 10))
        for i in range(start, start + 4):
            hr[i] = 0
        hr[start + 6] = athlete["hr_max"] + 38
    elif mode == "corrupt":  # truncated / garbled upload
        w["duration_s"] = -300
        w["distance_m"] = None
        w["hr_samples"] = "ERR_0x1F"
    return {"device_id": f"pulse-w3-{athlete['id']:04d}", "athlete_id": athlete["id"], "fw": "3.2.1",
            "uploaded_at": datetime.now(timezone.utc).isoformat(), "workout": w}


def trigger(sync_ids):
    try:
        r = httpx.post(WEBHOOK, json={"sync_ids": sync_ids, "use_ai": ai["on"]}, timeout=10)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Kestra unreachable: {e}")
    if r.status_code >= 300:
        raise HTTPException(502, f"Kestra webhook returned {r.status_code}: {r.text[:200]}")
    return r.json().get("id")


@app.post("/api/sim/sync")
def sim_sync(athlete_id: int | None = None, mode: str = "normal", all: bool = False):
    """Simulate one watch (or all of them) uploading a workout, then notify Kestra."""
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM athletes ORDER BY id")
        athletes = cur.fetchall()
        picked = athletes if all else [a for a in athletes if a["id"] == athlete_id] or [random.choice(athletes)]
        ids = []
        for a in picked:
            payload = gen_payload(a, mode)
            cur.execute("INSERT INTO raw_syncs (athlete_id, payload) VALUES (%s,%s) RETURNING id", (a["id"], Jsonb(payload)))
            ids.append(cur.fetchone()["id"])
            event(cur, "sync", f"{a['name']}'s watch uploaded a {payload['workout']['sport']}" + (" (corrupted file)" if mode == "corrupt" else ""), a["id"])
    execution = trigger(ids)
    return {"sync_ids": ids, "execution_id": execution}


@app.post("/api/sim/summary")
def sim_summary():
    """Run the nightly roll-up on demand (it is also scheduled at 9pm)."""
    try:
        r = httpx.post(WEBHOOK.replace("ingest_sync/" + WEBHOOK_KEY, "daily_summary/pulse-summary-key"), json={}, timeout=10)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Kestra unreachable: {e}")
    if r.status_code >= 300:
        raise HTTPException(502, f"Kestra webhook returned {r.status_code}")
    return {"execution_id": r.json().get("id")}


@app.post("/api/chaos/outage")
def chaos_outage(seconds: int = 20):
    outage["until"] = time.time() + seconds
    return {"outage_seconds": seconds}


@app.post("/api/toggle/ai")
def toggle_ai(on: bool | None = None):
    ai["on"] = (not ai["on"]) if on is None else on
    return {"ai_on": ai["on"]}


@app.get("/api/profile/{athlete_id}")
def profile(athlete_id: int):
    """Athlete profile service used by Kestra for enrichment. Can be knocked offline from the UI."""
    if time.time() < outage["until"]:
        with db() as conn, conn.cursor() as cur:
            event(cur, "retry", "Profile service is down: returned 503", athlete_id)
        raise HTTPException(503, "profile service unavailable")
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, name, age, sport, hr_max, rhr_baseline FROM athletes WHERE id=%s", (athlete_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(404, "unknown athlete")
    return row


# ---------------------------------------------------------------- history seed

def readiness(loads, i):
    """loads: list of daily loads, oldest first. Same formula Kestra uses for new data.
    Only defined once a full 7-day baseline window exists (i >= 9)."""
    if i < 9:
        return None
    acute = sum(loads[max(0, i - 2): i + 1])
    prior = loads[max(0, i - 9): max(0, i - 2)]
    base = sum(prior) / 7
    ratio = acute / max(3 * base, 1)
    return max(0, min(100, round(100 - 30 * ratio)))


def seed_history(cur):
    cur.execute("TRUNCATE workouts, anomalies, daily_stats, coach_notes, events, raw_syncs RESTART IDENTITY")
    cur.execute("SELECT * FROM athletes ORDER BY id")
    today = date.today()
    for a in cur.fetchall():
        rng = random.Random(a["id"] * 7919)
        heavy = a["id"] == 1  # Maya has been stacking hard days: great story for the coach
        loads, rows = [], []
        for d in range(10, 0, -1):
            day = today - timedelta(days=d)
            rest = (d == 5) or (a["id"] == 3 and d == 3) or (a["id"] == 5 and d in (6, 2))
            if rest:
                loads.append(0)
                rows.append((day, None))
                continue
            p = gen_payload(a, rng=rng)["workout"]
            if heavy and d <= 4:
                p["duration_s"] = int(p["duration_s"] * 1.7)
                p["hr_samples"] = [min(a["hr_max"] - 2, h + 8) for h in p["hr_samples"]] + [int(a["hr_max"] * 0.92)] * 14
            hr = p["hr_samples"]
            dur = round(p["duration_s"] / 60, 1)
            avg = round(sum(hr) / len(hr))
            load = round(dur * avg / a["hr_max"], 1)
            loads.append(load)
            rows.append((day, (p, dur, avg, load)))
        for i, (day, w) in enumerate(rows):
            if w:
                p, dur, avg, load = w
                started = datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=17, minutes=rng.randint(0, 40))
                cur.execute(
                    """INSERT INTO workouts (athlete_id, sport, started_at, duration_min, distance_km, avg_hr, max_hr_seen,
                       calories, steps, hr_series, load, quality) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'clean')""",
                    (a["id"], p["sport"], started, dur, round(p["distance_m"] / 1000, 2), avg, max(p["hr_samples"]),
                     p["calories"], p["steps"], Jsonb(p["hr_samples"][::2]), load))
                cur.execute(
                    """INSERT INTO daily_stats (athlete_id, day, workouts, minutes, km, avg_hr, load, readiness)
                       VALUES (%s,%s,1,%s,%s,%s,%s,%s)""",
                    (a["id"], day, dur, round(p["distance_m"] / 1000, 2), avg, load, readiness(loads, i)))
        if heavy:
            cur.execute("INSERT INTO anomalies (athlete_id, kind, detail, created_at) VALUES (%s,'resting_hr_up','Resting HR 58 vs baseline 52 (+6)', now() - interval '1 day')", (a["id"],))


@app.post("/api/reset")
def reset():
    with db() as conn, conn.cursor() as cur:
        seed_history(cur)
        event(cur, "info", "Demo reset: 10 days of history loaded")
    outage["until"] = 0
    return {"ok": True}


# ---------------------------------------------------------------- dashboard state

@app.get("/api/state")
def state():
    with db() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT a.*,
              (SELECT row_to_json(w) FROM (SELECT id, sport, started_at, duration_min, distance_km, avg_hr, max_hr_seen,
                      calories, steps, hr_series, zone_minutes, load, quality FROM workouts WHERE athlete_id=a.id
                      ORDER BY started_at DESC LIMIT 1) w) AS last_workout,
              (SELECT row_to_json(d) FROM (SELECT day, workouts, minutes, km, avg_hr, load, readiness FROM daily_stats
                      WHERE athlete_id=a.id ORDER BY day DESC LIMIT 1) d) AS latest_day,
              (SELECT row_to_json(n) FROM (SELECT note, source, model, created_at FROM coach_notes WHERE athlete_id=a.id
                      ORDER BY created_at DESC LIMIT 1) n) AS coach,
              (SELECT count(*) FROM anomalies WHERE athlete_id=a.id AND created_at > now() - interval '24 hours') AS anomalies_24h,
              (SELECT status FROM raw_syncs WHERE athlete_id=a.id ORDER BY id DESC LIMIT 1) AS last_sync_status,
              (SELECT coalesce(json_agg(x ORDER BY x.day), '[]') FROM (SELECT day, load FROM daily_stats
                      WHERE athlete_id=a.id AND day > current_date - 7) x) AS week
            FROM athletes a ORDER BY a.id""")
        athletes = cur.fetchall()
        cur.execute("SELECT id, ts, athlete_id, kind, message, execution_id FROM events ORDER BY id DESC LIMIT 25")
        events = cur.fetchall()
        cur.execute("SELECT status, count(*) AS n FROM raw_syncs GROUP BY status")
        counts = {r["status"]: r["n"] for r in cur.fetchall()}
    return {"athletes": athletes, "events": events, "counts": counts,
            "outage": max(0, round(outage["until"] - time.time())), "ai_on": ai["on"], "kestra_url": "http://localhost:8080"}


@app.get("/health")
def health():
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) AS n FROM athletes")
        return {"ok": True, "athletes": cur.fetchone()["n"]}


@app.on_event("startup")
def startup():
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) AS n FROM workouts")
        if cur.fetchone()["n"] == 0:
            seed_history(cur)


app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def index():
    return FileResponse("static/index.html")
