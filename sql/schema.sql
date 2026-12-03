CREATE TABLE IF NOT EXISTS invoices (
    id SERIAL PRIMARY KEY,
    vendor TEXT NOT NULL,
    invoice_number TEXT UNIQUE NOT NULL,
    invoice_date DATE,
    currency VARCHAR(10),
    total NUMERIC(12,2),
    items JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
