-- Q2: Which countries are the most music-obsessed and gaming-obsessed?
-- *_videos_percent: share of distinct videos (each video counts once).
-- *_days_percent:   share of chart days (a video trending longer weighs more).
SELECT
    vc.country,
    COUNT(*) AS total_videos,
    ROUND(100.0 * COUNT(*) FILTER (WHERE c.name = 'Music')  / COUNT(*), 2)
        AS music_videos_percent,
    ROUND(100.0 * COUNT(*) FILTER (WHERE c.name = 'Gaming') / COUNT(*), 2)
        AS gaming_videos_percent,
    ROUND(100.0 * COALESCE(SUM(vc.chart_days) FILTER (WHERE c.name = 'Music'), 0)
        / SUM(vc.chart_days), 2) AS music_days_percent,
    ROUND(100.0 * COALESCE(SUM(vc.chart_days) FILTER (WHERE c.name = 'Gaming'), 0)
        / SUM(vc.chart_days), 2) AS gaming_days_percent
FROM video_country vc
JOIN videos v     USING (video_id)
JOIN categories c USING (category_id)
GROUP BY vc.country
ORDER BY music_videos_percent DESC, vc.country;
