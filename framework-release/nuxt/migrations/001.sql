CREATE TABLE IF NOT EXISTS preview_receipts (id text PRIMARY KEY);
INSERT INTO preview_receipts VALUES ('from-release') ON CONFLICT DO NOTHING;
