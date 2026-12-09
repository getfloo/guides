CREATE TABLE orders (external_id text PRIMARY KEY, quantity integer NOT NULL);
CREATE TABLE import_rejects (
  batch_id text NOT NULL,
  line_no integer NOT NULL,
  external_id text,
  quantity text,
  PRIMARY KEY (batch_id, line_no)
);
