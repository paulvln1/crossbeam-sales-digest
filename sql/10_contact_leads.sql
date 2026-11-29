-- Rule 6, part 3: people to check when a customer has fewer than 2 active
-- contacts. They are product admins who are not CRM contacts.
-- One row per subscription and lead. Leads never count as active contacts.
-- Being an admin does not prove someone owns the partnership: Sam must check.
-- Needs: link_subscription_to_org (02), classify_users (04),
--   classify_contacts (08), contact_coverage (09), run_settings.

-- Never suggest these emails, whichever account they are on.
WITH blocked_emails AS (
    SELECT LOWER(TRIM(email)) AS email
    FROM crm_contacts
    WHERE left_company = TRUE AND email IS NOT NULL

    UNION

    SELECT LOWER(TRIM(contact_email)) AS email
    FROM activity
    WHERE bounced = TRUE AND contact_email IS NOT NULL
),

known_names AS (
    SELECT
        billing_customer_id,
        first_name || ' ' || last_name AS full_name,
        MAX(CASE WHEN contact_status = 'left' THEN 1 ELSE 0 END) AS has_left
    FROM classify_contacts
    GROUP BY billing_customer_id, first_name || ' ' || last_name
),

known_emails AS (
    SELECT DISTINCT billing_customer_id, email FROM classify_contacts
),

-- One row per email, even if the admin appears twice in the org.
admins AS (
    SELECT
        k.org_id,
        LOWER(TRIM(k.email)) AS email,
        MIN(u.full_name) AS full_name,
        MAX(k.last_login_date) AS last_login_date,
        MAX(CASE WHEN k.login_days_30d > 0 OR k.login_days_90d > 0
                 THEN 1 ELSE 0 END) AS has_login_days
    FROM classify_users k
    JOIN crossbeam_users u ON u.user_id = k.user_id
    WHERE LOWER(TRIM(u.role)) = 'admin'
      AND k.status = 'accepted'
      AND k.user_class = 'person'
      AND k.email IS NOT NULL
    GROUP BY k.org_id, LOWER(TRIM(k.email))
)

SELECT
    c.billing_customer_id,
    c.billing_customer_name,
    o.org_id,
    o.link_status AS org_link_status,
    o.is_shared_org,
    a.full_name AS lead_name,
    a.email AS lead_email,
    a.last_login_date,
    DATEDIFF('day', a.last_login_date, s.snapshot_date) AS days_since_login,
    CASE
        WHEN a.last_login_date IS NOT NULL THEN 'has_logged_in'
        WHEN a.has_login_days = 1 THEN 'date_unknown'
        ELSE 'never_logged_in'
    END AS login_status,
    -- 1 = may be an existing contact with another email, not a new person.
    CASE WHEN n.full_name IS NOT NULL THEN 1 ELSE 0 END AS same_name_as_contact
FROM contact_coverage c
CROSS JOIN run_settings s
JOIN link_subscription_to_org o ON o.billing_customer_id = c.billing_customer_id
JOIN admins a ON a.org_id = o.org_id
LEFT JOIN known_emails e
    ON e.billing_customer_id = c.billing_customer_id AND e.email = a.email
LEFT JOIN blocked_emails b ON b.email = a.email
LEFT JOIN known_names n
    ON n.billing_customer_id = c.billing_customer_id
   AND n.full_name = LOWER(TRIM(a.full_name))
WHERE c.coverage_status = 'below_minimum'
  AND e.email IS NULL
  AND b.email IS NULL
  AND COALESCE(n.has_left, 0) = 0
ORDER BY c.billing_customer_id, lead_email;
