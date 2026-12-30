-- PostgreSQL Schema for check_battery_laptop (by Omar — Backend Engineer)
CREATE TABLE IF NOT EXISTS check_battery_laptop (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(160) NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    done BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_check_battery_laptop_done_created ON check_battery_laptop (done, created_at DESC);
