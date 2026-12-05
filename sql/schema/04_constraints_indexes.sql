-- Added after the bulk insert: building an index once is cheaper than updating it
-- row by row. Each primary key also creates a B-tree index.
ALTER TABLE categories ADD PRIMARY KEY (category_id);
ALTER TABLE videos     ADD PRIMARY KEY (video_id);
ALTER TABLE videos     ADD FOREIGN KEY (category_id) REFERENCES categories;
ALTER TABLE trending   ADD PRIMARY KEY (video_id, country, trending_date);
ALTER TABLE trending   ADD FOREIGN KEY (video_id) REFERENCES videos;
