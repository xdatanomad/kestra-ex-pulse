-- DEMO ONLY: a read-only example query stored in the `pulse` namespace.
-- Not used by any Pulse flow. Training load per athlete for the last 7 days.
SELECT a.name,
       d.day,
       d.workouts,
       d.minutes,
       d.km,
       d.load,
       d.readiness
FROM daily_stats d
JOIN athletes a ON a.id = d.athlete_id
WHERE d.day > current_date - 7
ORDER BY a.name, d.day;
