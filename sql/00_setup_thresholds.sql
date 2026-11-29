-- Thresholds for the two setup alerts (rule 8). Change them here only.
-- These are our assumptions: Crossbeam has no official rule for this.

SELECT
    60 AS no_source_min_org_days,   -- org age before a "no data source" alert
    30 AS no_org_min_contract_days  -- days since contract start before a "no org" alert
