#!/usr/bin/env bash
set -euo pipefail
image=postgres:17-alpine@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73
db=$(docker run --rm -d --network none -e POSTGRES_HOST_AUTH_METHOD=trust "$image")
trap 'docker rm -fv "$db" >/dev/null' EXIT
for _ in {1..60}; do
  if docker exec "$db" pg_isready -q -h 127.0.0.1 -U postgres; then break; fi
  sleep 1
done
docker exec "$db" pg_isready -q -h 127.0.0.1 -U postgres
sql() { docker exec -i "$db" psql -XqAt -v ON_ERROR_STOP=1 -U postgres; }
sql < "$(dirname "$0")/route.sql"

# The first connection committed the shipment but the caller missed its response.
sql <<'SQL'
SET plpgsql.check_asserts = on;
DO $$
BEGIN
  ASSERT ship('shop-a',42,1,'West',2,'P9') = 'duplicate';
  ASSERT ship('shop-a',42,1,'West',2,'P10') = 'conflict';
  ASSERT reserve('shop-a',42,1,'hat','East',2) = 'duplicate';
  ASSERT (SELECT count(*) FROM lines) = 2;
  ASSERT (SELECT count(*) FROM lines WHERE parcel IS NOT NULL) = 1;
  ASSERT (SELECT (on_hand,held,available) = (5,1,4) FROM stock WHERE site='East');
  ASSERT (SELECT (on_hand,held,available) = (2,0,2) FROM stock WHERE site='West');
END $$;
SELECT site,on_hand,held,available FROM stock ORDER BY site;
SQL
