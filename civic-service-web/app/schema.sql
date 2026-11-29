CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (length(username) BETWEEN 3 AND 24),
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL CHECK (length(display_name) BETWEEN 1 AND 24),
    role TEXT NOT NULL DEFAULT 'citizen' CHECK (role IN ('citizen', 'admin')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS categories (
    name TEXT PRIMARY KEY NOT NULL
);

CREATE TABLE IF NOT EXISTS services (
    id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL REFERENCES categories(name),
    description TEXT NOT NULL,
    requirements TEXT NOT NULL DEFAULT '[]',
    steps TEXT NOT NULL DEFAULT '[]',
    location TEXT NOT NULL DEFAULT '',
    hours TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    is_bookable INTEGER NOT NULL DEFAULT 0 CHECK (is_bookable IN (0, 1)),
    weekdays TEXT NOT NULL DEFAULT '[]',
    times TEXT NOT NULL DEFAULT '[]',
    duration INTEGER NOT NULL DEFAULT 20 CHECK (duration > 0),
    capacity INTEGER NOT NULL DEFAULT 3 CHECK (capacity > 0),
    fields TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS service_slots (
    id INTEGER PRIMARY KEY,
    service_id TEXT NOT NULL REFERENCES services(id),
    visit_date TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL CHECK (end_time > start_time),
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    UNIQUE (service_id, visit_date, start_time)
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY,
    number TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL REFERENCES users(id),
    slot_id INTEGER NOT NULL REFERENCES service_slots(id),
    contact TEXT NOT NULL CHECK (length(contact) BETWEEN 1 AND 24),
    phone TEXT NOT NULL CHECK (length(phone) = 11),
    notes TEXT NOT NULL DEFAULT '' CHECK (length(notes) <= 120),
    status TEXT NOT NULL DEFAULT '待确认'
        CHECK (status IN ('待确认', '已确认', '已拒绝', '已取消', '已完成')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')),
    UNIQUE (user_id, slot_id)
);

CREATE TABLE IF NOT EXISTS booking_values (
    booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
    field_name TEXT NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY (booking_id, field_name)
);

CREATE TABLE IF NOT EXISTS booking_events (
    id INTEGER PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
    actor_id INTEGER NOT NULL REFERENCES users(id),
    status TEXT NOT NULL CHECK (status IN ('待确认', '已确认', '已拒绝', '已取消', '已完成')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS notices (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    published_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY,
    booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body TEXT NOT NULL,
    is_visible INTEGER NOT NULL DEFAULT 1 CHECK (is_visible IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS services_public_category ON services(is_active, category);
CREATE INDEX IF NOT EXISTS bookings_slot_status ON bookings(slot_id, status);
CREATE INDEX IF NOT EXISTS bookings_status_created ON bookings(status, created_at);
CREATE INDEX IF NOT EXISTS booking_events_timeline ON booking_events(booking_id, id);
CREATE INDEX IF NOT EXISTS notices_published ON notices(published_at);

