BEGIN TRANSACTION;
CREATE TABLE access_tokens (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );
CREATE TABLE appeals (
                    id TEXT PRIMARY KEY,
                    reservation_id TEXT NOT NULL UNIQUE REFERENCES reservations(id),
                    user_id TEXT NOT NULL REFERENCES users(id),
                    reason TEXT NOT NULL,
                    evidence_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('PENDING','APPROVED','REJECTED')),
                    created_at TEXT NOT NULL,
                    reviewed_at TEXT,
                    review_comment TEXT
                );
CREATE TABLE audit_logs (
                    id TEXT PRIMARY KEY,
                    actor_user_id TEXT,
                    action TEXT NOT NULL,
                    reservation_id TEXT,
                    created_at TEXT NOT NULL,
                    details_json TEXT NOT NULL
                );
CREATE TABLE credit_changes (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    delta INTEGER NOT NULL CHECK (delta != 0),
                    balance_after INTEGER NOT NULL CHECK (balance_after BETWEEN 0 AND 100),
                    reason TEXT NOT NULL CHECK (reason IN (
                        'NO_SHOW','COMPLETION','APPEAL_REVERSAL','MANUAL_ADJUSTMENT'
                    )),
                    reservation_id TEXT REFERENCES reservations(id),
                    appeal_id TEXT REFERENCES appeals(id),
                    created_at TEXT NOT NULL
                );
CREATE TABLE maintenance_windows (
                    id TEXT PRIMARY KEY,
                    venue_id TEXT NOT NULL REFERENCES venues(id),
                    start_at TEXT NOT NULL,
                    end_at TEXT NOT NULL
                );
INSERT INTO "maintenance_windows" VALUES('mnt_dev_room_daily','ven_dev_room','2026-12-16T13:00:00+08:00','2026-12-16T14:00:00+08:00');
CREATE TABLE media_objects (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    media_type TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    status TEXT NOT NULL
                );
CREATE TABLE occupancy_slots (
                    venue_id TEXT NOT NULL REFERENCES venues(id),
                    slot_start TEXT NOT NULL,
                    reservation_id TEXT NOT NULL REFERENCES reservations(id) ON DELETE CASCADE,
                    PRIMARY KEY(venue_id, slot_start)
                ) WITHOUT ROWID;
CREATE TABLE outbox_events (
                    id TEXT PRIMARY KEY,
                    event_type TEXT NOT NULL,
                    reservation_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
CREATE TABLE reservations (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id),
                    venue_id TEXT NOT NULL REFERENCES venues(id),
                    venue_name TEXT NOT NULL,
                    start_at TEXT NOT NULL,
                    end_at TEXT NOT NULL,
                    purpose TEXT NOT NULL,
                    attendee_count INTEGER NOT NULL,
                    contact_phone_masked TEXT,
                    status TEXT NOT NULL CHECK (status IN (
                        'PENDING','APPROVED','CHECKED_IN','REJECTED',
                        'CANCELLED','NO_SHOW','COMPLETED'
                    )),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    approved_at TEXT,
                    rejected_at TEXT,
                    cancelled_at TEXT,
                    cancel_reason TEXT,
                    check_in_at TEXT,
                    no_show_at TEXT,
                    version INTEGER NOT NULL DEFAULT 1,
                    client_request_id TEXT NOT NULL,
                    request_hash TEXT NOT NULL,
                    UNIQUE(user_id, client_request_id)
                );
CREATE TABLE users (
                    id TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK (role IN ('STUDENT','VENUE_ADMIN','COLLEGE_ADMIN')),
                    active INTEGER NOT NULL DEFAULT 1,
                    wechat_openid TEXT UNIQUE,
                    dev_login_code TEXT UNIQUE,
                    credit_score INTEGER NOT NULL DEFAULT 100 CHECK (credit_score BETWEEN 0 AND 100),
                    credit_updated_at TEXT NOT NULL,
                    suspended_from TEXT,
                    suspended_until TEXT,
                    suspension_reason TEXT,
                    created_at TEXT NOT NULL
                );
INSERT INTO "users" VALUES('usr_dev_student','开发学生','STUDENT',1,NULL,'dev-student',100,'2026-12-15T12:00:00+08:00',NULL,NULL,NULL,'2026-12-15T12:00:00+08:00');
INSERT INTO "users" VALUES('usr_dev_peer','开发同学','STUDENT',1,NULL,'dev-peer',100,'2026-12-15T12:00:00+08:00',NULL,NULL,NULL,'2026-12-15T12:00:00+08:00');
INSERT INTO "users" VALUES('usr_dev_venue_admin','开发场地管理员','VENUE_ADMIN',1,NULL,'dev-venue-admin',100,'2026-12-15T12:00:00+08:00',NULL,NULL,NULL,'2026-12-15T12:00:00+08:00');
CREATE TABLE venues (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    location TEXT NOT NULL,
                    capacity INTEGER NOT NULL CHECK (capacity > 0),
                    facilities_json TEXT NOT NULL,
                    open_time TEXT NOT NULL,
                    close_time TEXT NOT NULL,
                    status TEXT NOT NULL CHECK (status IN ('OPEN','CLOSED')),
                    requires_approval INTEGER NOT NULL DEFAULT 1
                );
INSERT INTO "venues" VALUES('ven_dev_room','创新研讨室','学生活动中心 201',8,'["投影", "白板"]','08:00','22:00','OPEN',1);
INSERT INTO "venues" VALUES('ven_dev_lab','共享实验室','实验楼 305',20,'["电源", "实验台"]','08:00','22:00','OPEN',1);
CREATE INDEX maintenance_venue_interval
                    ON maintenance_windows(venue_id, start_at, end_at);
CREATE INDEX reservations_user_start
                    ON reservations(user_id, start_at DESC, id DESC);
CREATE INDEX reservations_status_start
                    ON reservations(status, start_at);
CREATE INDEX occupancy_reservation
                    ON occupancy_slots(reservation_id);
CREATE INDEX access_tokens_expiry ON access_tokens(expires_at);
CREATE UNIQUE INDEX one_no_show_charge
                    ON credit_changes(reservation_id) WHERE reason = 'NO_SHOW';
CREATE INDEX credit_user_created
                    ON credit_changes(user_id, created_at DESC, id DESC);
COMMIT;
