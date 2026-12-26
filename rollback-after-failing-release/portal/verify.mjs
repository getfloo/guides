import assert from "node:assert/strict";
import { execFileSync, fork } from "node:child_process";
import { once } from "node:events";
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from "node:fs";
import { randomUUID, createHash } from "node:crypto";
import { setTimeout as wait } from "node:timers/promises";
import { build } from "esbuild";
import { Miniflare, convertV4MiniflareOptions } from "miniflare";
import postgres from "postgres";

// Keep random, disposable credentials out of the command line.
const docker = (...args) =>
  execFileSync("docker", args, {
    encoding: "utf8",
    timeout: 120000,
    env: { ...process.env, POSTGRES_PASSWORD: password },
  }).trim();
const image =
  "postgres:17-alpine@sha256:18cfe3ef5e6815560c98237d6216d1e5119702fb0f3894c8785dd58b8bbe5d73";
const password = randomUUID();
const schedules = JSON.parse(readFileSync("worker-config.json", "utf8"));
const floo = readFileSync("floo.app.example.toml", "utf8");
const cron = schedules.triggers.crons[0];
assert.equal(cron, "0 3 * * *");
assert.ok(floo.includes('schedule = "' + cron + '"'));
const [node, script, command] = floo
  .match(/^command = "([^"]+)"/m)[1]
  .split(" ");
assert.deepEqual([node, script, command], ["node", "node.mjs", "report"]);
const digest = (text) => createHash("sha256").update(text).digest("hex");
async function compile(engine, revision) {
  const node = engine === "node";
  const config = node
    ? { entryPoints: [script], platform: "node", packages: "external" }
    : {
        entryPoints: ["cloudflare.mjs"],
        platform: "neutral",
        conditions: ["workerd"],
        external: ["node:*", "cloudflare:*"],
      };
  const bundle = (
    await build({
      ...config,
      bundle: true,
      write: false,
      format: "esm",
      define: { BUILD_REVISION: JSON.stringify(revision) },
    })
  ).outputFiles[0].text;
  return { bundle, hash: digest(bundle) };
}

async function start(engine, db, artifact, dir) {
  const { bundle, hash } = artifact;
  assert.equal(digest(bundle), hash);
  if (engine === "node") {
    const file = dir + "/" + hash + ".mjs";
    if (!artifact.saved) {
      writeFileSync(file, bundle, { flag: "wx" });
      artifact.saved = true;
    }
    assert.equal(digest(readFileSync(file)), hash);
    const env = { PATH: process.env.PATH, DATABASE_URL: db, PORT: "0" };
    const child = fork(file, [], { env });
    const [port] = await once(child, "message", {
      signal: AbortSignal.timeout(15000),
    }).catch((e) => {
      child.kill();
      throw e;
    });
    return {
      get: (path, opts) => fetch("http://127.0.0.1:" + port + path, opts),
      report: (day) =>
        execFileSync(process.execPath, [file, command, day], {
          env,
          timeout: 15000,
        }),
      stop: async () => {
        if (child.exitCode !== null || child.signalCode !== null) return;
        const exited = once(child, "exit");
        child.kill();
        await exited;
      },
    };
  }
  const mf = new Miniflare(
    convertV4MiniflareOptions({
      workers: [
        {
          name: "portal",
          modules: true,
          script: bundle,
          compatibilityDate: schedules.compatibility_date,
          compatibilityFlags: schedules.compatibility_flags,
          hyperdrives: { DB: db },
        },
      ],
      host: "127.0.0.1",
      port: 0,
    }),
  );
  return {
    get: (path, opts) => mf.dispatchFetch("http://localhost" + path, opts),
    report: async (day) => {
      const worker = await mf.getWorker("portal");
      const result = await worker.scheduled({
        cron,
        scheduledTime: Date.parse(day + "T03:00:00Z"),
      });
      assert.equal(result.outcome, "ok");
    },
    stop: () => mf.dispose(),
  };
}

async function trial(engine, db) {
  const sql = postgres(db, { max: 1, prepare: false, connect_timeout: 5 });
  const manager = randomUUID(),
    reader = randomUUID();
  const builds = {
    v1: await compile(engine, "v1"),
    v2: await compile(engine, "v2"),
  };
  assert.notEqual(builds.v1.hash, builds.v2.hash);
  const dir = mkdtempSync("./.artifacts-");
  let runtime;
  // Both paths must produce these exact statuses in this order.
  const receipt = [];
  const statuses = [
    200, 401, 403, 201, 200, 200, 200, 201, 200, 409, 200, 200, 200, 200, 201,
    401, 200,
  ];
  let current;
  async function probeCandidate() {
    // Keep the v1 process alive while a separate candidate probes the old schema.
    const candidate = await start(engine, db, builds.v2, dir);
    try {
      const response = await candidate.get("/health", {
        headers: { authorization: "Bearer " + reader },
      });
      assert.equal(response.status, 503);
      assert.deepEqual(await response.json(), { revision: "v2", ok: false });
      console.log(engine, "blocked v2 before migration (503)");
    } finally {
      await candidate.stop();
    }
  }
  async function send(path, status, key, data) {
    const headers = key ? { authorization: "Bearer " + key } : {};
    const res = await runtime.get(path, {
      headers,
      ...(data ? { method: "POST", body: JSON.stringify(data) } : {}),
    });
    const text = await res.text();
    assert.equal(res.status, status, path + " " + text.slice(0, 80));
    receipt.push([current, path, status, text]);
    console.log(
      String(receipt.length).padStart(2, "0"),
      current,
      data ? "POST" : "GET",
      path,
      status,
    );
    return text;
  }
  async function launch(version) {
    current = version;
    runtime = await start(engine, db, builds[version], dir);
    console.log(engine, version, builds[version].hash);
    const h = JSON.parse(await send("/health", 200, reader));
    assert.deepEqual(h, { revision: version, ok: true });
  }
  const day = "2026-01-12";
  const first = { id: "old", amount: 1000 },
    second = { id: "recent", amount: 18000, center: "Operations" };
  try {
    await sql`CREATE TABLE sessions(token text PRIMARY KEY,role text NOT NULL,active boolean DEFAULT true)`;
    await sql`INSERT INTO sessions(token,role) VALUES(${reader},'reader'),(${manager},'manager')`;
    await sql`CREATE TABLE orders(id text PRIMARY KEY,amount int NOT NULL)`;
    await sql`CREATE TABLE reports(day date PRIMARY KEY,n int NOT NULL,revision text NOT NULL)`;
    await launch("v1");
    await send("/", 401);
    await send("/order", 403, reader, first);
    await send("/order", 201, manager, first);
    await runtime.report(day);
    assert.match(await send("/", 200, reader), /Current 1.*Reported 1/);
    await probeCandidate();
    await sql`ALTER TABLE orders ADD COLUMN center text`;
    assert.match(await send("/", 200, reader), /Current 1/);
    await runtime.stop();
    runtime = null;
    await launch("v2");
    await send("/order", 201, manager, second);
    await send("/order", 200, manager, second);
    await send("/order", 409, manager, { ...second, amount: 1 });
    await runtime.report(day);
    assert.match(await send("/", 200, reader), /Current 2.*Reported 1/);
    await runtime.report("2026-01-13");
    assert.match(await send("/", 200, reader), /Current 2.*Reported 2/);
    await runtime.stop();
    runtime = null;
    // Explicit operator choice in this scenario. No alarm triggers a rollback.
    await launch("v1");
    assert.match(await send("/", 200, reader), /Current 2.*Reported 2/);
    assert.deepEqual(
      [...(await sql`SELECT id,amount,center FROM orders ORDER BY id`)],
      [{ id: "old", amount: 1000, center: null }, second],
    );
    await send("/order", 201, manager, { id: "after", amount: 400 });
    await sql`UPDATE sessions SET active=false WHERE token=${manager}`;
    await send("/order", 401, manager, { id: "revoked", amount: 500 });
    await runtime.report("2026-01-14");
    const rows = [
      ...(await sql`SELECT day::text,n,revision FROM reports ORDER BY day`),
    ];
    assert.deepEqual(rows, [
      { day, n: 1, revision: "v1" },
      { day: "2026-01-13", n: 2, revision: "v2" },
      { day: "2026-01-14", n: 3, revision: "v1" },
    ]);
    assert.match(await send("/", 200, reader), /Current 3.*Reported 3/);
    assert.deepEqual(
      receipt.map((row) => row[2]),
      statuses,
    );
    console.log(
      engine,
      "passed",
      receipt.length,
      "HTTP checks, reports",
      rows.map((r) => r.n),
    );
    return { receipt, rows };
  } finally {
    try {
      await runtime?.stop();
    } finally {
      rmSync(dir, { recursive: true, force: true });
      await sql.end();
    }
  }
}

const id = docker(
  "run",
  "--rm",
  "-d",
  "-p",
  "127.0.0.1::5432",
  "-e",
  "POSTGRES_PASSWORD",
  image,
);
try {
  const port = docker("port", id, "5432/tcp").split(":")[1];
  assert.match(port, /^\d+$/);
  for (let i = 0; i < 60; i++) {
    try {
      docker(
        "exec",
        id,
        "pg_isready",
        "-q",
        "-h",
        "127.0.0.1",
        "-U",
        "postgres",
      );
      break;
    } catch (e) {
      if (i === 59) throw e;
      await wait(500);
    }
  }
  const trials = [];
  console.log(docker("exec", id, "postgres", "--version"));
  for (const engine of ["node", "workerd"]) {
    docker("exec", id, "createdb", "-U", "postgres", engine);
    trials.push(
      await trial(
        engine,
        "postgresql://postgres:" +
          password +
          "@127.0.0.1:" +
          port +
          "/" +
          engine,
      ),
    );
  }
  assert.deepEqual(trials[0], trials[1]);
  console.log(
    "PASS: identical portal responses and daily reports through v1 -> v2 -> v1.",
  );
} finally {
  docker("rm", "-fv", id);
}
