-- Rule 6, part 2: does each customer have at least 2 active contacts?
-- One row per active subscription. Counts people, not CRM rows.
-- No linked account = unknown. Linked account with no contact = 0.
-- Needs: link_subscription_to_account (01), classify_contacts (08).

WITH counts AS (
    SELECT
        billing_customer_id,
        COUNT(*) AS contact_rows,
        SUM(CASE WHEN contact_status = 'active' THEN 1 ELSE 0 END)
            AS active_contact_rows,
        COUNT(DISTINCT CASE WHEN contact_status = 'active' THEN person_key END)
            AS active_people,
        SUM(CASE WHEN contact_status = 'left' THEN 1 ELSE 0 END) AS left_rows,
        SUM(CASE WHEN contact_status = 'bounced' THEN 1 ELSE 0 END) AS bounced_rows,
        SUM(CASE WHEN contact_status = 'unknown' THEN 1 ELSE 0 END) AS unknown_rows,
        SUM(is_confirmed_duplicate) AS confirmed_duplicate_rows,
        SUM(is_possible_duplicate) AS possible_duplicate_rows,
        SUM(CASE WHEN contact_status = 'active' THEN address_to_confirm ELSE 0 END)
            AS addresses_to_confirm,
        SUM(is_on_other_account) AS rows_on_other_accounts
    FROM classify_contacts
    GROUP BY billing_customer_id
),

joined AS (
    SELECT
        l.billing_customer_id,
        l.billing_customer_name,
        l.account_id,
        l.link_status AS account_link_status,
        l.is_shared_account,
        CASE WHEN l.account_id IS NOT NULL
             THEN COALESCE(c.contact_rows, 0) END AS contact_rows,
        CASE WHEN l.account_id IS NOT NULL
             THEN COALESCE(c.active_contact_rows, 0) END AS active_contact_rows,
        CASE WHEN l.account_id IS NOT NULL
             THEN COALESCE(c.active_people, 0) END AS active_people,
        COALESCE(c.left_rows, 0) AS left_rows,
        COALESCE(c.bounced_rows, 0) AS bounced_rows,
        COALESCE(c.unknown_rows, 0) AS unknown_rows,
        COALESCE(c.confirmed_duplicate_rows, 0) AS confirmed_duplicate_rows,
        COALESCE(c.possible_duplicate_rows, 0) AS possible_duplicate_rows,
        COALESCE(c.addresses_to_confirm, 0) AS addresses_to_confirm,
        COALESCE(c.rows_on_other_accounts, 0) AS rows_on_other_accounts
    FROM link_subscription_to_account l
    LEFT JOIN counts c ON c.billing_customer_id = l.billing_customer_id
)

SELECT
    joined.*,
    CASE
        WHEN active_people IS NULL THEN 'unknown'
        WHEN active_people < 2 THEN 'below_minimum'
        ELSE 'ok'
    END AS coverage_status,
    CASE
        WHEN active_people >= 2 THEN 0
        ELSE 2 - active_people
    END AS missing_people,
    -- The columns above give the reason. Missing contacts alone are for Sam.
    CASE
        WHEN account_id IS NULL OR is_shared_account = 1
             OR bounced_rows + unknown_rows + confirmed_duplicate_rows
                + possible_duplicate_rows + addresses_to_confirm
                + rows_on_other_accounts > 0
            THEN 1
        ELSE 0
    END AS contacts_revops_check
FROM joined
ORDER BY billing_customer_id;
