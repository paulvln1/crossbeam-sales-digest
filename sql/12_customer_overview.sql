-- Final table: one clean row per active subscription.
-- It only joins the results of rules 1 to 6 and 8, plus a check of CRM values.
-- NULL = unknown, never 0.
-- Needs: 01, 02, 04, 05, 06, 07, 09 and 11.

WITH never_logged_in AS (
    SELECT
        org_id,
        SUM(CASE WHEN status = 'accepted' AND user_class = 'person'
                  AND last_login_date IS NULL
                  AND COALESCE(login_days_30d, 0) = 0
                  AND COALESCE(login_days_90d, 0) = 0
                 THEN 1 ELSE 0 END) AS people_never_logged_in
    FROM classify_users
    GROUP BY org_id
)

SELECT
    l.billing_customer_id,
    l.billing_customer_name,
    -- NULL if no CRM account is linked.
    a.owner,
    -- Links
    l.account_id,
    l.link_status AS account_link_status,
    l.revops_check AS account_revops_check,
    l.is_shared_account,
    o.org_id,
    o.link_status AS org_link_status,
    o.revops_check AS org_revops_check,
    o.is_shared_org,
    -- Contract: billing is the source of truth for price and seats.
    b.plan,
    s.arr_usd,
    s.seats_bought,
    a.seats_purchased AS crm_seats,
    a.arr_usd AS crm_arr_usd,
    CASE
        -- One CRM account cannot be compared with several subscriptions.
        WHEN l.account_id IS NULL OR l.is_shared_account = 1 THEN 'unknown'
        WHEN s.seats_bought <> a.seats_purchased
             OR ABS(s.arr_usd - a.arr_usd) > 1 THEN 'differ'
        WHEN s.seats_bought IS NULL OR a.seats_purchased IS NULL
             OR s.arr_usd IS NULL OR a.arr_usd IS NULL THEN 'unknown'
        ELSE 'match'
    END AS crm_values_check,
    -- Seats
    s.seat_demand_raw,
    s.excluded_internal,
    s.excluded_automated,
    s.seat_demand,
    s.seat_status,
    s.seat_gap,
    s.seat_gap_without_inactive,
    s.people_waiting,
    s.extra_arr_estimate_usd,
    -- Renewal
    r.renewal_date,
    r.date_check,
    r.is_provisional_date,
    r.days_to_renewal,
    r.days_to_crm_date,
    r.renewal_status,
    r.date_to_confirm,
    r.renewal_alert,
    r.enters_window_within_7_days,
    r.revops_check AS renewal_revops_check,
    -- Usage
    u.org_age_days,
    u.accepted_people,
    n.people_never_logged_in,
    u.active_people_30d,
    u.active_people_90d,
    u.last_login_date,
    u.days_since_login,
    u.mau_first,
    u.mau_middle,
    u.mau_last,
    u.mau_drop_percent,
    u.never_started_alert,
    u.declining_alert,
    u.stopped_alert,
    u.usage_status,
    u.usage_check,
    w.partners_connected,
    w.partners_with_overlaps,
    w.data_source_connected,
    w.add_seat_clicks_90d,
    -- Setup
    p.contract_start,
    p.contract_age_days,
    p.no_data_source_alert,
    p.no_org_alert,
    p.setup_status,
    -- Contacts
    c.active_people AS active_contacts,
    c.coverage_status,
    c.missing_people AS missing_contacts,
    c.addresses_to_confirm,
    c.contacts_revops_check
FROM link_subscription_to_account l
JOIN billing_subscriptions b ON b.billing_customer_id = l.billing_customer_id
JOIN link_subscription_to_org o ON o.billing_customer_id = l.billing_customer_id
JOIN seat_demand s ON s.billing_customer_id = l.billing_customer_id
JOIN renewal_dates r ON r.billing_customer_id = l.billing_customer_id
JOIN usage_signals u ON u.billing_customer_id = l.billing_customer_id
JOIN contact_coverage c ON c.billing_customer_id = l.billing_customer_id
JOIN setup_alerts p ON p.billing_customer_id = l.billing_customer_id
LEFT JOIN crm_accounts a ON a.account_id = l.account_id
LEFT JOIN crossbeam_workspaces w ON w.org_id = o.org_id
LEFT JOIN never_logged_in n ON n.org_id = o.org_id
ORDER BY l.billing_customer_id;
