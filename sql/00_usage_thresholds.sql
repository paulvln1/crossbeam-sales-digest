-- Thresholds for the three usage alerts (rule 5). Change them here only.
-- These are our assumptions: Crossbeam has no official low-usage definition.

SELECT
    14 AS stopped_min_days,       -- no login for at least this many days
    50 AS decline_min_percent,    -- monthly active users fell by at least this %
    2 AS decline_min_users,       -- and by at least this many users
    60 AS never_started_min_days  -- org age before a "never started" alert
