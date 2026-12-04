-- Q01
SELECT DISTINCT e.unit_id FROM scope e
LEFT JOIN ledger l USING (order_id, source_seq)
WHERE l.order_id IS NULL OR l.amount_vnd IS DISTINCT FROM e.amount_vnd
-- Q02
SELECT DISTINCT e.unit_id FROM scope e
LEFT JOIN status_snapshot s USING (order_id, cutoff_utc)
WHERE s.order_id IS NULL OR s.status IS DISTINCT FROM e.status
-- Q03
SELECT unit_id FROM scope
WHERE customer_id IS NULL OR regexp_matches(customer_id, '^\s*$')
-- Q04
SELECT unit_id FROM scope
WHERE amount_is_integer IS NOT TRUE
   OR amount_vnd IS NULL OR amount_vnd < 0
   OR status IS NULL OR status NOT IN ('pending', 'paid', 'cancelled', 'refunded')
-- Q05
SELECT unit_id FROM scope
GROUP BY order_id, source_seq, unit_id
HAVING count(*) > 1
-- Q06
SELECT unit_id FROM scope
WHERE epoch(ingest_ts - event_at) < 0 OR epoch(ingest_ts - event_at) > 300
