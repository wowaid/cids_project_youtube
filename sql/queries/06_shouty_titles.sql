-- Q6: Do shouty titles get more views?
-- A title is "shouty" if at least 70% of its cased letters are upper case
-- (only for titles with 10 or more cased letters, so that scripts without case,
-- such as Japanese or Korean, are not judged by a few Latin letters)
-- or if it has at least two exclamation marks.
-- Counted once per video and country, using the highest observed views.
WITH letters AS (
    SELECT
        video_id,
        -- "+" removes whole runs of other characters at once, which is several times
        -- faster than one replacement per character (see experiments/).
        LENGTH(REGEXP_REPLACE(title, '[^[:upper:]]+', '', 'g'))  AS upper_letters,
        LENGTH(REGEXP_REPLACE(title, '[^[:lower:]]+', '', 'g'))  AS lower_letters,
        -- Counting fixed characters needs no regular expression at all.
        LENGTH(title) - LENGTH(TRANSLATE(title, '!！', ''))       AS exclamations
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
