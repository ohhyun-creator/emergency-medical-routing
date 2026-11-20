import test from 'node:test';
import assert from 'node:assert/strict';
import { naviConfigResponse, naviDestination, startNavi } from '../lib/kakao-navi.mjs';

const hospital = { name: '서울 병원', lat: 37.567, lon: 127.003, phone: '02-123-4567' };
test('navigation sends the selected destination with WGS84 longitude/latitude and no patient/origin data', () => {
  const calls = [];
  const sdk = { isInitialized: () => true, Navi: { start: params => calls.push(params) } };
  startNavi(sdk, hospital);
  assert.deepEqual(calls, [{ name: hospital.name, x: 127.003, y: 37.567, coordType: 'wgs84' }]);
  startNavi(sdk, { name: '다른 병원', lat: 35.16, lon: 126.85 });
  assert.equal(calls[1].name, '다른 병원');
  assert.equal(calls[1].x, 126.85);
});
test('invalid destination or uninitialized SDK never launches navigation', () => {
  let count = 0;
  const sdk = { isInitialized: () => true, Navi: { start: () => count++ } };
  for (const target of [null, { ...hospital, name: ' ' }, { ...hospital, lat: null }, { ...hospital, lat: NaN }, { ...hospital, lon: 37.5 }]) {
    assert.equal(naviDestination(target), null);
    assert.throws(() => startNavi(sdk, target));
  }
  assert.throws(() => startNavi(null, hospital));
  assert.throws(() => startNavi({ ...sdk, isInitialized: () => false }, hospital));
  assert.equal(count, 0);
});
test('public config returns only an explicitly configured JavaScript key and does not cache it', async () => {
  const request = new Request('https://example.com/api/kakao-navi-config');
  for (const key of [undefined, '', 'invalid', 'rest-key']) {
    assert.deepEqual(await naviConfigResponse(request, key).json(), { javascriptKey: null });
  }
  const key = 'a'.repeat(32);
  const response = naviConfigResponse(request, ' ' + key + ' ');
  assert.equal(response.headers.get('Cache-Control'), 'no-store');
  assert.deepEqual(await response.json(), { javascriptKey: key });
  assert.equal(naviConfigResponse(new Request(request, { method: 'POST' }), key).status, 405);
});
