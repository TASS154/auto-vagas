CREATE TABLE IF NOT EXISTS owner (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    owner_sub TEXT NOT NULL,
    updated_at TEXT
);
