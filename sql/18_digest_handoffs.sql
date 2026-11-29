-- Skill query 4: what Sam should pass to RevOps or BD, one row per item.
-- Includes customers in part 0. Nothing is fixed here: each team decides.
-- Needs: link_subscription_to_org (02), list_other_orgs (03),
--   classify_contacts (08), customer_overview (12), digest_activity (17).

WITH items AS (
    SELECT billing_customer_id, 'RevOps' AS team, 'account_link' AS issue,
        account_revops_check || ' (used: ' || COALESCE(account_id, 'none') || ')'
            AS detail
    FROM customer_overview
    WHERE account_revops_check IS NOT NULL

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'org_link',
        revops_check || ' (CRM: ' || COALESCE(crm_org_id, 'empty')
            || ', used: ' || COALESCE(org_id, 'none') || ')'
    FROM link_subscription_to_org
    WHERE revops_check IS NOT NULL

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'shared_link',
        'Several subscriptions use the same account or org'
    FROM customer_overview
    WHERE is_shared_account = 1 OR is_shared_org = 1

    UNION ALL

    -- The old CRM org is already in org_link, so it is not repeated here.
    SELECT billing_customer_id, 'RevOps', 'other_org',
        'Find the owner of ' || other_org_id || ' (' || verification_status
            || '), an org on the same domain'
    FROM list_other_orgs
    WHERE is_crm_org_id = 0

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'crm_values',
        'Billing: ' || CAST(seats_bought AS VARCHAR) || ' seats, $'
            || CAST(CAST(arr_usd AS INTEGER) AS VARCHAR)
            || ' ARR. CRM: ' || CAST(crm_seats AS VARCHAR) || ' seats, $'
            || CAST(CAST(crm_arr_usd AS INTEGER) AS VARCHAR) || ' ARR'
    FROM customer_overview
    WHERE crm_values_check = 'differ'

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'renewal_date', renewal_revops_check
    FROM customer_overview
    WHERE renewal_revops_check IS NOT NULL

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'contact_bounced',
        contact_id || ': email bounces but contact is not marked as left'
    FROM classify_contacts
    WHERE contact_status = 'bounced'

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'contact_unknown',
        contact_id || ': email or left status is missing'
    FROM classify_contacts
    WHERE contact_status = 'unknown'

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'contact_duplicate',
        contact_id || ': same person as another contact, review the merge'
    FROM classify_contacts
    WHERE is_confirmed_duplicate = 1

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'contact_possible_duplicate',
        contact_id || ': similar name to another contact, not proven'
    FROM classify_contacts
    WHERE is_possible_duplicate = 1

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'contact_address',
        contact_id || ': email domain differs from billing and org domains'
    FROM classify_contacts
    WHERE contact_status = 'active' AND address_to_confirm = 1

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'contact_on_other_account',
        contact_id || ': same email on another live CRM account'
    FROM classify_contacts
    WHERE is_on_other_account = 1

    UNION ALL

    SELECT billing_customer_id, 'RevOps', 'activity_without_account',
        activity_id || ': no account, matched by contact email'
    FROM digest_activity
    WHERE match_method = 'contact_email' AND logged_account_id IS NULL

    UNION ALL

    -- Outbound email to a customer contact, logged on another account.
    SELECT billing_customer_id, 'BD', 'outreach_to_customer',
        activity_id || ': outbound email to a customer contact by '
            || COALESCE(logged_by, 'unknown') || ', logged on ' || logged_account_id
    FROM digest_activity
    WHERE match_method = 'contact_email'
      AND logged_account_id IS NOT NULL
      AND LOWER(TRIM(direction)) = 'outbound'
      AND days_ago <= 30
)

SELECT
    c.owner,
    i.team,
    i.issue,
    i.billing_customer_id,
    c.billing_customer_name,
    i.detail
FROM items i
JOIN customer_overview c ON c.billing_customer_id = i.billing_customer_id
ORDER BY c.owner, i.team, i.billing_customer_id, i.issue, i.detail;
