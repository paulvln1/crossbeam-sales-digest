-- Rule 4: choose the renewal date and check the renewal window.
-- One row per active subscription, even when no date is known.
-- Billing comes first, but this is an assumption: current_period_end is the
-- end of a billing period, and may not be the end of the contract.
-- The CRM date is a check, or a provisional fallback.
-- Renewal window = 0 to 90 days before the date, both included.
-- Needs: link_subscription_to_account (01), and run_settings: one row with
-- snapshot_date. It is an input of each run, never today's real date.

WITH dates AS (
    SELECT
        l.billing_customer_id,
        l.billing_customer_name,
        l.account_id,
        l.link_status AS account_link_status,
        l.is_shared_account,
        b.current_period_end AS billing_date,
        a.renewal_date AS crm_date,
        COALESCE(b.current_period_end, a.renewal_date) AS renewal_date,
        s.snapshot_date
    FROM link_subscription_to_account l
    JOIN billing_subscriptions b ON b.billing_customer_id = l.billing_customer_id
    LEFT JOIN crm_accounts a ON a.account_id = l.account_id
    CROSS JOIN run_settings s
),

compared AS (
    SELECT
        dates.*,
        CASE
            WHEN billing_date IS NULL AND crm_date IS NULL THEN 'unknown'
            WHEN billing_date IS NULL THEN 'crm_only'
            WHEN crm_date IS NULL THEN 'billing_only'
            WHEN billing_date = crm_date THEN 'match'
            ELSE 'differ'
        END AS date_check,
        DATEDIFF('day', snapshot_date, renewal_date) AS days_to_renewal,
        DATEDIFF('day', snapshot_date, crm_date) AS days_to_crm_date
    FROM dates
),

flagged AS (
    SELECT
        compared.*,
        -- Position of the date we use. A past date is kept and flagged.
        CASE
            WHEN days_to_renewal IS NULL THEN 'unknown'
            WHEN days_to_renewal < 0 THEN 'overdue'
            WHEN days_to_renewal <= 90 THEN 'in_window'
            ELSE 'outside'
        END AS renewal_status,
        -- The dates differ and at least one is in the window.
        CASE
            WHEN date_check = 'differ'
                 AND (days_to_renewal BETWEEN 0 AND 90
                      OR days_to_crm_date BETWEEN 0 AND 90)
                THEN 1
            ELSE 0
        END AS date_to_confirm
    FROM compared
)

SELECT
    billing_customer_id,
    billing_customer_name,
    account_id,
    account_link_status,
    billing_date,
    crm_date,
    renewal_date,
    date_check,
    -- Provisional = the date comes only from the CRM.
    CASE WHEN date_check = 'crm_only' THEN 1 ELSE 0 END AS is_provisional_date,
    days_to_renewal,
    days_to_crm_date,
    renewal_status,
    date_to_confirm,
    -- 1 = show a renewal alert. This alone does not make the account a priority.
    CASE
        WHEN renewal_status IN ('in_window', 'overdue') OR date_to_confirm = 1
            THEN 1
        ELSE 0
    END AS renewal_alert,
    -- For information only: the window itself stays at 90 days.
    CASE WHEN days_to_renewal BETWEEN 91 AND 97 THEN 1 ELSE 0 END
        AS enters_window_within_7_days,
    CASE
        WHEN date_check = 'unknown' THEN 'No renewal date'
        WHEN date_check = 'differ' AND renewal_status = 'overdue'
            THEN 'Billing date has passed and CRM date differs'
        WHEN renewal_status = 'overdue'
            THEN 'Renewal date has passed but subscription is active'
        WHEN date_check = 'differ' THEN 'Billing and CRM dates differ'
        WHEN date_check = 'crm_only' THEN 'Billing date missing: CRM date used'
    END AS revops_check,
    -- If 1, the CRM date may belong to another subscription.
    is_shared_account
FROM flagged
ORDER BY billing_customer_id;
