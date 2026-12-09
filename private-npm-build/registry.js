const {createServer} = require('node:http');
const {readFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const tar = readFileSync('/tmp/floo-demo-dep-1.0.0.tgz');
const expected = 'Bearer ' + process.env.EXPECTED;
const url = 'http://127.0.0.1:18765/floo-demo-dep/-/floo-demo-dep-1.0.0.tgz';
const version = {
  name: 'floo-demo-dep', version: '1.0.0',
  dist: {tarball: url, integrity: 'sha512-' + createHash('sha512').update(tar).digest('base64')},
};
createServer((req, res) => {
  if (req.headers.authorization !== expected) {res.writeHead(401); return res.end();}
  if (req.url === '/floo-demo-dep') {
    res.writeHead(200, {'content-type': 'application/json'});
    return res.end(JSON.stringify({name: 'floo-demo-dep', 'dist-tags': {latest: '1.0.0'},
      versions: {'1.0.0': version}}));
  }
  if (req.url === '/floo-demo-dep/-/floo-demo-dep-1.0.0.tgz') return res.end(tar);
  res.writeHead(404);
  return res.end();
}).listen(18765, '127.0.0.1');
