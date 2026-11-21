// Run after the README's compose.demo.yaml command. No secrets or live API calls.
import assert from 'node:assert/strict';
const origin = process.argv[2] ?? 'http://localhost:3000';
async function json(path) {
  const response = await fetch(new URL(path, origin), {signal: AbortSignal.timeout(15000)});
  assert.equal(response.status, 200, `${path}: HTTP ${response.status}`);
  return response.json();
}
const health = await json('/api/health');
assert.equal(health.ok, true);
assert.equal(health.mode, 'demo');
assert.equal(health.database, 'connected');
for (const [path, field, count] of [
  ['/api/hospitals?region=all', 'hospitals', 2],
  ['/api/facilities?kind=pharmacy&region=all', 'facilities', 1],
  ['/api/facilities?kind=aed&region=all', 'facilities', 1],
]) {
  const first = await json(path);
  assert.equal(first[field].length, count, path);
  assert.ok(first[field].every(row => row.name.startsWith('[시연]')), path);
  const again = await json(path);
  assert.equal(again.storage.source, 'postgres', `${path}: SQL read`);
}
const html = await fetch(origin, {signal: AbortSignal.timeout(15000)});
assert.equal(html.status, 200);
assert.match(html.headers.get('content-type'), /text\/html/);
console.log('PASS: web HTML, demo mode, PostgreSQL, 2 hospitals, 1 pharmacy, 1 AED, SQL rereads');
