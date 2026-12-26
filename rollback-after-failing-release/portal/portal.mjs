import postgres from "postgres";

// Same SQL, identity check and business rules in both runtimes.
// The harness issues disposable sessions in each isolated database.
async function run(db, fn) {
  const sql = postgres(db, { max: 1, prepare: false, connect_timeout: 5 });
  try {
    return await fn(sql);
  } finally {
    await sql.end();
  }
}

export function portal(req, db, revision) {
  return run(db, async (sql) => {
    const key = req.headers.get("authorization")?.match(/^Bearer (\S+)$/)?.[1];
    const [user] = key
      ? await sql`SELECT role FROM sessions WHERE token=${key} AND active`
      : [];
    if (!user) return new Response("Sign in", { status: 401 });
    const path = new URL(req.url).pathname;
    if (req.method === "GET" && path === "/health") {
      // This application requires a column that v1 doesn't know about.
      const [{ ready }] = await sql`SELECT EXISTS (
        SELECT FROM information_schema.columns
        WHERE table_schema='public' AND table_name='orders' AND column_name='center'
      ) AS ready`;
      const ok = revision === "v1" || ready;
      return Response.json({ revision, ok }, { status: ok ? 200 : 503 });
    }
    if (req.method === "GET" && path === "/") {
      const [summary] =
        await sql`SELECT n FROM reports ORDER BY day DESC LIMIT 1`;
      const [{ n }] = await sql`SELECT count(*)::int AS n FROM orders`;
      return new Response(
        `<main><h1>Requests (${revision})</h1><p>Current ${n}</p><p>Reported ${summary?.n ?? 0}</p></main>`,
        {
          headers: {
            "content-type": "text/html;charset=UTF-8",
            "cache-control": "no-store",
          },
        },
      );
    }
    if (req.method === "POST" && path === "/order") {
      if (user.role !== "manager")
        return new Response("Forbidden", { status: 403 });
      const { id, amount, center = null } = await req.json();
      if (
        typeof id !== "string" ||
        !id ||
        !Number.isSafeInteger(amount) ||
        amount < 1 ||
        amount > 2147483647 ||
        (center !== null && (revision === "v1" || typeof center !== "string"))
      ) {
        return new Response("Invalid order", { status: 400 });
      }
      const rows =
        revision === "v1"
          ? await sql`INSERT INTO orders (id, amount) VALUES (${id}, ${amount}) ON CONFLICT DO NOTHING RETURNING id`
          : await sql`INSERT INTO orders (id, amount, center) VALUES (${id}, ${amount}, ${center}) ON CONFLICT DO NOTHING RETURNING id`;
      if (rows.length) return new Response("Saved", { status: 201 });
      const [old] = await sql`SELECT * FROM orders WHERE id=${id}`;
      return old.amount === amount && (old.center ?? null) === center
        ? new Response("Same order")
        : new Response("Changed order", { status: 409 });
    }
    return new Response("Unknown route", { status: 404 });
  });
}

export function snapshot(db, day, revision) {
  return run(db, async (sql) => {
    await sql`INSERT INTO reports (day, n, revision)
      SELECT ${day}, count(*), ${revision} FROM orders ON CONFLICT (day) DO NOTHING`;
  });
}
