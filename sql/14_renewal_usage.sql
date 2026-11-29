-- App usage for every customer with a renewal alert (rule 4), in either part.
-- It helps Sam prepare the renewal. It does not change the priority order.
-- NULL = unknown, never 0. Monthly active users come from the product and may
-- include accounts we exclude, so never compare them with the people counts.
-- partners_with_overlaps counts partners, not shared accounts.
-- Needs: customer_overview (12), weekly_priorities (13).

SELECT
    p.priority_part,
    p.priority_rank,
    c.billing_customer_id,
    c.billing_customer_name,
    c.owner,
    c.renewal_date,
    c.days_to_renewal,
    c.date_to_confirm,
    c.org_link_status,
    c.is_shared_org,
    c.seats_bought,
    c.accepted_people,
    c.people_never_logged_in,
    c.active_people_30d,
    c.active_people_90d,
    c.last_login_date,
    c.days_since_login,
    c.mau_first,
    c.mau_middle,
    c.mau_last,
    c.mau_drop_percent,
    c.never_started_alert,
    c.declining_alert,
    c.stopped_alert,
    c.partners_connected,
    c.partners_with_overlaps,
    c.data_source_connected,
    c.usage_check
FROM customer_overview c
JOIN weekly_priorities p ON p.billing_customer_id = c.billing_customer_id
WHERE c.renewal_alert = 1
ORDER BY c.owner, p.priority_part, p.priority_rank;
