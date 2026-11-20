import test from 'node:test';
import assert from 'node:assert/strict';
import { hospitalMapLink } from '../lib/geo.mjs';
const hospital = { name: '병원', lat: 37.49795, lon: 127.02763, address: '서울 강남구' };
test('nearby directions send both coordinates in Kakao latitude-longitude order', () => {
  const url = new URL(hospitalMapLink(hospital, { lat: 37.39529, lon: 127.11044 }).href);
  assert.equal(url.origin + url.pathname, 'https://m.map.kakao.com/scheme/route');
  assert.equal(url.searchParams.get('sp'), '37.39529,127.11044');
  assert.equal(url.searchParams.get('ep'), '37.49795,127.02763');
  assert.equal(url.searchParams.get('by'), 'car');
});
test('regional search or invalid origin preserves the destination-only link', () => {
  assert.equal(hospitalMapLink(hospital).href, hospitalMapLink(hospital, { lat: NaN, lon: 127 }).href);
  assert.match(hospitalMapLink(hospital).href, /\/link\/to\//);
});
test('missing hospital coordinates never create a route to an invented destination', () => {
  const link = hospitalMapLink({ ...hospital, lat: null }, { lat: 37.39529, lon: 127.11044 });
  assert.match(link.href, /\/link\/search\//);
});
