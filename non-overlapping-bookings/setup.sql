CREATE EXTENSION btree_gist;

CREATE TABLE bookings (
  booking_id text PRIMARY KEY,
  room_id text NOT NULL,
  starts_at timestamptz NOT NULL,
  ends_at timestamptz NOT NULL,
  CHECK (starts_at < ends_at),
  EXCLUDE USING gist (
    room_id WITH =,
    tstzrange(starts_at, ends_at, '[)') WITH &&
  )
);
