ALTER TABLE sim_orders ADD COLUMN symbol TEXT NOT NULL DEFAULT 'INFY';
CREATE TABLE sim_positions (
 account TEXT NOT NULL REFERENCES sim_accounts(id),
 symbol TEXT NOT NULL, qty BIGINT NOT NULL CHECK (qty >= 0), mark BIGINT NOT NULL CHECK (mark >= 0),
 basis_paise BIGINT NOT NULL CHECK (basis_paise >= 0), last_observed TEXT,
 PRIMARY KEY(account,symbol)
);
PRAGMA user_version=6;
