-- Skill query 3: recent calls and emails, to explain the numbers.
-- They never change a number, a part or the ranking.
-- Customers in part 1 or 2: last 5, up to 365 days old.
-- Other customers: last 5, up to 60 days old, to catch open requests.
-- An activity is matched by account id. Otherwise (no account, or another
-- account) it is matched by contact email, only if one customer has that email.
-- Needs: classify_contacts (08), customer_overview (12),
--   weekly_priorities (13), run_settings.

WITH activities AS (
    SELECT
        activity_id,
        activity_date,
        source,
        account_id,
        LOWER(TRIM(contact_email)) AS contact_email,
        direction,
        subject,
        summary,
        bounced,
        logged_by
    FROM activity
),

-- Emails found on exactly one customer.
customer_emails AS (
    SELECT email, MIN(billing_customer_id) AS billing_customer_id
    FROM classify_contacts
    WHERE email IS NOT NULL
    GROUP BY email
    HAVING COUNT(DISTINCT billing_customer_id) = 1
),

matches AS (
    SELECT a.activity_id, c.billing_customer_id, 'account_id' AS match_method
    FROM activities a
    JOIN customer_overview c ON c.account_id = a.account_id

    UNION ALL

    SELECT a.activity_id, e.billing_customer_id, 'contact_email' AS match_method
    FROM activities a
    JOIN customer_emails e ON e.email = a.contact_email
    LEFT JOIN customer_overview c ON c.account_id = a.account_id
    WHERE c.account_id IS NULL
),

ranked AS (
    SELECT
        m.billing_customer_id,
        m.match_method,
        a.*,
        DATEDIFF('day', a.activity_date, s.snapshot_date) AS days_ago,
        ROW_NUMBER() OVER (
            PARTITION BY m.billing_customer_id
            ORDER BY a.activity_date DESC, a.activity_id DESC
        ) AS recent_rank
    FROM matches m
    JOIN activities a ON a.activity_id = m.activity_id
    CROSS JOIN run_settings s
    WHERE a.activity_date <= s.snapshot_date
)

SELECT
    c.owner,
    p.priority_part,
    p.priority_rank,
    r.billing_customer_id,
    c.billing_customer_name,
    r.activity_id,
    r.activity_date,
    r.days_ago,
    r.source,
    r.direction,
    r.contact_email,
    r.subject,
    r.summary,
    r.bounced,
    r.logged_by,
    r.match_method,
    r.account_id AS logged_account_id
FROM ranked r
JOIN customer_overview c ON c.billing_customer_id = r.billing_customer_id
JOIN weekly_priorities p ON p.billing_customer_id = r.billing_customer_id
WHERE r.recent_rank <= 5
  AND r.days_ago <= CASE WHEN p.priority_part IN (1, 2) THEN 365 ELSE 60 END
ORDER BY c.owner, p.priority_part, p.priority_rank, r.activity_date DESC, r.activity_id;
