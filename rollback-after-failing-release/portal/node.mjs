import { createServer } from "node:http";
import { portal, snapshot } from "./portal.mjs";
const { DATABASE_URL, PORT = 0 } = process.env;
const REVISION = BUILD_REVISION;
if (process.argv[2] === "report") {
  await snapshot(
    DATABASE_URL,
    process.argv[3] ?? new Date().toISOString().slice(0, 10),
    REVISION,
  );
} else {
  const server = createServer(async (req, res) => {
    try {
      const chunks = [];
      for await (const chunk of req) chunks.push(chunk);
      const response = await portal(
        new Request("http://localhost" + req.url, {
          headers: req.headers,
          method: req.method,
          body: chunks.length ? Buffer.concat(chunks) : undefined,
        }),
        DATABASE_URL,
        REVISION,
      );
      res.writeHead(response.status, Object.fromEntries(response.headers));
      res.end(await response.text());
    } catch (err) {
      console.error(err.message);
      res.writeHead(500);
      res.end();
    }
  });
  server.listen(Number(PORT), "127.0.0.1", () =>
    process.send?.(server.address().port),
  );
}
