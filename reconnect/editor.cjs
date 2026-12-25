// Exercise one synthetic document. All SQL inputs are fixed fixtures or hex.
const Y = require('yjs')
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const [cmd, ...args] = process.argv.slice(2)
function sql(input) {
  return execFileSync(cmd, args, { input, encoding: 'utf8', timeout: 15000 }).trim()
}
const hex = bytes => Buffer.from(bytes).toString('hex')
sql(`
  CREATE TABLE docs(id int PRIMARY KEY, through int, base bytea);
  CREATE TABLE ops(doc int REFERENCES docs, seq int, body bytea, PRIMARY KEY(doc,seq));
  CREATE TABLE receipts(doc int REFERENCES docs, op text, digest bytea, PRIMARY KEY(doc,op));
  INSERT INTO docs VALUES(7,0,NULL);
  CREATE FUNCTION append_edit(op_id text, payload bytea) RETURNS text LANGUAGE plpgsql AS $$
  DECLARE pos int; prior bytea;
  BEGIN
    SELECT through INTO STRICT pos FROM docs WHERE id=7 FOR UPDATE;
    SELECT digest INTO prior FROM receipts WHERE doc=7 AND op=op_id;
    IF FOUND THEN
      RETURN CASE WHEN prior=sha256(payload) THEN 'retry' ELSE 'conflict' END;
    END IF;
    SELECT greatest(pos,max(seq))+1 INTO pos FROM ops WHERE doc=7;
    INSERT INTO receipts VALUES(7,op_id,sha256(payload));
    INSERT INTO ops VALUES(7,pos,payload);
    RETURN 'saved';
  END $$;
`)
function save(op, bytes) {
  return sql(`SELECT append_edit('${op}',decode('${hex(bytes)}','hex'));`)
}
function restore() {
  const doc = new Y.Doc()
  const updates = sql(`
    SELECT encode(body,'hex') FROM (
      SELECT through AS seq,base AS body FROM docs WHERE id=7 AND base IS NOT NULL
      UNION ALL SELECT seq,body FROM ops WHERE doc=7
    ) updates ORDER BY seq;`)
  for (const line of updates.split('\n').filter(Boolean)) {
    Y.applyUpdate(doc, Buffer.from(line, 'hex'))
  }
  return doc
}
function edit(doc, text) {
  const vector = Y.encodeStateVector(doc)
  const body = doc.getText('body')
  body.insert(body.length, text)
  return Y.encodeStateAsUpdate(doc, vector)
}
const online = new Y.Doc()
const first = edit(online, 'A')
assert.equal(save('a1', first), 'saved')
const phone = restore()
const offline = edit(phone, 'B')
const base = hex(Y.encodeStateAsUpdate(restore())) // through operation 1 only
const concurrent = edit(online, 'C')
assert.equal(save('a2', concurrent), 'saved') // arrives before compaction commits

// One compactor, fixed watermark 1. Leave every later edit in the log.
function compact(end) {
  sql(`BEGIN;
    UPDATE docs SET through=1,base=decode('${base}','hex') WHERE id=7;
    DELETE FROM ops WHERE doc=7 AND seq<=1;
    ${end};`)
}
compact('ROLLBACK')
assert.equal(sql('SELECT through,(SELECT count(*) FROM ops) FROM docs;'), '0|2')
compact('COMMIT')
assert.equal(sql('SELECT seq FROM ops;'), '2')
assert.equal(save('a1', first), 'retry')
assert.equal(save('a1', offline), 'conflict')
assert.equal(save('b1', offline), 'saved')
assert.equal(save('b1', offline), 'retry')
const fresh = restore()
Y.applyUpdate(phone, Y.encodeStateAsUpdate(fresh, Y.encodeStateVector(phone)))
Y.applyUpdate(online, offline)
const text = doc => doc.getText('body').toString()
assert.equal(text(phone), text(online))
assert.equal(text(fresh), text(phone))
assert.equal(text(fresh)[0], 'A')
assert.equal([...text(fresh)].sort().join(''), 'ABC')
assert.equal(sql('SELECT count(*) FROM receipts; SELECT count(*) FROM ops;'), '3\n2')
console.log('3 clients agree, 1 snapshot, 2 later edits, changed retry rejected')
