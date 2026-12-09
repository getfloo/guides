WITH claimed AS (
  UPDATE inventory SET available = available - 1
  WHERE sku = 'WIDGET' AND available > 0
  RETURNING sku
)
INSERT INTO reservations (request_id, sku)
SELECT :'request_id', sku FROM claimed
RETURNING request_id;
