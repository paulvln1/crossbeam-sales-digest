-- DuckDB: same result as snowflake.sql. Used to test the read-only queries.
SELECT
    org_id,
    CAST(REPLACE(RIGHT(month_column, 7), '_', '-') || '-01' AS DATE) AS month_start,
    active_users
FROM crossbeam_workspaces
UNPIVOT INCLUDE NULLS (
    active_users FOR month_column IN (COLUMNS('^active_users_[0-9]{4}_[0-9]{2}$'))
)
