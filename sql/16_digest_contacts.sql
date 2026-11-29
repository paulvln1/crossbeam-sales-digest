-- Skill query 2: who Sam can contact, and leads to check.
-- Emails of people who left, bounced or are unknown are hidden on purpose, so
-- the assistant cannot suggest them.
-- use_status:
--   ok = can be used
--   confirm_address = do not use this address until someone confirms it
--   do_not_contact = left or bounced
--   unknown = missing data, do not use yet
--   lead_to_check = product admin, not a CRM contact
-- Needs: classify_contacts (08), contact_leads (10), customer_overview (12).

SELECT
    o.owner,
    c.billing_customer_id,
    c.billing_customer_name,
    'crm_contact' AS record_type,
    c.contact_id,
    TRIM(COALESCE(r.first_name, '') || ' ' || COALESCE(r.last_name, '')) AS full_name,
    r.title,
    CASE WHEN c.contact_status = 'active' THEN c.email END AS email,
    c.contact_status,
    CASE
        WHEN c.contact_status IN ('left', 'bounced') THEN 'do_not_contact'
        WHEN c.contact_status = 'unknown' THEN 'unknown'
        WHEN c.address_to_confirm = 1 THEN 'confirm_address'
        ELSE 'ok'
    END AS use_status,
    c.is_confirmed_duplicate,
    c.is_possible_duplicate,
    c.last_activity_date,
    NULL AS last_login_date
FROM classify_contacts c
JOIN crm_contacts r ON r.contact_id = c.contact_id
JOIN customer_overview o ON o.billing_customer_id = c.billing_customer_id

UNION ALL

SELECT
    o.owner,
    l.billing_customer_id,
    l.billing_customer_name,
    'lead' AS record_type,
    NULL AS contact_id,
    l.lead_name AS full_name,
    'Product admin' AS title,
    l.lead_email AS email,
    l.login_status AS contact_status,
    'lead_to_check' AS use_status,
    0 AS is_confirmed_duplicate,
    l.same_name_as_contact AS is_possible_duplicate,
    NULL AS last_activity_date,
    l.last_login_date
FROM contact_leads l
JOIN customer_overview o ON o.billing_customer_id = l.billing_customer_id
ORDER BY billing_customer_id, record_type, full_name;
