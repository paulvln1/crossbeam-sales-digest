-- Shared email providers never identify a company.
-- Used by rules 1, 2 and 3. Add new providers here only.

SELECT 'gmail.com' AS domain
UNION ALL SELECT 'googlemail.com'
UNION ALL SELECT 'outlook.com'
UNION ALL SELECT 'hotmail.com'
UNION ALL SELECT 'live.com'
UNION ALL SELECT 'yahoo.com'
UNION ALL SELECT 'icloud.com'
UNION ALL SELECT 'proton.me'
UNION ALL SELECT 'protonmail.com'
UNION ALL SELECT 'aol.com';
