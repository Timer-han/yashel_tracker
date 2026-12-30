-- Таблица пользователей (исправленная структура)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE NOT NULL,
    username TEXT,
    gender TEXT,
    birth_date DATE,
    city TEXT,
    role TEXT DEFAULT 'user',
    is_registered BOOLEAN DEFAULT FALSE,
    prayer_start_date DATE,
    adult_date DATE,
    last_activity DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    fasting_missed_days INTEGER DEFAULT 0,
    fasting_completed_days INTEGER DEFAULT 0,
    hayd_average_days REAL DEFAULT NULL,
    childbirth_count INTEGER DEFAULT 0,
    childbirth_data TEXT DEFAULT NULL,
    daily_notifications_enabled INTEGER DEFAULT 1
);

-- Таблица намазов
CREATE TABLE IF NOT EXISTS prayers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    prayer_type TEXT NOT NULL,
    total_missed INTEGER DEFAULT 0,
    completed INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (telegram_id),
    UNIQUE(user_id, prayer_type)
);

-- Таблица истории намазов
CREATE TABLE IF NOT EXISTS prayer_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    prayer_type TEXT NOT NULL,
    action TEXT NOT NULL,
    amount INTEGER NOT NULL,
    previous_value INTEGER NOT NULL,
    new_value INTEGER NOT NULL,
    comment TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (telegram_id)
);

CREATE TABLE IF NOT EXISTS fasting_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users (telegram_id),
    action TEXT NOT NULL,
    source TEXT NOT NULL,
    missed_before INTEGER NOT NULL,
    missed_after INTEGER NOT NULL,
    completed_before INTEGER NOT NULL,
    completed_after INTEGER NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_fasting_history_user_id ON fasting_history(user_id, id DESC);

-- Таблица администраторов
CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE NOT NULL,
    role TEXT NOT NULL,
    added_by INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Индексы для оптимизации
CREATE INDEX IF NOT EXISTS idx_users_telegram_id ON users(telegram_id);
CREATE INDEX IF NOT EXISTS idx_prayers_user_id ON prayers(user_id);
CREATE INDEX IF NOT EXISTS idx_prayer_history_user_id ON prayer_history(user_id);
CREATE INDEX IF NOT EXISTS idx_admins_telegram_id ON admins(telegram_id);



CREATE TABLE IF NOT EXISTS calendar_entries (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (telegram_id),
    day TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN (
        'regular','recorded','observed','counted','missed','kaffarat','skip'
    )),
    UNIQUE (user_id, day)
);

CREATE TABLE IF NOT EXISTS kaffarats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users (telegram_id),
    number INTEGER NOT NULL CHECK (number > 0),
    title TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archived_at DATETIME,
    UNIQUE (user_id, number)
);

CREATE TABLE IF NOT EXISTS kaffarat_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kaffarat_id INTEGER NOT NULL REFERENCES kaffarats (id) ON DELETE CASCADE,
    start_day TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (kaffarat_id, start_day)
);

CREATE TABLE IF NOT EXISTS kaffarat_days (
    entry_id INTEGER PRIMARY KEY REFERENCES calendar_entries (id) ON DELETE CASCADE,
    attempt_id INTEGER NOT NULL REFERENCES kaffarat_attempts (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_kaffarat_attempt ON kaffarat_days (attempt_id);

CREATE TRIGGER IF NOT EXISTS check_kaffarat_insert BEFORE INSERT ON kaffarat_days
WHEN NOT EXISTS (
    SELECT 1 FROM calendar_entries e
    JOIN kaffarats k ON k.user_id = e.user_id
    JOIN kaffarat_attempts a ON a.kaffarat_id = k.id
    WHERE e.id = NEW.entry_id AND a.id = NEW.attempt_id AND e.kind IN ('kaffarat','skip')
)
BEGIN SELECT RAISE(ABORT, 'Invalid kaffarat owner or day'); END;

CREATE TRIGGER IF NOT EXISTS check_kaffarat_update BEFORE UPDATE ON kaffarat_days
WHEN NOT EXISTS (
    SELECT 1 FROM calendar_entries e
    JOIN kaffarats k ON k.user_id = e.user_id
    JOIN kaffarat_attempts a ON a.kaffarat_id = k.id
    WHERE e.id = NEW.entry_id AND a.id = NEW.attempt_id AND e.kind IN ('kaffarat','skip')
)
BEGIN SELECT RAISE(ABORT, 'Invalid kaffarat owner or day'); END;
