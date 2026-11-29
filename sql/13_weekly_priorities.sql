-- Rule 7: put each customer in part 1, part 2 or neither, then rank each part.
-- One row per active subscription, so nobody disappears.
-- Part 1 = real risks:
--   renewal alert AND another problem (usage, contacts or conflicting data),
--   OR usage has stopped, OR there is no active contact.
-- Part 2 = any other alert, a setup problem (rule 8), or more seats needed
--   than bought. A setup problem alone never puts a customer in part 1.
-- Part 0 = no alert. This does not prove all is well: check has_unknown_data.
-- Each account owner has their own ranking.
-- Order in each part: renewals in 30 days or less (and overdue ones) first,
--   closest or most overdue first. Then highest ARR first.
-- Needs: customer_overview (12).

WITH flags AS (
    SELECT
        billing_customer_id,
        billing_customer_name,
        owner,
        arr_usd,
        renewal_date,
        days_to_renewal,
        -- If the CRM date is also in the window and is sooner, use it to rank.
        -- The date shown to Sam does not change.
        CASE
            WHEN renewal_alert = 0 THEN NULL
            WHEN date_to_confirm = 1 AND days_to_crm_date BETWEEN 0 AND 90
                 AND days_to_crm_date < days_to_renewal THEN days_to_crm_date
            ELSE days_to_renewal
        END AS ranking_days,
        renewal_alert AS reason_renewal,
        CASE WHEN date_to_confirm = 1 OR renewal_status = 'overdue'
             THEN 1 ELSE 0 END AS reason_renewal_date,
        CASE WHEN crm_values_check = 'differ' THEN 1 ELSE 0 END AS reason_crm_values,
        COALESCE(never_started_alert, 0) AS reason_never_started,
        COALESCE(declining_alert, 0) AS reason_declining,
        COALESCE(stopped_alert, 0) AS reason_stopped,
        CASE WHEN coverage_status = 'below_minimum' THEN 1 ELSE 0 END AS reason_contacts,
        CASE WHEN active_contacts = 0 THEN 1 ELSE 0 END AS reason_no_contact,
        CASE WHEN seat_status = 'over' THEN 1 ELSE 0 END AS reason_seats,
        COALESCE(no_data_source_alert, 0) AS reason_no_data_source,
        COALESCE(no_org_alert, 0) AS reason_no_org,
        CASE
            WHEN usage_status = 'unknown' OR usage_check IS NOT NULL
                 OR seat_status NOT IN ('over', 'within')
                 OR coverage_status = 'unknown' OR renewal_status = 'unknown'
                 OR crm_values_check = 'unknown'
                 OR no_data_source_alert IS NULL OR no_org_alert IS NULL
                THEN 1
            ELSE 0
        END AS has_unknown_data
    FROM customer_overview
),

parts AS (
    SELECT
        flags.*,
        CASE WHEN ranking_days <= 30 THEN 1 ELSE 0 END AS is_urgent_renewal,
        CASE
            WHEN reason_renewal = 1
                 AND (reason_renewal_date = 1 OR reason_crm_values = 1
                      OR reason_never_started = 1 OR reason_declining = 1
                      OR reason_stopped = 1 OR reason_contacts = 1)
                THEN 1
            WHEN reason_stopped = 1 OR reason_no_contact = 1 THEN 1
            WHEN reason_renewal = 1 OR reason_crm_values = 1
                 OR reason_never_started = 1 OR reason_declining = 1
                 OR reason_contacts = 1 OR reason_seats = 1
                 OR reason_no_data_source = 1 OR reason_no_org = 1
                THEN 2
            ELSE 0
        END AS priority_part
    FROM flags
)

SELECT
    priority_part,
    ROW_NUMBER() OVER (
        PARTITION BY owner, priority_part
        ORDER BY
            is_urgent_renewal DESC,
            CASE WHEN is_urgent_renewal = 1 THEN ranking_days ELSE 0 END,
            COALESCE(arr_usd, 0) DESC,
            billing_customer_id
    ) AS priority_rank,
    billing_customer_id,
    billing_customer_name,
    owner,
    arr_usd,
    renewal_date,
    days_to_renewal,
    ranking_days,
    is_urgent_renewal,
    reason_renewal,
    reason_renewal_date,
    reason_crm_values,
    reason_never_started,
    reason_declining,
    reason_stopped,
    reason_contacts,
    reason_no_contact,
    reason_seats,
    reason_no_data_source,
    reason_no_org,
    has_unknown_data
FROM parts
ORDER BY owner, priority_part, priority_rank;
