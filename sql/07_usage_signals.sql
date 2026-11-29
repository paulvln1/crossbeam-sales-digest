-- Rule 5: three separate usage alerts: never started, declining, stopped.
-- One row per active subscription, even when the org is unknown.
-- Alerts: 1 = yes, 0 = no, NULL = unknown. Unknown is never treated as 0.
-- Logins: accepted people only (no internal or automated accounts, see 04).
-- Monthly active users come straight from the product. We do not know if they
-- include those accounts, so never compare them with the user counts below.
-- Needs: usage_thresholds (00), link_subscription_to_org (02),
--   classify_users (04), run_settings (one row: snapshot_date), and
--   monthly_active_users (org_id, month_start, active_users): one row per org
--   and active_users_YYYY_MM column, so new month names need no SQL change.

WITH user_counts AS (
    SELECT
        org_id,
        SUM(CASE WHEN status = 'accepted' AND user_class = 'person'
                 THEN 1 ELSE 0 END) AS accepted_people,
        SUM(CASE WHEN status = 'accepted' AND user_class = 'person'
                  AND login_days_30d > 0 THEN 1 ELSE 0 END) AS active_people_30d,
        SUM(CASE WHEN status = 'accepted' AND user_class = 'person'
                  AND login_days_90d > 0 THEN 1 ELSE 0 END) AS active_people_90d,
        MAX(CASE WHEN status = 'accepted' AND user_class = 'person'
                 THEN last_login_date END) AS last_login_date,
        -- Login days without a login date: the real last login is unknown.
        SUM(CASE WHEN status = 'accepted' AND user_class = 'person'
                  AND last_login_date IS NULL
                  AND (login_days_30d > 0 OR login_days_90d > 0)
                 THEN 1 ELSE 0 END) AS missing_login_dates
    FROM classify_users
    GROUP BY org_id
),

-- Full months only: a month still in progress would look like a drop.
ranked_months AS (
    SELECT
        m.month_start,
        ROW_NUMBER() OVER (ORDER BY m.month_start DESC) AS month_rank
    FROM (SELECT DISTINCT month_start FROM monthly_active_users) m
    CROSS JOIN run_settings s
    WHERE m.month_start < DATE_TRUNC('month', s.snapshot_date)
),

-- Compare the first and last of the 3 latest full months.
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
),

joined AS (
    SELECT
        l.billing_customer_id,
        l.billing_customer_name,
        l.org_id,
        l.link_status AS org_link_status,
        l.is_shared_org,
        DATEDIFF('day', w.created_at, s.snapshot_date) AS org_age_days,
        CASE WHEN c.org_id IS NOT NULL THEN 1 ELSE 0 END AS has_user_rows,
        c.accepted_people,
        c.active_people_30d,
        c.active_people_90d,
        c.last_login_date,
        DATEDIFF('day', c.last_login_date, s.snapshot_date) AS days_since_login,
        c.missing_login_dates,
        m.mau_first,
        m.mau_middle,
        m.mau_last,
        t.stopped_min_days,
        t.decline_min_percent,
        t.decline_min_users,
        t.never_started_min_days
    FROM link_subscription_to_org l
    CROSS JOIN run_settings s
    CROSS JOIN usage_thresholds t
    LEFT JOIN crossbeam_workspaces w ON w.org_id = l.org_id
    LEFT JOIN user_counts c ON c.org_id = l.org_id
    LEFT JOIN monthly m ON m.org_id = l.org_id
),

checked AS (
    SELECT
        joined.*,
        CASE
            WHEN org_id IS NULL THEN 'No linked org'
            WHEN has_user_rows = 0 THEN 'No user data'
            WHEN missing_login_dates > 0 THEN 'Login days without a login date'
            WHEN days_since_login < 0 THEN 'Login after the snapshot date'
            WHEN last_login_date IS NULL
                 AND (mau_first > 0 OR mau_middle > 0 OR mau_last > 0)
                THEN 'Monthly active users but no user login'
            WHEN mau_first IS NULL OR mau_middle IS NULL OR mau_last IS NULL
                THEN 'Missing monthly data'
        END AS usage_check
    FROM joined
),

alerts AS (
    SELECT
        checked.*,
        CASE
            WHEN org_id IS NULL OR has_user_rows = 0 THEN NULL
            -- Any sign of use means the team has started.
            WHEN last_login_date IS NOT NULL THEN 0
            WHEN missing_login_dates > 0 THEN 0
            WHEN mau_first > 0 OR mau_middle > 0 OR mau_last > 0 THEN 0
            WHEN org_age_days IS NULL THEN NULL
            WHEN org_age_days >= never_started_min_days THEN 1
            ELSE 0
        END AS never_started_alert,
        CASE
            WHEN mau_first IS NULL OR mau_last IS NULL THEN NULL
            WHEN mau_first - mau_last >= decline_min_users
                 AND (mau_first - mau_last) * 100 >= mau_first * decline_min_percent
                THEN 1
            ELSE 0
        END AS declining_alert,
        CASE
            WHEN org_id IS NULL OR has_user_rows = 0 THEN NULL
            WHEN days_since_login < 0 THEN NULL
            WHEN days_since_login < stopped_min_days THEN 0
            -- Someone may have logged in more recently.
            WHEN missing_login_dates > 0 THEN NULL
            WHEN days_since_login >= stopped_min_days THEN 1
            -- No login date, but the product counted active users.
            WHEN mau_first > 0 OR mau_middle > 0 OR mau_last > 0 THEN NULL
            -- Nobody has ever logged in: see never_started_alert.
            ELSE 0
        END AS stopped_alert
    FROM checked
)

SELECT
    billing_customer_id,
    billing_customer_name,
    org_id,
    org_link_status,
    is_shared_org,
    org_age_days,
    accepted_people,
    active_people_30d,
    active_people_90d,
    last_login_date,
    days_since_login,
    mau_first,
    mau_middle,
    mau_last,
    -- Above 0: fewer active users. Below 0: more. NULL if it started at 0.
    ROUND((mau_first - mau_last) * 100.0 / NULLIF(mau_first, 0)) AS mau_drop_percent,
    never_started_alert,
    declining_alert,
    stopped_alert,
    CASE
        WHEN never_started_alert = 1 OR declining_alert = 1 OR stopped_alert = 1
            THEN 'alert'
        WHEN never_started_alert IS NULL OR declining_alert IS NULL
             OR stopped_alert IS NULL
            THEN 'unknown'
        ELSE 'no_alert'
    END AS usage_status,
    -- First data problem found. Other alerts may still be reliable.
    usage_check
FROM alerts
ORDER BY billing_customer_id;
