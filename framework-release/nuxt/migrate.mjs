import postgres from 'postgres';
import {readFile} from 'node:fs/promises';
const sql = postgres({host:'/s', database:'release', username:'postgres', max:1, onnotice: () => {}});
try {
  const ddl = await readFile(new URL('migrations/001.sql',import.meta.url), 'utf8');
  await sql.begin(async tx => {await tx.unsafe(ddl)});
  const rows = await sql`select id from preview_receipts`;
  if (rows.length !== 1 || rows[0].id !== 'from-release') throw Error('incorrect migration');
  console.log('migration verified, one row');
} finally {await sql.end()}
