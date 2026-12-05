-- Cleaning rules (counted in load_audit):
--   1. Drop rows whose video_id is a spreadsheet error ('#NAME?', '#VALUE!', ...):
--      many different videos share such an id, so they cannot be identified.
--   2. Keep one row per (video, country, trending date): the one with most views.

CREATE TEMPORARY TABLE valid_rows ON COMMIT DROP AS
SELECT
    video_id,
    TO_DATE(trending_date, 'YY.DD.MM')  AS trending_date,
    title,
    channel_title,
    category_id::INTEGER                AS category_id,
    publish_time::TIMESTAMPTZ           AS publish_time,
    views::BIGINT                       AS views,
    likes::BIGINT                       AS likes,
    dislikes::BIGINT                    AS dislikes,
    comment_count::BIGINT               AS comment_count,
    country
FROM staging_videos
WHERE video_id NOT LIKE '#%';

INSERT INTO trending
SELECT DISTINCT ON (video_id, country, trending_date)
    video_id, country, trending_date, views, likes, dislikes, comment_count
FROM valid_rows
ORDER BY video_id, country, trending_date, views DESC, likes DESC, comment_count DESC, dislikes DESC;

-- Title, channel and category can differ between observations: keep the latest one.
INSERT INTO videos
SELECT DISTINCT ON (video_id)
    video_id, title, channel_title, category_id, publish_time
FROM valid_rows
ORDER BY video_id, trending_date DESC, views DESC, country, title;

INSERT INTO load_audit
SELECT 1, 'rows in source file', COUNT(*) FROM staging_videos
UNION ALL
SELECT 2, 'removed: broken video_id',
       (SELECT COUNT(*) FROM staging_videos) - (SELECT COUNT(*) FROM valid_rows)
UNION ALL
SELECT 3, 'removed: duplicate (video, country, date)',
       (SELECT COUNT(*) FROM valid_rows) - (SELECT COUNT(*) FROM trending)
UNION ALL
SELECT 4, 'rows in trending', COUNT(*) FROM trending
UNION ALL
SELECT 5, 'distinct videos', COUNT(*) FROM videos;

-- The raw copy is no longer needed; dropping it keeps the database small.
DROP TABLE staging_videos;

-- Per video and country: the unit most questions are about.
CREATE VIEW video_country AS
SELECT
    video_id,
    country,
    MIN(trending_date)  AS first_trending_date,
    MAX(trending_date)  AS last_trending_date,
    COUNT(*)            AS chart_days,
    MAX(views)          AS max_views
FROM trending
GROUP BY video_id, country;
