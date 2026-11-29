-- Rule 8: spot customers whose Crossbeam setup may be blocked.
-- One row per active subscription, even when the org is unknown.
-- Alerts: 1 = yes, 0 = no, NULL = unknown. Unknown is never treated as 0.
-- No data source: at least 1 partner is connected, but no data source is,
--   and the org is old enough. If a customer says it is connected, ask Support.
-- No linked org: the contract started long enough ago, but we found no org.
--   The org may exist without a link: RevOps must check.
-- The contract start date comes from the CRM and may be out of date.
-- Needs: setup_thresholds (00), link_subscription_to_account (01),
--   link_subscription_to_org (02), run_settings (one row: snapshot_date).

WITH joined AS (
    SELECT
        l.billing_customer_id,
        l.billing_customer_name,
        o.org_id,
        o.link_status AS org_link_status,
        w.partners_connected,
        w.data_source_connected,
        DATEDIFF('day', w.created_at, s.snapshot_date) AS org_age_days,
        -- With a shared account, we do not know whose contract date it is.
        CASE WHEN l.is_shared_account = 1 THEN NULL
             ELSE a.contract_start END AS contract_start,
        s.snapshot_date,
        t.no_source_min_org_days,
        t.no_org_min_contract_days
    FROM link_subscription_to_account l
    JOIN link_subscription_to_org o ON o.billing_customer_id = l.billing_customer_id
    CROSS JOIN run_settings s
    CROSS JOIN setup_thresholds t
    LEFT JOIN crm_accounts a ON a.account_id = l.account_id
    LEFT JOIN crossbeam_workspaces w ON w.org_id = o.org_id
),

aged AS (
    SELECT
        joined.*,
        DATEDIFF('day', contract_start, snapshot_date) AS contract_age_days
    FROM joined
),

alerts AS (
    SELECT
        aged.*,
        CASE
            WHEN org_id IS NULL THEN NULL
            -- Any of these is enough to rule out the alert.
            WHEN data_source_connected = TRUE THEN 0
            WHEN partners_connected = 0 THEN 0
            WHEN org_age_days < no_source_min_org_days THEN 0
            WHEN data_source_connected IS NULL OR partners_connected IS NULL
                 OR org_age_days IS NULL THEN NULL
            ELSE 1
        END AS no_data_source_alert,
        CASE
            WHEN org_id IS NOT NULL THEN 0
            WHEN contract_age_days IS NULL THEN NULL
            WHEN contract_age_days >= no_org_min_contract_days THEN 1
            ELSE 0
        END AS no_org_alert
    FROM aged
)

SELECT
    billing_customer_id,
    billing_customer_name,
    org_id,
    org_link_status,
    org_age_days,
    partners_connected,
    data_source_connected,
    contract_start,
    contract_age_days,
    no_data_source_alert,
    no_org_alert,
    CASE
        WHEN no_data_source_alert = 1 OR no_org_alert = 1 THEN 'alert'
        WHEN no_data_source_alert IS NULL OR no_org_alert IS NULL THEN 'unknown'
        ELSE 'no_alert'
    END AS setup_status
FROM alerts
ORDER BY billing_customer_id;
