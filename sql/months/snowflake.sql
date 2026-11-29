-- Snowflake: one row per org and active_users_YYYY_MM column.
-- It finds the month columns by name, so new months need no change.
-- Column names are in capitals in Snowflake, unless they were quoted.
-- NOT TESTED: we have no Snowflake access. Test this first.
SELECT
    w.org_id,
    TO_DATE(REPLACE(RIGHT(f.key, 7), '_', '-') || '-01', 'YYYY-MM-DD') AS month_start,
    CAST(f.value AS INTEGER) AS active_users
FROM (
    SELECT org_id, OBJECT_CONSTRUCT_KEEP_NULL(*) AS all_columns
    FROM crossbeam_workspaces
) w,
LATERAL FLATTEN(INPUT => w.all_columns) f
WHERE REGEXP_LIKE(UPPER(f.key), 'ACTIVE_USERS_[0-9]{4}_[0-9]{2}')
