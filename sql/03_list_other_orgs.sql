-- Rule 2, point 5: list other orgs that share a customer's domain.
-- One row per subscription and other org. Shown separately:
-- their users are never added to the main org.
-- Needs: public_domains (00), link_subscription_to_org (02).

WITH subscriptions AS (
    SELECT
        l.billing_customer_id,
        l.billing_customer_name,
        l.org_id AS main_org_id,
        l.crm_org_id,
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(a.website)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS website_domain,
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(b.billing_domain)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS billing_domain_clean
    FROM link_subscription_to_org l
    JOIN billing_subscriptions b ON b.billing_customer_id = l.billing_customer_id
    LEFT JOIN crm_accounts a ON a.account_id = l.account_id
),

orgs AS (
    SELECT
        org_id,
        org_name,
        verification_status,
        is_dormant,
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(domain)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS org_domain
    FROM crossbeam_workspaces
)

SELECT
    s.billing_customer_id,
    s.billing_customer_name,
    s.main_org_id,
    o.org_id AS other_org_id,
    o.org_name AS other_org_name,
    o.verification_status,
    o.is_dormant,
    CASE WHEN o.org_id = s.crm_org_id THEN 1 ELSE 0 END AS is_crm_org_id
FROM subscriptions s
JOIN orgs o
    ON o.org_domain = s.website_domain
    OR o.org_domain = s.billing_domain_clean
LEFT JOIN public_domains p ON p.domain = o.org_domain
WHERE p.domain IS NULL
  AND (s.main_org_id IS NULL OR o.org_id <> s.main_org_id)
ORDER BY s.billing_customer_id, o.org_id;
