-- The slower version of Q6, kept only for the benchmark: regular expressions that
-- replace one character at a time. Same result as queries/06.
WITH letters AS (
    SELECT
        video_id,
        LENGTH(REGEXP_REPLACE(title, '[^[:upper:]]', '', 'g'))  AS upper_letters,
        LENGTH(REGEXP_REPLACE(title, '[^[:lower:]]', '', 'g'))  AS lower_letters,
        LENGTH(REGEXP_REPLACE(title, '[^!！]', '', 'g'))        AS exclamations
    FROM videos
),
flags AS (
    SELECT
        video_id,
        CASE
            WHEN exclamations >= 2 THEN 'Shouty'
            WHEN upper_letters + lower_letters >= 10
                 AND upper_letters >= 0.70 * (upper_letters + lower_letters) THEN 'Shouty'
            ELSE 'Normal'
        END AS title_type
    FROM letters
)
SELECT
    vc.country,
    f.title_type,
    COUNT(*) AS videos,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY vc.max_views)::NUMERIC)
        AS median_views,
    ROUND(AVG(vc.max_views)) AS average_views
FROM video_country vc
JOIN flags f USING (video_id)
GROUP BY vc.country, f.title_type
ORDER BY vc.country, f.title_type;
