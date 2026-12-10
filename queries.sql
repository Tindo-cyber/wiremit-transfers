-- Reporting queries for the transfers service.
-- Run with:  docker compose exec db psql -U wiremit -d wiremit -f /queries.sql


-- (a) PENDING transfers older than 1 hour, with customer and recipient names.
--     Oldest first, because those are the most urgent to investigate.
--     Uses the partial index transfers_pending_created_idx.
SELECT
    t.id                           AS transfer_id,
    c.full_name                    AS customer_name,
    r.full_name                    AS recipient_name,
    t.amount,
    t.fee,
    t.total,
    t.created_at,
    date_trunc('minute', now() - t.created_at) AS pending_for
FROM transfers  t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < now() - interval '1 hour'
ORDER BY t.created_at ASC;


-- (b) Total amount and total fees per customer for this month, highest first.
--     Assumptions (see README):
--       * Only PAID transfers count. FAILED and CANCELLED moved no money and
--         earned no fee; PENDING may still fail.
--       * "This month" is the calendar month in Harare time (Africa/Harare),
--         not UTC, so a transfer at 01:00 on the 1st Harare time is counted
--         in the new month.
--       * "Highest first" means ordered by total amount sent.
SELECT
    c.id               AS customer_id,
    c.full_name        AS customer_name,
    COUNT(*)           AS paid_transfers,
    SUM(t.amount)      AS total_amount,
    SUM(t.fee)         AS total_fees
FROM transfers t
JOIN customers c ON c.id = t.customer_id
WHERE t.status = 'PAID'
  AND t.created_at >= date_trunc('month', now() AT TIME ZONE 'Africa/Harare') AT TIME ZONE 'Africa/Harare'
  AND t.created_at <  (date_trunc('month', now() AT TIME ZONE 'Africa/Harare') + interval '1 month') AT TIME ZONE 'Africa/Harare'
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC, c.id;


-- (c) Customers who have never sent a transfer (of any status).
--     NOT EXISTS is safe with NULLs and stops at the first match.
SELECT
    c.id,
    c.full_name,
    c.email,
    c.created_at
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM transfers t WHERE t.customer_id = c.id
)
ORDER BY c.id;
