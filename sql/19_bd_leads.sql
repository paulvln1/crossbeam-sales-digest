-- Rule 10: find companies that use Crossbeam but are not known in CRM or billing.
-- One row per org. This is a list for BD. It never changes Sam's digest.
-- Keep only verified orgs that are known to be non-dormant and had at least
-- 1 monthly active user in the latest full month.
-- Leave out an org if its id is on a live CRM account or it is a customer's main
-- org, or if its domain is in live CRM accounts, their contacts or billing
-- (any status). Public and internal domains are also left out.
-- Deleted CRM records do not count as known. BD must still check the CRM.
-- Needs: public_domains and internal_domains (00), link_subscription_to_org (02),
--   classify_users (04), run_settings, monthly_active_users.

WITH known_domains AS (
    SELECT NULLIF(REGEXP_REPLACE(
        REGEXP_REPLACE(LOWER(TRIM(website)), '^(https?://)?(www[.])?', ''),
        '[/?#:].*$', ''), '') AS domain
    FROM crm_accounts
    WHERE is_deleted IS NULL OR is_deleted = FALSE
    UNION
    SELECT NULLIF(REGEXP_REPLACE(
        REGEXP_REPLACE(LOWER(TRIM(billing_domain)), '^(https?://)?(www[.])?', ''),
        '[/?#:].*$', ''), '')
    FROM billing_subscriptions
    UNION
    SELECT NULLIF(REGEXP_REPLACE(LOWER(TRIM(c.email)), '^.*@', ''), '')
    FROM crm_contacts c
    JOIN crm_accounts a ON a.account_id = c.account_id
    WHERE a.is_deleted IS NULL OR a.is_deleted = FALSE
    UNION SELECT domain FROM public_domains
    UNION SELECT domain FROM internal_domains
),

known_orgs AS (
    SELECT product_org_id AS org_id
    FROM crm_accounts
    WHERE (is_deleted IS NULL OR is_deleted = FALSE) AND product_org_id IS NOT NULL
    UNION
    SELECT org_id FROM link_subscription_to_org WHERE org_id IS NOT NULL
),

orgs AS (
    SELECT
        org_id,
        org_name,
        partners_connected,
        partners_with_overlaps,
        data_source_connected,
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(domain)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS org_domain
    FROM crossbeam_workspaces
    WHERE verification_status = 'verified' AND is_dormant = FALSE
),

user_counts AS (
    SELECT
        org_id,
        SUM(CASE WHEN status = 'accepted' AND user_class = 'person'
                 THEN 1 ELSE 0 END) AS accepted_people
    FROM classify_users
    GROUP BY org_id
),

-- Full months only, as in rule 5.
ranked_months AS (
    SELECT
        m.month_start,
        ROW_NUMBER() OVER (ORDER BY m.month_start DESC) AS month_rank
    FROM (SELECT DISTINCT month_start FROM monthly_active_users) m
    CROSS JOIN run_settings s
    WHERE m.month_start < DATE_TRUNC('month', s.snapshot_date)
),

monthly AS (
    SELECT
        u.org_id,
        MAX(CASE WHEN r.month_rank = 3 THEN u.active_users END) AS mau_first,
        MAX(CASE WHEN r.month_rank = 2 THEN u.active_users END) AS mau_middle,
        MAX(CASE WHEN r.month_rank = 1 THEN u.active_users END) AS mau_last
    FROM monthly_active_users u
    JOIN ranked_months r ON r.month_start = u.month_start
    WHERE r.month_rank <= 3
    GROUP BY u.org_id
)

SELECT
    o.org_id,
    o.org_name,
    o.org_domain,
    u.accepted_people,
    m.mau_first,
    m.mau_middle,
    m.mau_last,
    o.partners_connected,
    o.partners_with_overlaps,
    o.data_source_connected
FROM orgs o
JOIN monthly m ON m.org_id = o.org_id
LEFT JOIN user_counts u ON u.org_id = o.org_id
LEFT JOIN known_domains d ON d.domain = o.org_domain
LEFT JOIN known_orgs k ON k.org_id = o.org_id
WHERE o.org_domain IS NOT NULL
  AND d.domain IS NULL
  AND k.org_id IS NULL
  AND m.mau_last > 0
ORDER BY m.mau_last DESC, o.org_id;
