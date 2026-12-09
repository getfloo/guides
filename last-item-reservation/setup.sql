CREATE TABLE inventory (
  sku text PRIMARY KEY,
  available integer NOT NULL CHECK (available >= 0)
);
CREATE TABLE reservations (
  request_id text PRIMARY KEY,
  sku text NOT NULL REFERENCES inventory
);
INSERT INTO inventory VALUES ('WIDGET', 1);
