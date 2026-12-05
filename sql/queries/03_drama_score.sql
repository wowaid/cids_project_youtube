-- Q3: What is the most dramatic trending video?
-- DramaScore = comments per 1,000 views, only for observations with >= 100,000 views.
-- Each video appears once, with its highest observed score.
WITH best AS (
    SELECT DISTINCT ON (video_id)
        video_id,
        country,
        views,
        comment_count,
        ROUND(1000.0 * comment_count / views, 2) AS drama_score
    FROM trending
    WHERE views >= 100000
    ORDER BY video_id, drama_score DESC, trending_date, country
)
SELECT
    b.video_id,
    b.country,
    v.title,
    v.channel_title,
    b.views,
    b.comment_count,
    b.drama_score
FROM best b
JOIN videos v USING (video_id)
ORDER BY b.drama_score DESC, b.video_id
LIMIT 20;
