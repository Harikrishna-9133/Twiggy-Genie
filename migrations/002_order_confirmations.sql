
CREATE TABLE IF NOT EXISTS order_confirmations (
    confirmation_id VARCHAR(64) PRIMARY KEY,

    user_id VARCHAR(36) NOT NULL
        REFERENCES users(id) ON DELETE CASCADE,

    cart_id VARCHAR(100) NOT NULL
        REFERENCES carts(cart_id) ON DELETE CASCADE,

    cart_snapshot JSON NOT NULL,

    total DOUBLE PRECISION NOT NULL
        CHECK (total >= 0),

    expires_at TIMESTAMPTZ NOT NULL,

    used_at TIMESTAMPTZ,

    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_order_confirmations_user_id
ON order_confirmations(user_id);

CREATE INDEX IF NOT EXISTS ix_order_confirmations_cart_id
ON order_confirmations(cart_id);

CREATE INDEX IF NOT EXISTS ix_order_confirmations_expires_at
ON order_confirmations(expires_at);
