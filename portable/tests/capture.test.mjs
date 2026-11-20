import test from 'node:test';
import assert from 'node:assert/strict';
let body='<xml>private-service-key</xml>';
globalThis.fetch=async()=>new Response(new ReadableStream({async start(c){await new Promise(r=>setTimeout(r,5));c.enqueue(new TextEncoder().encode(body));c.close();}}));
const {installCapture,capturePublic}=await import('../server/capture.mjs');installCapture();
test('raw provenance excludes request secrets, even trimmed configured keys',async()=>{
 const r=await capturePublic(()=>fetch('https://apis.data.go.kr/B552657/test?serviceKey=private-service-key&lat=37.123456'),[' private-service-key ']);
 assert.equal(r.raw[0].endpoint,'/B552657/test');assert.equal(r.raw[0].body,'<xml>[REDACTED]</xml>');assert.doesNotMatch(JSON.stringify(r.raw),/37.123456|private-service-key/);
});
test('overlapping response reads remain within global and per-response raw budgets',async()=>{
 body='x'.repeat(200000);
 const r=await capturePublic(()=>Promise.all(Array.from({length:24},()=>fetch('https://apis.data.go.kr/B552657/test'))));
 const bodies=r.raw.filter(x=>typeof x.body==='string');assert.ok(bodies.length<=20);assert.ok(bodies.reduce((n,x)=>n+Buffer.byteLength(x.body),0)<=1048576);assert.ok(bodies.every(x=>Buffer.byteLength(x.body)<=262144));
});
test('redaction expansion cannot exceed stored UTF-8 budget',async()=>{
 body='가'.repeat(80000);const r=await capturePublic(()=>fetch('https://apis.data.go.kr/B552657/test'),['가']);
 assert.ok(Buffer.byteLength(r.raw[0].body)<=262144);assert.equal(r.raw[0].truncated,true);assert.doesNotMatch(r.raw[0].body,/가/);
});
