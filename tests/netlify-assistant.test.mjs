import assert from 'node:assert/strict';
import test from 'node:test';
import { assistantResponse } from '../lib/assistant.mjs';

const liveOrigin = 'https://goldentime119-emergency-woh.topbull1.chatgpt.site';
const netlifyOrigin = 'https://goldentime119-emergency.netlify.app';
const request = origin => new Request(`${netlifyOrigin}/api/assistant`, {
  method: 'POST',
  headers: { Origin: origin, 'Content-Type': 'application/json' },
  body: JSON.stringify({ messages: [{ role: 'user', content: '사이트 사용법을 알려줘' }] }),
});

test('Netlify forwards its own requests and rejects other browser origins', async t => {
  const { default: forward } = await import('../netlify/functions/assistant.mjs');
  const upstream = t.mock.method(globalThis, 'fetch', (url, init) => {
    assert.equal(String(url), `${liveOrigin}/api/assistant`);
    return assistantResponse(new Request(url, init), { OPENAI_API_KEY: 'test-only' }, async () =>
      Response.json({ output: [{ type: 'message', content: [{ type: 'output_text', text: '테스트 답변' }] }] }));
  });
  assert.equal((await forward(request('https://unrelated.example'))).status, 403);
  assert.equal(upstream.mock.callCount(), 0);
  const response = await forward(request(netlifyOrigin));
  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), { answer: '테스트 답변' });
  assert.equal(upstream.mock.callCount(), 1);
});
