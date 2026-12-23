-- Schema PostgreSQL du service Order (Lab 8 - Q7)
-- Meme structure que schema.sql (SQLite), adaptee a PostgreSQL :
--   REAL            -> NUMERIC(12,2)  (argent exact, pas d'arrondi binaire)
--   AUTOINCREMENT   -> SERIAL         (numerotation automatique)

CREATE TABLE IF NOT EXISTS orders (
    id               TEXT PRIMARY KEY,
    user_id          TEXT NOT NULL,
    customer_name    TEXT,
    customer_address TEXT,
    customer_city    TEXT,
    total            NUMERIC(12,2) NOT NULL CHECK (total >= 0),
    status           TEXT NOT NULL CHECK (status IN
                     ('PENDING_PAYMENT','PAID','SHIPPED','DELIVERED','CANCELLED')),
    created_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id         SERIAL PRIMARY KEY,
    order_id   TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL,
    name       TEXT NOT NULL,
    price      NUMERIC(12,2) NOT NULL CHECK (price >= 0),
    quantity   INTEGER NOT NULL CHECK (quantity > 0)
);

CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);
