CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    filename TEXT,
    resume_text TEXT,
    profile_json TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS searches (
    id SERIAL PRIMARY KEY,
    status TEXT NOT NULL,
    message TEXT,
    sources_json TEXT,
    created_at TEXT,
    finished_at TEXT
);

CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY,
    search_id INTEGER,
    source TEXT NOT NULL,
    source_id TEXT NOT NULL,
    title TEXT NOT NULL,
    company TEXT,
    location TEXT,
    workplace TEXT,
    salary TEXT,
    url TEXT NOT NULL,
    description TEXT,
    score INTEGER,
    reasons_json TEXT,
    gaps_json TEXT,
    status TEXT NOT NULL DEFAULT 'nova',
    cover_letter TEXT,
    created_at TEXT,
    schedule_start TEXT,
    schedule_end TEXT,
    hours_per_day DOUBLE PRECISION,
    contract TEXT,
    seniority TEXT,
    UNIQUE (source, source_id)
);

CREATE TABLE IF NOT EXISTS preferences (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    prefs_json TEXT,
    updated_at TEXT
);
