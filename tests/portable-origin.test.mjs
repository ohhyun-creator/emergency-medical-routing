import test from 'node:test';
import assert from 'node:assert/strict';
import {publicOrigin} from '../portable/server/runtime-config.mjs';

test('public origin uses explicit domain, Render URL, or local default in that order', () => {
  assert.equal(publicOrigin({}), 'http://localhost:3000');
  assert.equal(publicOrigin({RENDER_EXTERNAL_URL:'https://demo.onrender.com'}), 'https://demo.onrender.com');
  assert.equal(publicOrigin({PUBLIC_ORIGIN:'https://example.org',RENDER_EXTERNAL_URL:'https://demo.onrender.com'}), 'https://example.org');
});

test('public origin rejects invalid configuration instead of silently publishing wrong URLs', () => {
  for (const value of ['', 'https://example.org/', 'https://example.org/path', 'https://example.org?key=value', 'https://user:pass@example.org', 'javascript:alert(1)']) {
    assert.throws(() => publicOrigin({PUBLIC_ORIGIN:value}));
    assert.throws(() => publicOrigin({RENDER_EXTERNAL_URL:value}));
  }
});
