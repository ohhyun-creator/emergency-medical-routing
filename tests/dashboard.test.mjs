import assert from 'node:assert/strict';
import { test } from 'node:test';
import { nemcResponse } from '../lib/nemc.mjs';

const xml = (rows, total = rows.length) => '<response><header><resultCode>00</resultCode></header><body><totalCount>' + total + '</totalCount><items>' + rows.map(row => '<item>' + row + '</item>').join('') + '</items></body></response>';
const directory = '<hpid>A1</hpid><dutyName>테스트 병원</dutyName><dutyAddr>서울특별시 종로구 대학로</dutyAddr><wgs84Lat>37.57</wgs84Lat><wgs84Lon>127.00</wgs84Lon>';
const beds = '<hpid>A1</hpid><hvec>0</hvec><hvs01>12</hvs01>';
const req = query => new Request('https://example.test/api/hospitals?' + query);

test('national emergency list omits regional filters and preserves coordinates and zero beds', async t => {
  const seen = [];
  t.mock.method(globalThis, 'fetch', async input => {
    const url = new URL(input);
    seen.push(url);
    return new Response(xml([url.pathname.includes('Useful') ? beds : directory]));
  });
  const res = await nemcResponse(req('region=all'), 'unit-test');
  assert.equal(res.status, 200);
  assert.equal(seen.length, 2);
  assert.ok(seen.every(url => !url.searchParams.has('Q0') && !url.searchParams.has('STAGE1')));
  assert.deepEqual((await res.json()).hospitals.map(({ er, lat, lon }) => [er, lat, lon]), [[0, 37.57, 127]]);
});

test('specialty query uses the documented category code and works without a hospital name', async t => {
  t.mock.method(globalThis, 'fetch', async input => {
    assert.equal(new URL(input).searchParams.get('QD'), 'D013');
    return new Response(xml([directory]));
  });
  const res = await nemcResponse(req(new URLSearchParams({region:'서울특별시', mode:'clinic', specialty:'D013'})), 'unit-test');
  assert.equal(res.status, 200);
  assert.equal((await res.json()).total, 1);
});

test('nearby results discard points outside 5km and sort the returned coordinates', async t => {
  const rows = [
    '<hpid>A3</hpid><dutyName>멀리</dutyName><latitude>38</latitude><longitude>127</longitude>',
    '<hpid>A2</hpid><dutyName>조금 멀리</dutyName><latitude>37.58</latitude><longitude>127</longitude>',
    '<hpid>A1</hpid><dutyName>가까이</dutyName><latitude>37.571</latitude><longitude>127</longitude>',
  ];
  t.mock.method(globalThis, 'fetch', async input => {
    const url = new URL(input);
    assert.ok(url.pathname.endsWith('getHsptlMdcncLcinfoInqire'));
    assert.equal(url.searchParams.get('WGS84_LAT'), '37.57');
    return new Response(xml(rows));
  });
  const response = await nemcResponse(req('region=all&mode=clinic&lat=37.57&lon=127'), 'unit-test');
  assert.deepEqual((await response.json()).hospitals.map(row => row.id), ['A1', 'A2']);
});

test('Kakao routes are sorted by road ETA and geometry is converted into Leaflet order', async t => {
  const { routeResponse } = await import('../lib/routing.mjs');
  t.mock.method(globalThis, 'fetch', async (input, options) => {
    const url = new URL(input);
    assert.equal(url.searchParams.get('origin'), '127.000000,37.570000');
    assert.equal(options.headers.Authorization, 'KakaoAK fake-key');
    const duration = url.searchParams.get('destination').startsWith('127.020') ? 300 : 600;
    return Response.json({ routes: [{ result_code: 0, summary: { duration, distance: 2300 }, sections: [{ roads: [{ vertexes: [127, 37.57, 127.02, 37.58] }] }] }] });
  });
  const request = new Request('https://example.test/api/routes', { method: 'POST', body: JSON.stringify({
    origin: { lat: 37.57, lon: 127 },
    targets: [{ id: 'A1', name: '느린 병원', lat: 37.59, lon: 127.03 }, { id: 'A2', name: '빠른 병원', lat: 37.58, lon: 127.02 }],
  }) });
  const response = await routeResponse(request, 'fake-key');
  const result = await response.json();
  assert.deepEqual(result.routes.map(route => route.id), ['A2', 'A1']);
  assert.deepEqual(result.routes[0].line, [[37.57, 127], [37.58, 127.02]]);
});

test('hospital details separate published specialties from emergency procedure status', async t => {
  t.mock.method(globalThis, 'fetch', async input => {
    const url = new URL(input);
    if (url.pathname.endsWith('getEgytBassInfoInqire')) {
      assert.equal(url.searchParams.get('HPID'), 'A1100014');
      return new Response(xml(['<hpid>A1100014</hpid><dgidIdName>내과,외과,내과</dgidIdName>']));
    }
    assert.equal(url.searchParams.get('STAGE2'), '구로구');
    return new Response(xml(['<dutyName>A1100014</dutyName><MKioskTy3>Y</MKioskTy3><MKioskTy4>불가능</MKioskTy4><MKioskTy9>정보미제공</MKioskTy9>']));
  });
  const response = await nemcResponse(req(new URLSearchParams({mode:'detail', hpid:'A1100014', region:'서울특별시', district:'구로구'})), 'unit-test');
  const data = await response.json();
  assert.deepEqual(data.departments, ['내과', '외과']);
  assert.deepEqual(data.procedures.slice(2, 4).map(item => item.status), ['available', 'unavailable']);
  assert.equal(data.procedures[8].status, 'unknown');
});

test('Kakao directions uses validated hospital coordinates, with address search only as fallback', async () => {
  const { hospitalMapLink } = await import('../lib/geo.mjs');
  const hospital = { name: '가온병원', address: '서울특별시 종로구 대학로 101', lat: 37.58, lon: 127 };
  assert.equal(hospitalMapLink(hospital).href, 'https://map.kakao.com/link/to/' + encodeURIComponent(hospital.name) + ',37.58,127');
  assert.equal(hospitalMapLink({ ...hospital, lat: 127 }).label, '주소로 지도 검색');
  assert.equal(hospitalMapLink({ ...hospital, lat: null, address: null }), null);
});

test('nearby geolocation waits for a better fix and stops watching', async () => {
  const { locateNearby } = await import('../lib/geo.mjs');
  let update;
  let stopped;
  const fake = { watchPosition(success, _error, options) {
    assert.equal(options.enableHighAccuracy, true);
    assert.equal(options.maximumAge, 0);
    update = success;
    return 42;
  }, clearWatch(id) { stopped = id; } };
  const found = locateNearby(fake);
  update({coords:{latitude:37.5, longitude:127, accuracy:1200}});
  update({coords:{latitude:37.51, longitude:127, accuracy:38}});
  assert.deepEqual(await found, {lat:37.51, lon:127, accuracy:38});
  assert.equal(stopped, 42);
});

test('bed resources preserve zero, negative counts, equipment flags and baseline-only values', async () => {
  const { readResources } = await import('../lib/bed-resources.mjs');
  const fields = { hvec: '0', hvs01: '22', hv29: '-1', hv5: 'Y', hvmriayn: 'N', hvs09: '6', hv9: '미확인' };
  const result = readResources(key => fields[key] ?? null);
  assert.deepEqual(result.hvec, { value: 0, standard: 22 });
  assert.deepEqual(result.hv29, { value: -1, standard: null });
  assert.deepEqual(result.hvctayn, { value: true, standard: null });
  assert.deepEqual(result.hvmriayn, { value: false, standard: null });
  assert.deepEqual(result.hv32, { value: null, standard: 6 });
  assert.equal(result.hv9, undefined);
});
