CREATE TABLE IF NOT EXISTS users (
    id VARCHAR(36) PRIMARY KEY,
    diet VARCHAR(20) NOT NULL,
    allergens JSON NOT NULL DEFAULT '[]'::json,
    city VARCHAR(100) NOT NULL,
    budget DOUBLE PRECISION NOT NULL DEFAULT 500,
    delivery_address VARCHAR(500),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS eval_tokens (
    id SERIAL PRIMARY KEY,
    token_hash VARCHAR(64) NOT NULL UNIQUE,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_eval_tokens_token_hash
ON eval_tokens(token_hash);

CREATE INDEX IF NOT EXISTS ix_eval_tokens_user_id
ON eval_tokens(user_id);

ALTER TABLE carts
ADD COLUMN IF NOT EXISTS user_id VARCHAR(36) REFERENCES users(id);

CREATE INDEX IF NOT EXISTS ix_carts_user_id ON carts(user_id);

ALTER TABLE orders
ADD COLUMN IF NOT EXISTS user_id VARCHAR(36) REFERENCES users(id);

CREATE INDEX IF NOT EXISTS ix_orders_user_id ON orders(user_id);