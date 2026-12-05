-- Normalised model:
--   categories 1--* videos 1--* trending
-- Keys and foreign keys are added after the bulk insert (04_constraints_indexes.sql).
CREATE TABLE categories (
    category_id  INTEGER NOT NULL,
    name         TEXT    NOT NULL
);

-- One row per video: attributes of the video itself.
CREATE TABLE videos (
    video_id       TEXT        NOT NULL,
    title          TEXT        NOT NULL,
    channel_title  TEXT        NOT NULL,
    category_id    INTEGER     NOT NULL,
    publish_time   TIMESTAMPTZ NOT NULL
);

-- One row per (video, country, day on the Trending chart).
CREATE TABLE trending (
    video_id       TEXT    NOT NULL,
    country        CHAR(2) NOT NULL,
    trending_date  DATE    NOT NULL,
    views          BIGINT  NOT NULL CHECK (views >= 0),
    likes          BIGINT  NOT NULL CHECK (likes >= 0),
    dislikes       BIGINT  NOT NULL CHECK (dislikes >= 0),
    comment_count  BIGINT  NOT NULL CHECK (comment_count >= 0)
);

-- How many rows each cleaning rule removed.
CREATE TABLE load_audit (
    step      INTEGER NOT NULL,
    measure   TEXT    NOT NULL,
    row_count BIGINT  NOT NULL
);
