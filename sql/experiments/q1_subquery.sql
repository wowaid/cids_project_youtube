-- The first version of Q1, kept only for the benchmark: it evaluates the same
-- "videos seen in one country" subquery twice. Same result as queries/01.
SELECT
    country,
    COUNT(DISTINCT video_id) AS total_videos,
    COUNT(DISTINCT CASE
        WHEN video_id IN (
            SELECT video_id FROM trending
            GROUP BY video_id HAVING COUNT(DISTINCT country) = 1
        ) THEN video_id
    END) AS unique_videos,
    ROUND(
        100.0 * COUNT(DISTINCT CASE
            WHEN video_id IN (
                SELECT video_id FROM trending
                GROUP BY video_id HAVING COUNT(DISTINCT country) = 1
            ) THEN video_id
        END) / COUNT(DISTINCT video_id),
        2
    ) AS unique_share_percent
FROM trending
GROUP BY country
ORDER BY unique_share_percent DESC, country;
