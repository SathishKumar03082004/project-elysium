-- PostgreSQL Schema for smart_notes_web (by Omar — Backend Engineer)
CREATE TABLE IF NOT EXISTS smart_notes_web (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(160) NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    done BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_smart_notes_web_done_created ON smart_notes_web (done, created_at DESC);
