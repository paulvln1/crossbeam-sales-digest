-- Words that suggest an automated account (not a person).
-- Used by rule 3. One word alone never excludes a user: see 04.
-- Add new words here only, in lower case.
-- "service" and "support" are left out: people often share those mailboxes.

SELECT 'integration' AS word
UNION ALL SELECT 'integrations'
UNION ALL SELECT 'api'
UNION ALL SELECT 'bot'
UNION ALL SELECT 'sync'
UNION ALL SELECT 'etl'
UNION ALL SELECT 'automation'
UNION ALL SELECT 'webhook'
UNION ALL SELECT 'noreply';
