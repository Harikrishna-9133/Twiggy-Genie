-- Migration 003: Order lifecycle, ETA, confirmation hardening, and user-scoped memory.
-- Strictly non-destructive: preserves all existing tables and rows.

-- Extend orders with lifecycle tracking, cancellation, and ETA fields
ALTER TABLE orders
    ADD COLUMN IF NOT EXISTS restaurant_id VARCHAR(10),
    ADD COLUMN IF NOT EXISTS user_lat DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS user_lng DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS distance_km DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS prep_minutes INTEGER,
    ADD COLUMN IF NOT EXISTS delivery_buffer_minutes INTEGER,
    ADD COLUMN IF NOT EXISTS estimated_delivery_minutes INTEGER,
    ADD COLUMN IF NOT EXISTS eta_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS status_updated_at TIMESTAMPTZ DEFAULT NOW(),
    ADD COLUMN IF NOT EXISTS status_history JSON DEFAULT '[]'::json,
    ADD COLUMN IF NOT EXISTS cancelled_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS cancellation_reason VARCHAR(300),
    ADD COLUMN IF NOT EXISTS confirmation_id VARCHAR(64),
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

CREATE INDEX IF NOT EXISTS ix_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS ix_orders_created_at ON orders(created_at);

-- Normalize legacy 'confirmed' orders to 'PLACED' only if any exist
UPDATE orders SET status = 'PLACED' WHERE status = 'confirmed';

-- Extend order_confirmations with snapshot integrity, delivery address, invalidation, and high-value flags
ALTER TABLE order_confirmations
    ADD COLUMN IF NOT EXISTS delivery_address VARCHAR(500),
    ADD COLUMN IF NOT EXISTS cart_fingerprint VARCHAR(64),
    ADD COLUMN IF NOT EXISTS requires_large_order_confirmation BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS invalidated_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS invalidation_reason VARCHAR(200);

CREATE INDEX IF NOT EXISTS ix_order_confirmations_used_at ON order_confirmations(used_at);

-- Extend conversation_messages for user isolation and tool execution trace persistence
ALTER TABLE conversation_messages
    ADD COLUMN IF NOT EXISTS user_id VARCHAR(36) REFERENCES users(id) ON DELETE CASCADE,
    ADD COLUMN IF NOT EXISTS tool_events JSON DEFAULT '[]'::json;

CREATE INDEX IF NOT EXISTS ix_conversation_messages_user_id ON conversation_messages(user_id);

-- Persistent user-level preference memory (separate from safety-critical profile diet/allergens)
CREATE TABLE IF NOT EXISTS user_preferences (
    user_id VARCHAR(36) PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    favourite_cuisines JSON NOT NULL DEFAULT '[]'::json,
    preferred_restaurants JSON NOT NULL DEFAULT '[]'::json,
    spice_preference VARCHAR(30),
    min_spice INTEGER,
    preferred_budget DOUBLE PRECISION,
    default_delivery_address VARCHAR(500),
    recent_orders_summary JSON NOT NULL DEFAULT '[]'::json,
    notes JSON NOT NULL DEFAULT '{}'::json,
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
