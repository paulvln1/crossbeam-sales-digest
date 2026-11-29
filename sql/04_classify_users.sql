-- Rule 3, part 1: decide which product users count as people.
-- One row per user, invite or seat request. No row is removed here.
-- Seat demand (05) and user-based usage must both use this table.
-- Needs: internal_domains (00), technical_words (00).

WITH users AS (
    SELECT
        user_id,
        org_id,
        email,
        status,
        last_login_date,
        login_days_30d,
        login_days_90d,
        SPLIT_PART(LOWER(TRIM(email)), '@', 1) AS email_name,
        SPLIT_PART(LOWER(TRIM(email)), '@', 2) AS email_domain,
        -- Spaces around the name let us match whole words only:
        -- "Abbott" must not match "bot".
        ' ' || REPLACE(REPLACE(LOWER(TRIM(full_name)), '-', ' '), '_', ' ') || ' '
            AS padded_name
    FROM crossbeam_users
),

-- Sign 1: the part before the @ is exactly a technical word.
email_signs AS (
    SELECT DISTINCT u.user_id
    FROM users u
    JOIN technical_words w ON w.word = u.email_name
),

-- Sign 2: the display name contains a technical word.
name_signs AS (
    SELECT DISTINCT u.user_id
    FROM users u
    JOIN technical_words w ON u.padded_name LIKE '% ' || w.word || ' %'
),

classified AS (
    SELECT
        u.user_id,
        u.org_id,
        u.email,
        u.status,
        u.last_login_date,
        u.login_days_30d,
        u.login_days_90d,
        CASE WHEN e.user_id IS NOT NULL THEN 1 ELSE 0 END
            + CASE WHEN n.user_id IS NOT NULL THEN 1 ELSE 0 END AS technical_signs,
        CASE
            WHEN d.domain IS NOT NULL THEN 'internal'
            -- Both signs are needed before we exclude an account.
            WHEN e.user_id IS NOT NULL AND n.user_id IS NOT NULL THEN 'automated'
            ELSE 'person'
        END AS user_class
    FROM users u
    LEFT JOIN internal_domains d ON d.domain = u.email_domain
    LEFT JOIN email_signs e ON e.user_id = u.user_id
    LEFT JOIN name_signs n ON n.user_id = u.user_id
)

SELECT
    user_id,
    org_id,
    email,
    status,
    last_login_date,
    login_days_30d,
    login_days_90d,
    user_class,
    CASE
        WHEN user_class = 'internal' THEN 'Crossbeam email domain'
        WHEN user_class = 'automated' THEN 'Technical word in both email and name'
    END AS exclusion_reason,
    -- Still counted as a person, but someone should check.
    CASE
        WHEN user_class = 'person' AND technical_signs = 1
            THEN 'Only one technical sign'
        WHEN user_class = 'person' AND login_days_30d >= 30
            THEN 'Logs in every day'
    END AS review_reason
FROM classified;
