-- For one user: which skills do the jobs they like ask for that their profile lacks?
-- "Like" = the latest decision is save or apply. Required skills and pluses are counted apart.
WITH decisions AS (
    SELECT DISTINCT ON (COALESCE(j.duplicate_of_id, j.id))
        COALESCE(j.duplicate_of_id, j.id) AS job_id,
        i.type
    FROM interactions AS i
    JOIN jobs         AS j ON j.id = i.job_id
    WHERE i.user_id = :user_id
      AND i.type IN ('save', 'apply', 'dismiss')
    ORDER BY COALESCE(j.duplicate_of_id, j.id), i.created_at DESC, i.id DESC
)
SELECT
    s.name                                   AS skill,
    COUNT(*) FILTER (WHERE js.required)      AS jobs_requiring,
    COUNT(*) FILTER (WHERE NOT js.required)  AS jobs_preferring
FROM decisions AS d
JOIN job_skills AS js ON js.job_id = d.job_id
JOIN skills     AS s  ON s.id = js.skill_id
WHERE d.type <> 'dismiss'
  AND NOT EXISTS (
    SELECT 1
    FROM user_skills AS us
    WHERE us.user_id = :user_id
      AND us.skill_id = js.skill_id
)
GROUP BY s.name
ORDER BY jobs_requiring DESC, jobs_preferring DESC, s.name
LIMIT :limit;
