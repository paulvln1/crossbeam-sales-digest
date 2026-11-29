-- Rule 3, part 2: compare seat demand with the seats bought.
-- One row per active subscription, even when the org is unknown.
-- Raw demand = accepted + pending invites + seat requests (team definition).
-- Demand used = raw demand - internal accounts - automated accounts.
-- Seats bought and price come from billing, the source of truth.
-- Needs: link_subscription_to_org (02), classify_users (04).

-- Count per org first, then join: no user can be counted twice.
WITH org_counts AS (
    SELECT
        org_id,
        SUM(CASE WHEN status = 'accepted' THEN 1 ELSE 0 END) AS accepted_raw,
        SUM(CASE WHEN status = 'pending_invite' THEN 1 ELSE 0 END) AS pending_raw,
        SUM(CASE WHEN status = 'seat_request' THEN 1 ELSE 0 END) AS requests_raw,
        SUM(CASE WHEN status IN ('accepted', 'pending_invite', 'seat_request')
                 THEN 1 ELSE 0 END) AS seat_demand_raw,
        SUM(CASE WHEN status IN ('accepted', 'pending_invite', 'seat_request')
                  AND user_class = 'internal' THEN 1 ELSE 0 END) AS excluded_internal,
        SUM(CASE WHEN status IN ('accepted', 'pending_invite', 'seat_request')
                  AND user_class = 'automated' THEN 1 ELSE 0 END) AS excluded_automated,
        SUM(CASE WHEN status IN ('accepted', 'pending_invite', 'seat_request')
                  AND user_class = 'person' THEN 1 ELSE 0 END) AS seat_demand,
        SUM(CASE WHEN status IN ('pending_invite', 'seat_request')
                  AND user_class = 'person' THEN 1 ELSE 0 END) AS people_waiting,
        -- A missing login count is unknown, so it is not counted as inactive.
        SUM(CASE WHEN status = 'accepted' AND user_class = 'person'
                  AND login_days_90d = 0 THEN 1 ELSE 0 END) AS inactive_90d,
        -- Data checks: each should normally be 0.
        SUM(CASE WHEN review_reason IS NOT NULL THEN 1 ELSE 0 END) AS users_to_review,
        SUM(CASE WHEN status IN ('accepted', 'pending_invite', 'seat_request')
                 THEN 0 ELSE 1 END) AS unknown_status_rows,
        COUNT(email) - COUNT(DISTINCT LOWER(TRIM(email))) AS duplicate_email_rows
    FROM classify_users
    GROUP BY org_id
),

joined AS (
    SELECT
        l.billing_customer_id,
        l.billing_customer_name,
        l.org_id,
        l.link_status AS org_link_status,
        b.seats AS seats_bought,
        ROUND(b.mrr_usd * 12) AS arr_usd,
        c.accepted_raw,
        c.pending_raw,
        c.requests_raw,
        c.seat_demand_raw,
        c.excluded_internal,
        c.excluded_automated,
        c.seat_demand,
        c.people_waiting,
        c.inactive_90d,
        c.users_to_review,
        c.unknown_status_rows,
        c.duplicate_email_rows,
        CASE
            -- No org, or no user rows for it: unknown, not 0.
            WHEN l.org_id IS NULL OR c.org_id IS NULL THEN 'unknown'
            WHEN b.seats IS NULL THEN 'unknown'
            -- We cannot split one org between several subscriptions.
            WHEN l.is_shared_org = 1 THEN 'check_shared_org'
            WHEN c.seat_demand > b.seats THEN 'over'
            ELSE 'within'
        END AS seat_status
    FROM link_subscription_to_org l
    JOIN billing_subscriptions b ON b.billing_customer_id = l.billing_customer_id
    LEFT JOIN org_counts c ON c.org_id = l.org_id
)

SELECT
    billing_customer_id,
    billing_customer_name,
    org_id,
    org_link_status,
    seats_bought,
    accepted_raw,
    pending_raw,
    requests_raw,
    seat_demand_raw,
    excluded_internal,
    excluded_automated,
    seat_demand,
    seat_status,
    -- Above 0: seats missing. Below 0: seats left.
    CASE WHEN seat_status IN ('over', 'within')
         THEN seat_demand - seats_bought END AS seat_gap,
    people_waiting,
    inactive_90d,
    -- Would they still need more seats after freeing the inactive ones?
    CASE WHEN seat_status IN ('over', 'within')
         THEN seat_demand - inactive_90d - seats_bought END AS seat_gap_without_inactive,
    arr_usd,
    -- Rough size at today's average price. This is not a quote.
    CASE WHEN seat_status = 'over'
         THEN ROUND((seat_demand - seats_bought) * arr_usd * 1.0 / NULLIF(seats_bought, 0))
    END AS extra_arr_estimate_usd,
    users_to_review,
    unknown_status_rows,
    duplicate_email_rows
FROM joined
ORDER BY billing_customer_id;
