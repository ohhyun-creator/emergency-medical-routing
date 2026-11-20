import assert from 'node:assert/strict';
import { test } from 'node:test';
import { nemcResponse } from '../lib/nemc.mjs';
import * as resources from '../lib/bed-resources.mjs';

const xml = (rows, total = rows.length) => '<response><header><resultCode>00</resultCode></header><body><totalCount>' + total + '</totalCount><items>' + rows.map(row => '<item>' + row + '</item>').join('') + '</items></body></response>';
const row = i => `<hpid>A${String(i).padStart(7, '0')}</hpid><dutyName>병원${i}</dutyName><latitude>37.57</latitude><longitude>127</longitude>`;
const nearby = () => new Request('https://example.test/api/hospitals?mode=clinic&region=all&lat=37.57&lon=127');

test('regional choices include the upstream combined Gwangju/Jeonnam region and its districts', async () => {
  const catalog = await import('../lib/regions.mjs').catch(error => {
    if (error.code === 'ERR_MODULE_NOT_FOUND') return {};
    throw error;
  });
  assert.ok(catalog.regions?.includes('전남광주통합특별시'), 'the upstream region must be selectable');
  assert.ok(catalog.combinedDistricts?.includes('광산구'));
  assert.ok(catalog.combinedDistricts?.includes('목포시'));
  assert.ok(!catalog.regions.includes('광주광역시'));
  assert.ok(!catalog.regions.includes('전라남도'));
});

test('combined regional emergency search sends the same region and district to both upstreams', async t => {
  const seen = [];
  t.mock.method(globalThis, 'fetch', async input => {
    const url = new URL(input); seen.push(url);
    return new Response(xml([url.pathname.includes('Useful') ? '<hpid>A0000001</hpid><hvec>4</hvec>' : row(1)]));
  });
  const params = new URLSearchParams({region:'전남광주통합특별시', district:'광산구'});
  const response = await nemcResponse(new Request('https://example.test/api/hospitals?' + params), 'fake-test-key');
  assert.equal(response.status, 200);
  assert.equal((await response.json()).hospitals[0].er, 4);
  assert.ok(seen.every(u => (u.searchParams.get('Q0') ?? u.searchParams.get('STAGE1')) === '전남광주통합특별시'));
  assert.ok(seen.every(u => (u.searchParams.get('Q1') ?? u.searchParams.get('STAGE2')) === '광산구'));
});

test('old positive bed input is not classified as current availability', () => {
  const now = Date.parse('2026-11-09T02:44:00+09:00');
  assert.equal(resources.bedStatus?.({er:7,updated:'20261108231928'},now), 'stale');
});

test('bed availability handles recent, zero, unknown and missing timestamps', () => {
  const now = Date.parse('2026-11-09T02:44:00+09:00');
  assert.equal(resources.bedStatus?.({er:7,updated:'20261109024000'},now), 'available');
  assert.equal(resources.bedStatus?.({er:0,updated:'20261109024000'},now), 'limited');
  assert.equal(resources.bedStatus?.({er:null,updated:null},now), 'unknown');
  assert.equal(resources.bedStatus?.({er:7,updated:null},now), 'unverified');
});

test('bed freshness validates dates and rejects stale or distant future updates', () => {
  const now = Date.parse('2026-11-09T02:44:00+09:00');
  const recent = resources.isRecentBedUpdate;
  assert.equal(recent?.('20261109021400',now), true);
  assert.equal(recent?.('20261109021359',now), false);
  assert.equal(recent?.('20261109024600',now), true);
  assert.equal(recent?.('20261109024601',now), false);
  assert.equal(recent?.('20260230024000',now), false);
});

test('nearby search includes a unique hospital from page two, preserving radius and deduplication', async t => {
  t.mock.method(globalThis, 'fetch', async input => {
    const page = Number(new URL(input).searchParams.get('pageNo'));
    return new Response(xml(page === 1 ? Array.from({length:100},(_,i)=>row(i)) : [row(99),row(100),'<hpid>A9999999</hpid><dutyName>밖</dutyName><latitude>38</latitude><longitude>127</longitude>'],103));
  });
  const response = await nemcResponse(nearby(), 'fake-test-key');
  const data = await response.json();
  assert.equal(response.status,200);
  assert.equal(data.total,101);
  assert.ok(data.hospitals.some(h=>h.id==='A0000100'));
  assert.ok(!data.hospitals.some(h=>h.id==='A9999999'));
  assert.equal(data.partial,false);
});

test('a failed later nearby page preserves existing results and marks them incomplete', async t => {
  t.mock.method(globalThis, 'fetch', async input => {
    if (new URL(input).searchParams.get('pageNo') !== '1') return new Response('unavailable',{status:503});
    return new Response(xml(Array.from({length:100},(_,i)=>row(i)),101));
  });
  const response = await nemcResponse(nearby(),'fake-test-key');
  const data=await response.json();
  assert.equal(response.status,200);
  assert.equal(data.total,100);
  assert.equal(data.partial,true);
});

test('stale ICU and operating-room values are flagged even when ER count is unknown', () => {
  const now = Date.parse('2026-11-09T02:44:00+09:00');
  assert.equal(resources.bedStatus({er:null,icu:5,or:2,updated:'20261108231928'},now),'stale');
  assert.equal(resources.bedStatus({er:null,icu:5,or:2,updated:null},now),'unverified');
});

test('bounded nearby searches explicitly disclose that more upstream pages remain', async t => {
  t.mock.method(globalThis,'fetch',async input=>{
    const page=Number(new URL(input).searchParams.get('pageNo'));
    return new Response(xml(Array.from({length:100},(_,i)=>row((page-1)*100+i)),10000));
  });
  const response=await nemcResponse(nearby(),'fake-test-key');
  const data=await response.json();
  assert.equal(response.status,200);
  assert.ok(data.total>100 && data.total<10000);
  assert.equal(data.partial,true);
});
