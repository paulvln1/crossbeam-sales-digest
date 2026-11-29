-- Rule 2: link each active subscription to its main product org.
-- One row per active subscription, even when no org is found.
-- Low usage never changes the link: it may be the alert Sam needs to see.
-- Read-only: the CRM is never changed. RevOps confirms or fixes links.
-- Needs: public_domains (00), link_subscription_to_account (01).

-- Step 1. Start from rule 1. Get the CRM org id and the two domains we trust.
WITH subscriptions AS (
    SELECT
        l.billing_customer_id,
        l.billing_customer_name,
        l.account_id,
        l.link_status AS account_link_status,
        NULLIF(TRIM(a.product_org_id), '') AS crm_org_id,
        -- "https://www.acme.com/en/" becomes "acme.com"
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(a.website)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS website_domain,
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(b.billing_domain)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS billing_domain_clean
    FROM link_subscription_to_account l
    JOIN billing_subscriptions b ON b.billing_customer_id = l.billing_customer_id
    LEFT JOIN crm_accounts a ON a.account_id = l.account_id
),

-- An org is usable if it is verified and not dormant.
orgs AS (
    SELECT
        org_id,
        org_name,
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(domain)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS org_domain,
        CASE
            WHEN LOWER(TRIM(verification_status)) = 'verified' AND is_dormant = FALSE
                THEN 'usable'
            WHEN LOWER(TRIM(verification_status)) = 'verified' AND is_dormant = TRUE
                THEN 'dormant'
            ELSE 'not_usable'
        END AS org_state
    FROM crossbeam_workspaces
),

-- Step 2. Check the org behind the CRM id, not only that the id exists.
id_check AS (
    SELECT
        s.billing_customer_id,
        s.billing_customer_name,
        s.account_id,
        s.account_link_status,
        s.crm_org_id,
        s.website_domain,
        s.billing_domain_clean,
        CASE
            WHEN s.crm_org_id IS NULL THEN 'empty'
            WHEN o.org_id IS NULL THEN 'unknown'
            ELSE o.org_state                 -- usable, dormant or not_usable
        END AS crm_org_state
    FROM subscriptions s
    LEFT JOIN orgs o ON o.org_id = s.crm_org_id
),

-- Step 3. Only when the CRM org is not usable: look for a usable org
-- with the website domain or the billing domain.
-- Ignore public domains and orgs already linked by a usable CRM id.
domain_matches AS (
    SELECT
        s.billing_customer_id,
        o.org_id,
        CASE WHEN o.org_domain = s.website_domain THEN 1 ELSE 0 END AS by_website,
        CASE WHEN o.org_domain = s.billing_domain_clean THEN 1 ELSE 0 END AS by_billing
    FROM id_check s
    JOIN orgs o
        ON o.org_domain = s.website_domain
        OR o.org_domain = s.billing_domain_clean
    LEFT JOIN public_domains p ON p.domain = o.org_domain
    LEFT JOIN id_check used
        ON used.crm_org_id = o.org_id AND used.crm_org_state = 'usable'
    WHERE s.crm_org_state <> 'usable'
      AND o.org_state = 'usable'
      AND p.domain IS NULL
      AND used.billing_customer_id IS NULL
),

fallback AS (
    SELECT
        billing_customer_id,
        COUNT(DISTINCT org_id) AS candidate_count,
        MIN(org_id) AS candidate_org_id,     -- used only if the count is 1
        MAX(by_website) AS by_website,
        MAX(by_billing) AS by_billing
    FROM domain_matches
    GROUP BY billing_customer_id
),

-- Step 4. Choose the org, or leave it empty if we are not sure.
links AS (
    SELECT
        s.billing_customer_id,
        s.billing_customer_name,
        s.account_id,
        s.account_link_status,
        s.crm_org_id,
        s.crm_org_state,
        s.website_domain,
        s.billing_domain_clean,
        COALESCE(f.candidate_count, 0) AS candidate_count,
        CASE
            WHEN s.crm_org_state = 'usable' THEN s.crm_org_id
            WHEN f.candidate_count = 1 THEN f.candidate_org_id
            -- Verified but dormant, no clear replacement: keep the alert visible.
            WHEN s.crm_org_state = 'dormant' THEN s.crm_org_id
        END AS org_id,
        CASE
            WHEN s.crm_org_state = 'usable' THEN 'id'
            WHEN f.candidate_count = 1 AND f.by_website = 1 AND f.by_billing = 1
                THEN 'website_and_billing_domain'
            WHEN f.candidate_count = 1 AND f.by_website = 1 THEN 'website_domain'
            WHEN f.candidate_count = 1 THEN 'billing_domain'
            WHEN s.crm_org_state = 'dormant' THEN 'id'
            ELSE 'unlinked'
        END AS link_method
    FROM id_check s
    LEFT JOIN fallback f ON f.billing_customer_id = s.billing_customer_id
),

-- Step 5. Count active subscriptions per org to flag shared orgs.
org_counts AS (
    SELECT org_id, COUNT(*) AS subscription_count
    FROM links
    WHERE org_id IS NOT NULL
    GROUP BY org_id
)

-- Step 6. Show the org used, the CRM id, and what RevOps must check.
-- When org_id is empty, usage is unknown. It is not 0.
SELECT
    l.billing_customer_id,
    l.billing_customer_name,
    l.account_id,
    l.org_id,
    o.org_name,
    l.crm_org_id,
    l.crm_org_state,
    l.link_method,
    CASE
        WHEN l.link_method = 'unlinked' THEN 'unlinked'
        -- If the account link is not confirmed, the org link is not either.
        WHEN l.link_method = 'id' AND l.account_link_status = 'linked' THEN 'linked'
        ELSE 'provisional'
    END AS link_status,
    l.candidate_count,
    CASE
        WHEN l.crm_org_state <> 'usable' AND l.candidate_count > 1
             AND l.crm_org_state = 'dormant'
            THEN 'Several matching orgs, dormant CRM org kept'
        WHEN l.crm_org_state <> 'usable' AND l.candidate_count > 1
            THEN 'Several matching orgs'
        WHEN l.crm_org_state = 'empty' AND l.candidate_count = 1
            THEN 'Confirm provisional org, CRM org id is empty'
        WHEN l.crm_org_state <> 'usable' AND l.candidate_count = 1
            THEN 'Confirm new org, CRM org id is outdated or unknown'
        WHEN l.crm_org_state = 'dormant'
            THEN 'CRM org is dormant, no replacement found'
        WHEN l.link_method = 'unlinked'
            THEN 'No matching org'
        WHEN o.org_domain IS NOT NULL
             AND COALESCE(l.website_domain, l.billing_domain_clean) IS NOT NULL
             AND o.org_domain <> COALESCE(l.website_domain, '')
             AND o.org_domain <> COALESCE(l.billing_domain_clean, '')
            THEN 'Org domain differs from website and billing'
        WHEN l.account_link_status <> 'linked'
            THEN 'Confirm the account link first'
    END AS revops_check,
    CASE WHEN n.subscription_count > 1 THEN 1 ELSE 0 END AS is_shared_org
FROM links l
LEFT JOIN orgs o ON o.org_id = l.org_id
LEFT JOIN org_counts n ON n.org_id = l.org_id
ORDER BY l.billing_customer_id;
