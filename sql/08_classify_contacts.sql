-- Rule 6, part 1: decide which CRM contacts Sam can use.
-- One row per active subscription and CRM contact of its account.
-- Every contact row and email is kept. The CRM is never changed.
-- Active = has not left and the email does not bounce (team rule).
-- Needs: link_subscription_to_account (01), link_subscription_to_org (02),
--   classify_users (04).

WITH crm AS (
    SELECT
        c.contact_id,
        c.account_id,
        c.title,
        c.is_primary,
        c.last_activity_date,
        c.left_company,
        NULLIF(LOWER(TRIM(c.email)), '') AS email,
        -- "P." becomes "p"
        NULLIF(REPLACE(LOWER(TRIM(c.first_name)), '.', ''), '') AS first_name,
        NULLIF(LOWER(TRIM(c.last_name)), '') AS last_name,
        CASE WHEN a.is_deleted = TRUE THEN 1 ELSE 0 END AS is_deleted_account
    FROM crm_contacts c
    LEFT JOIN crm_accounts a ON a.account_id = c.account_id
),

-- One row per email before any join, so no contact is counted twice.
-- Someone marked as left on any CRM record must not be contacted.
left_emails AS (
    SELECT DISTINCT email FROM crm WHERE left_company = TRUE AND email IS NOT NULL
),

bounced_emails AS (
    SELECT DISTINCT LOWER(TRIM(contact_email)) AS email
    FROM activity
    WHERE bounced = TRUE AND contact_email IS NOT NULL
),

contacts AS (
    SELECT
        l.billing_customer_id,
        l.billing_customer_name,
        l.account_id,
        l.link_status AS account_link_status,
        l.is_shared_account,
        o.org_id,
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(b.billing_domain)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS billing_domain,
        LOWER(TRIM(w.domain)) AS org_domain,
        c.contact_id,
        c.first_name,
        c.last_name,
        c.email,
        SPLIT_PART(c.email, '@', 2) AS email_domain,
        c.title,
        c.is_primary,
        c.last_activity_date,
        CASE WHEN c.left_company = TRUE OR le.email IS NOT NULL
             THEN 1 ELSE 0 END AS has_left,
        CASE WHEN c.left_company IS NULL THEN 1 ELSE 0 END AS left_unknown,
        CASE WHEN be.email IS NOT NULL THEN 1 ELSE 0 END AS has_bounced
    FROM link_subscription_to_account l
    JOIN billing_subscriptions b ON b.billing_customer_id = l.billing_customer_id
    JOIN crm c ON c.account_id = l.account_id
    LEFT JOIN link_subscription_to_org o
        ON o.billing_customer_id = l.billing_customer_id
    LEFT JOIN crossbeam_workspaces w ON w.org_id = o.org_id
    LEFT JOIN left_emails le ON le.email = c.email
    LEFT JOIN bounced_emails be ON be.email = c.email
),

-- Product users of each org, with a clean name and email.
product_users AS (
    SELECT DISTINCT
        k.org_id,
        LOWER(TRIM(k.email)) AS email,
        LOWER(TRIM(u.full_name)) AS full_name
    FROM classify_users k
    JOIN crossbeam_users u ON u.user_id = k.user_id
    WHERE k.user_class = 'person'
),

unique_names AS (
    SELECT org_id, full_name, MIN(email) AS email
    FROM product_users
    GROUP BY org_id, full_name
    HAVING COUNT(*) = 1
),

-- Similar names on the same account: same last name, and same first name or
-- one first name is only the other's initial. Alone, this proves nothing.
similar_pairs AS (
    SELECT
        x.billing_customer_id,
        x.contact_id,
        y.contact_id AS other_contact_id,
        x.email AS email,
        y.email AS other_email,
        x.org_id,
        y.first_name || ' ' || y.last_name AS other_name
    FROM contacts x
    JOIN contacts y
        ON y.billing_customer_id = x.billing_customer_id
       AND y.contact_id <> x.contact_id
       AND y.last_name = x.last_name
       AND y.email <> x.email
       AND (y.first_name = x.first_name
            OR (LENGTH(x.first_name) = 1 AND y.first_name LIKE x.first_name || '%')
            OR (LENGTH(y.first_name) = 1 AND x.first_name LIKE y.first_name || '%'))
),

-- The product confirms the pair when this contact's email belongs to the only
-- user with the other contact's name, and the other email is not a product user.
confirmed_pairs AS (
    SELECT
        p.billing_customer_id,
        p.email,
        MIN(p.other_email) AS main_email
    FROM similar_pairs p
    JOIN unique_names n
        ON n.org_id = p.org_id AND n.full_name = p.other_name AND n.email = p.email
    LEFT JOIN product_users u ON u.org_id = p.org_id AND u.email = p.other_email
    WHERE u.email IS NULL
    GROUP BY p.billing_customer_id, p.email
    -- Several possible people: do not choose.
    HAVING COUNT(DISTINCT p.other_email) = 1
),

people AS (
    SELECT
        c.*,
        -- Rows with the same person_key count as one person.
        COALESCE(p.main_email, c.email, c.contact_id) AS person_key
    FROM contacts c
    LEFT JOIN confirmed_pairs p
        ON p.billing_customer_id = c.billing_customer_id AND p.email = c.email
),

checked AS (
    SELECT
        p.*,
        -- If any row of this person says they left, do not contact them.
        MAX(has_left) OVER (PARTITION BY billing_customer_id, person_key)
            AS person_has_left,
        COUNT(*) OVER (PARTITION BY billing_customer_id, person_key)
            AS rows_for_person
    FROM people p
),

unconfirmed AS (
    SELECT DISTINCT s.billing_customer_id, s.contact_id
    FROM similar_pairs s
    JOIN people x
        ON x.billing_customer_id = s.billing_customer_id
       AND x.contact_id = s.contact_id
    JOIN people y
        ON y.billing_customer_id = s.billing_customer_id
       AND y.contact_id = s.other_contact_id
    WHERE x.person_key <> y.person_key
),

-- Same email on another live account (for example, a duplicate prospect).
other_accounts AS (
    SELECT DISTINCT c.billing_customer_id, c.contact_id
    FROM contacts c
    JOIN crm o ON o.email = c.email AND o.account_id <> c.account_id
    WHERE o.is_deleted_account = 0
)

SELECT
    c.billing_customer_id,
    c.billing_customer_name,
    c.account_id,
    c.account_link_status,
    c.is_shared_account,
    c.contact_id,
    c.first_name,
    c.last_name,
    c.email,
    c.title,
    c.is_primary,
    c.last_activity_date,
    c.person_key,
    CASE
        WHEN c.person_has_left = 1 THEN 'left'
        WHEN c.has_bounced = 1 THEN 'bounced'
        WHEN c.email IS NULL OR c.left_unknown = 1 THEN 'unknown'
        ELSE 'active'
    END AS contact_status,
    CASE WHEN c.rows_for_person > 1 THEN 1 ELSE 0 END AS is_confirmed_duplicate,
    CASE WHEN u.contact_id IS NOT NULL THEN 1 ELSE 0 END AS is_possible_duplicate,
    -- Still counted, but confirm the address before using it.
    -- Both domains must differ; a missing domain is not a difference.
    CASE
        WHEN c.email_domain <> c.billing_domain
             AND c.email_domain <> COALESCE(c.org_domain, c.billing_domain)
            THEN 1
        ELSE 0
    END AS address_to_confirm,
    CASE WHEN o.contact_id IS NOT NULL THEN 1 ELSE 0 END AS is_on_other_account
FROM checked c
LEFT JOIN unconfirmed u
    ON u.billing_customer_id = c.billing_customer_id AND u.contact_id = c.contact_id
LEFT JOIN other_accounts o
    ON o.billing_customer_id = c.billing_customer_id AND o.contact_id = c.contact_id
ORDER BY c.billing_customer_id, c.contact_id;
