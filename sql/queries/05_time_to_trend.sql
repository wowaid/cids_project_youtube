-- Q5: How many days pass between publishing and trending?
-- Counted once per video and country, using the FIRST observed Trending date.
-- Dates are compared in UTC. Negative values (time zone effects) are excluded.
WITH delays AS (
    SELECT
        vc.country,
        vc.first_trending_date - (v.publish_time AT TIME ZONE 'UTC')::DATE AS days
    FROM video_country vc
    JOIN videos v USING (video_id)
)
SELECT
    country,
    COUNT(*)                     AS videos,
    ROUND(AVG(days), 2)          AS average_days,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY days)::NUMERIC, 2)
                                 AS median_days,
    MIN(days)                    AS min_days,
    MAX(days)                    AS max_days
FROM delays
WHERE days >= 0
GROUP BY country
ORDER BY median_days, average_days, country;
