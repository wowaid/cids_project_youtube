-- Q1: Which country has the most unique Trending chart?
-- A video is unique if it appears in exactly one of the ten countries.
-- The window function counts countries per video in one pass over the data.
WITH pairs AS (
    SELECT DISTINCT video_id, country
    FROM trending
),
counted AS (
    SELECT country, COUNT(*) OVER (PARTITION BY video_id) AS countries
    FROM pairs
)
SELECT
    country,
    COUNT(*)                                  AS total_videos,
    COUNT(*) FILTER (WHERE countries = 1)     AS unique_videos,
    ROUND(100.0 * COUNT(*) FILTER (WHERE countries = 1) / COUNT(*), 2)
                                              AS unique_share_percent
FROM counted
GROUP BY country
ORDER BY unique_share_percent DESC, country;
