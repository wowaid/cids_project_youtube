-- Q4: Which video stayed on the Trending chart the longest?
-- span_days     = last observed Trending date - first one (across all countries).
-- observed_days = number of distinct dates actually present in the sample.
-- The dataset is a sample, so the span does not prove the days were continuous.
WITH history AS (
    SELECT
        video_id,
        MIN(trending_date)             AS first_trending_date,
        MAX(trending_date)             AS last_trending_date,
        COUNT(DISTINCT trending_date)  AS observed_days,
        COUNT(DISTINCT country)        AS countries
    FROM trending
    GROUP BY video_id
)
SELECT
    h.video_id,
    v.title,
    h.first_trending_date,
    h.last_trending_date,
    h.last_trending_date - h.first_trending_date AS span_days,
    h.observed_days,
    h.countries
FROM history h
JOIN videos v USING (video_id)
ORDER BY span_days DESC, observed_days DESC, countries DESC, h.video_id
LIMIT 20;
