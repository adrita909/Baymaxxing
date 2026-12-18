CREATE TABLE IF NOT EXISTS locations (
    location_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    division TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    UNIQUE (name, division)
);

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    language TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'bn')),
    role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    default_location_id INTEGER REFERENCES locations (location_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS health_profiles (
    profile_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users (user_id) ON DELETE CASCADE,
    profile_type TEXT NOT NULL CHECK (profile_type IN
        ('general', 'child', 'elderly', 'pregnant', 'respiratory', 'heart', 'outdoor_worker'))
);

CREATE TABLE IF NOT EXISTS saved_locations (
    user_id INTEGER NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    location_id INTEGER NOT NULL REFERENCES locations (location_id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, location_id)
);

CREATE TABLE IF NOT EXISTS aqi_readings (
    reading_id INTEGER PRIMARY KEY AUTOINCREMENT,
    location_id INTEGER NOT NULL REFERENCES locations (location_id) ON DELETE CASCADE,
    reading_time TEXT NOT NULL,
    aqi INTEGER,
    pm25 REAL,
    pm10 REAL,
    co REAL,
    no2 REAL,
    so2 REAL,
    o3 REAL,
    UNIQUE (location_id, reading_time)
);

CREATE INDEX IF NOT EXISTS idx_readings_location_time ON aqi_readings (location_id, reading_time);

CREATE TABLE IF NOT EXISTS diary_entries (
    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    entry_date TEXT NOT NULL,
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0 AND duration_minutes <= 1440),
    activity TEXT NOT NULL CHECK (activity IN ('work', 'travel', 'recreation', 'other')),
    location_id INTEGER NOT NULL REFERENCES locations (location_id),
    aqi_ref INTEGER
);

CREATE INDEX IF NOT EXISTS idx_diary_user_date ON diary_entries (user_id, entry_date);

CREATE TABLE IF NOT EXISTS advice_rules (
    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    aqi_category TEXT NOT NULL,
    profile_type TEXT NOT NULL,
    message_en TEXT NOT NULL,
    message_bn TEXT NOT NULL,
    UNIQUE (aqi_category, profile_type)
);

CREATE TABLE IF NOT EXISTS thresholds (
    threshold_id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_type TEXT NOT NULL UNIQUE,
    warning_aqi INTEGER NOT NULL
);
