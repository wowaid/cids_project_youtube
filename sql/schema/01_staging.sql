-- Raw copy of the CSV. Everything is TEXT, so loading never fails on a bad value;
-- types are applied in 03_transform.sql.
DROP VIEW  IF EXISTS video_country;
DROP TABLE IF EXISTS staging_videos, load_audit, trending, videos, categories CASCADE;

CREATE UNLOGGED TABLE staging_videos (
    video_id       TEXT,
    trending_date  TEXT,
    title          TEXT,
    channel_title  TEXT,
    category_id    TEXT,
    publish_time   TEXT,
    views          TEXT,
    likes          TEXT,
    dislikes       TEXT,
    comment_count  TEXT,
    country        TEXT
);
