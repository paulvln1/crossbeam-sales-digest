-- Rule 1: link each active subscription to its CRM account.
-- One row per active subscription, even when no account is found.
-- Read-only: the CRM is never changed. RevOps confirms or fixes links.
-- Needs: public_domains (00).

-- Step 1. Start from billing: keep every active subscription.
WITH subscriptions AS (
    SELECT
        billing_customer_id,
        billing_customer_name,
        NULLIF(TRIM(crm_account_id), '') AS billing_account_id,
        -- "https://www.acme.com/en/" becomes "acme.com"
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(billing_domain)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS billing_domain_clean
    FROM billing_subscriptions
    WHERE LOWER(TRIM(status)) = 'active'
),

-- Only live Customer accounts can be used.
accounts AS (
    SELECT
        account_id,
        account_name,
        NULLIF(REGEXP_REPLACE(
            REGEXP_REPLACE(LOWER(TRIM(website)), '^(https?://)?(www[.])?', ''),
            '[/?#:].*$', ''), '') AS website_domain,
        CASE WHEN account_type = 'Customer' AND is_deleted = FALSE
             THEN 1 ELSE 0 END AS is_live_customer
    FROM crm_accounts
),

-- Step 2. Check the id already stored in billing.
id_check AS (
    SELECT
        s.billing_customer_id,
        s.billing_customer_name,
        s.billing_account_id,
        s.billing_domain_clean,
        a.website_domain AS id_website_domain,
        CASE
            WHEN a.account_id IS NULL THEN 'missing'      -- empty or unknown id
            WHEN a.is_live_customer = 1 THEN 'valid'
            ELSE 'conflict'                               -- deleted or not a Customer
        END AS id_status
    FROM subscriptions s
    LEFT JOIN accounts a ON a.account_id = s.billing_account_id
),

-- Step 3. Only when the id is missing: look for the billing domain
-- in account websites and in contact emails.
domain_matches AS (
    SELECT s.billing_customer_id, a.account_id, 'website_domain' AS match_type
    FROM id_check s
    JOIN accounts a ON a.website_domain = s.billing_domain_clean
    WHERE s.id_status = 'missing' AND a.is_live_customer = 1

    UNION

    SELECT s.billing_customer_id, a.account_id, 'contact_domain' AS match_type
    FROM id_check s
    JOIN crm_contacts c
        ON SPLIT_PART(LOWER(TRIM(c.email)), '@', 2) = s.billing_domain_clean
    JOIN accounts a ON a.account_id = c.account_id
    WHERE s.id_status = 'missing' AND a.is_live_customer = 1
),

-- Ignore public domains and accounts already linked by a valid id,
-- then count how many different accounts are left.
fallback AS (
    SELECT
        m.billing_customer_id,
        COUNT(DISTINCT m.account_id) AS candidate_count,
        MIN(m.account_id) AS candidate_account_id,        -- used only if the count is 1
        MAX(CASE WHEN m.match_type = 'website_domain' THEN 1 ELSE 0 END) AS found_by_website
    FROM domain_matches m
    JOIN id_check s ON s.billing_customer_id = m.billing_customer_id
    LEFT JOIN public_domains p ON p.domain = s.billing_domain_clean
    LEFT JOIN id_check used
        ON used.billing_account_id = m.account_id AND used.id_status = 'valid'
    WHERE p.domain IS NULL AND used.billing_customer_id IS NULL
    GROUP BY m.billing_customer_id
),

-- Step 4. Choose the account, or leave it empty if we are not sure.
links AS (
    SELECT
        s.billing_customer_id,
        s.billing_customer_name,
        s.billing_account_id,
        s.billing_domain_clean,
        s.id_website_domain,
        s.id_status,
        COALESCE(f.candidate_count, 0) AS candidate_count,
        CASE
            WHEN s.id_status = 'valid' THEN s.billing_account_id
            WHEN s.id_status = 'missing' AND f.candidate_count = 1
                THEN f.candidate_account_id
        END AS account_id,
        CASE
            WHEN s.id_status = 'valid' THEN 'id'
            WHEN s.id_status = 'missing' AND f.candidate_count = 1
                 AND f.found_by_website = 1 THEN 'website_domain'
            WHEN s.id_status = 'missing' AND f.candidate_count = 1
                THEN 'contact_domain'
            ELSE 'unlinked'
        END AS link_method
    FROM id_check s
    LEFT JOIN fallback f ON f.billing_customer_id = s.billing_customer_id
),

-- Step 5. Count active subscriptions per account to flag shared accounts.
account_counts AS (
    SELECT account_id, COUNT(*) AS subscription_count
    FROM links
    WHERE account_id IS NOT NULL
    GROUP BY account_id
)

-- Step 6. Show the link, how it was found, and what RevOps must check.
SELECT
    l.billing_customer_id,
    l.billing_customer_name,
    l.account_id,
    a.account_name,
    l.link_method,
    CASE
        WHEN l.link_method = 'id' THEN 'linked'
        WHEN l.link_method = 'unlinked' THEN 'unlinked'
        ELSE 'provisional'
    END AS link_status,
    l.candidate_count,
    CASE
        WHEN l.id_status = 'conflict'
            THEN 'Billing id points to a deleted or non-Customer account'
        WHEN l.id_status = 'missing' AND l.candidate_count = 0
            THEN 'No matching account'
        WHEN l.id_status = 'missing' AND l.candidate_count > 1
            THEN 'Several matching accounts'
        WHEN l.link_method IN ('website_domain', 'contact_domain')
            THEN 'Confirm provisional link'
        WHEN l.billing_domain_clean <> l.id_website_domain
            THEN 'Billing and CRM domains differ'
    END AS revops_check,
    CASE WHEN n.subscription_count > 1 THEN 1 ELSE 0 END AS is_shared_account
FROM links l
LEFT JOIN accounts a ON a.account_id = l.account_id
LEFT JOIN account_counts n ON n.account_id = l.account_id
ORDER BY l.billing_customer_id;
