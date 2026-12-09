CREATE TABLE sim_accounts (
 id TEXT PRIMARY KEY REFERENCES runs(id), cash INTEGER NOT NULL, qty INTEGER NOT NULL,
 mark INTEGER NOT NULL, peak INTEGER NOT NULL, defensive INTEGER NOT NULL, version INTEGER NOT NULL
);
CREATE TABLE sim_orders (
 id TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES sim_accounts(id), proposal TEXT NOT NULL,
 side TEXT NOT NULL, quantity INTEGER NOT NULL, created TEXT NOT NULL, expiry TEXT NOT NULL,
 status TEXT NOT NULL, checks TEXT NOT NULL, UNIQUE(account,proposal)
);
CREATE TABLE sim_fills (
 order_id TEXT PRIMARY KEY REFERENCES sim_orders(id), price INTEGER NOT NULL, fee INTEGER NOT NULL,
 quantity_delta INTEGER NOT NULL, cash_delta INTEGER NOT NULL, observed TEXT NOT NULL, version INTEGER NOT NULL
);
PRAGMA user_version=2;
