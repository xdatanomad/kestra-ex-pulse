-- DEMO ONLY: a read-only example query stored in the `pulse` namespace.
-- Not used by any Pulse flow. Data-quality flags raised by the watches in the last 7 days.
SELECT a.name,
       n.kind,
       count(*)          AS flags,
       max(n.created_at) AS latest
FROM anomalies n
JOIN athletes a ON a.id = n.athlete_id
WHERE n.created_at > now() - interval '7 days'
GROUP BY a.name, n.kind
ORDER BY flags DESC, a.name;
