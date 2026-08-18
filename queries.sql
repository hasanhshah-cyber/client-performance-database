-- queries.sql
-- Analytical queries for the Client Performance Database.
-- Run against data/client_performance.db, e.g.:
--   sqlite3 data/client_performance.db < queries.sql

-- ---------------------------------------------------------------------------
-- 1. Cost-per-lead by client
--    Total ad spend attributed to leads, divided by lead count, per client.
-- ---------------------------------------------------------------------------
SELECT
    c.name                              AS client_name,
    COUNT(l.id)                         AS total_leads,
    ROUND(SUM(l.cost), 2)               AS total_spend,
    ROUND(SUM(l.cost) * 1.0 / COUNT(l.id), 2) AS cost_per_lead
FROM clients c
JOIN campaigns camp ON camp.client_id = c.id
JOIN leads l ON l.campaign_id = camp.id
GROUP BY c.id
ORDER BY cost_per_lead ASC;


-- ---------------------------------------------------------------------------
-- 2. Conversion rate by platform
--    Of all leads generated on each ad platform, what share converted?
-- ---------------------------------------------------------------------------
SELECT
    camp.platform,
    COUNT(l.id)                                        AS total_leads,
    SUM(l.converted)                                    AS converted_leads,
    ROUND(SUM(l.converted) * 100.0 / COUNT(l.id), 1)    AS conversion_rate_pct
FROM campaigns camp
JOIN leads l ON l.campaign_id = camp.id
GROUP BY camp.platform
ORDER BY conversion_rate_pct DESC;


-- ---------------------------------------------------------------------------
-- 3. Monthly lead volume trend
--    Total leads generated per calendar month, across all clients.
-- ---------------------------------------------------------------------------
SELECT
    strftime('%Y-%m', l.date)   AS month,
    COUNT(*)                    AS lead_count,
    SUM(l.converted)            AS converted_count
FROM leads l
GROUP BY month
ORDER BY month ASC;


-- ---------------------------------------------------------------------------
-- 4. Top-performing campaigns (by conversion rate, min 5 leads)
--    Surfaces which specific campaigns are converting best, not just clients.
-- ---------------------------------------------------------------------------
SELECT
    c.name                                              AS client_name,
    camp.platform,
    camp.start_date,
    COUNT(l.id)                                         AS total_leads,
    SUM(l.converted)                                     AS converted_leads,
    ROUND(SUM(l.converted) * 100.0 / COUNT(l.id), 1)     AS conversion_rate_pct,
    ROUND(SUM(l.cost) * 1.0 / COUNT(l.id), 2)            AS cost_per_lead
FROM campaigns camp
JOIN clients c ON c.id = camp.client_id
JOIN leads l ON l.campaign_id = camp.id
GROUP BY camp.id
HAVING COUNT(l.id) >= 5
ORDER BY conversion_rate_pct DESC, cost_per_lead ASC
LIMIT 10;


-- ---------------------------------------------------------------------------
-- 5. Appointment show-rate by client
--    Of booked appointments, what share were actually completed vs. no-show
--    or cancelled? A low show-rate signals a booking/qualification problem
--    downstream of otherwise-good lead gen.
-- ---------------------------------------------------------------------------
SELECT
    c.name                                                     AS client_name,
    COUNT(a.id)                                                AS total_appointments,
    SUM(CASE WHEN a.status = 'completed' THEN 1 ELSE 0 END)    AS completed,
    SUM(CASE WHEN a.status = 'no_show'   THEN 1 ELSE 0 END)    AS no_shows,
    ROUND(
        SUM(CASE WHEN a.status = 'completed' THEN 1 ELSE 0 END) * 100.0
        / NULLIF(COUNT(a.id), 0), 1
    )                                                            AS show_rate_pct
FROM clients c
JOIN campaigns camp ON camp.client_id = c.id
JOIN leads l ON l.campaign_id = camp.id
JOIN appointments a ON a.lead_id = l.id
GROUP BY c.id
ORDER BY show_rate_pct DESC;


-- ---------------------------------------------------------------------------
-- 6. VIEW: campaign_performance
--    A reusable rollup of every campaign's core performance metrics, so
--    downstream queries/tools (including analysis.py) can select from it
--    directly instead of re-writing the same joins each time.
-- ---------------------------------------------------------------------------
DROP VIEW IF EXISTS campaign_performance;

CREATE VIEW campaign_performance AS
SELECT
    camp.id                                             AS campaign_id,
    c.id                                                 AS client_id,
    c.name                                               AS client_name,
    c.industry                                           AS industry,
    camp.platform                                        AS platform,
    camp.start_date                                      AS campaign_start,
    camp.budget                                          AS budget,
    COUNT(l.id)                                          AS total_leads,
    SUM(l.converted)                                      AS converted_leads,
    ROUND(SUM(l.converted) * 100.0 / NULLIF(COUNT(l.id), 0), 1)   AS conversion_rate_pct,
    ROUND(SUM(l.cost), 2)                                 AS total_spend,
    ROUND(SUM(l.cost) * 1.0 / NULLIF(COUNT(l.id), 0), 2)  AS cost_per_lead
FROM campaigns camp
JOIN clients c ON c.id = camp.client_id
LEFT JOIN leads l ON l.campaign_id = camp.id
GROUP BY camp.id;

-- Example use of the view:
-- SELECT * FROM campaign_performance ORDER BY conversion_rate_pct DESC;
