import { test } from 'node:test';
import assert from 'node:assert/strict';
import { careEvidence, careOptions, allResourceOptions, resourceText, requirementKey, careDetailUrl } from '../lib/crew-care.mjs';
import { resourceCondition, resourceValue, selectCandidates, canStartTransfer } from '../lib/crew-transport.mjs';
import { resourceGroups } from '../lib/bed-resources.mjs';

const now = Date.parse('2026-11-15T01:00:00+09:00');
const h = { id: 'A1100001', name: '병원', lat: 37.57, lon: 127, updated: '20261115005900', er: 2,
 resources: { hvctayn: { value: true }, hvmriayn: { value: false }, hv32: { value: null, standard: 10 } } };
test('expanded choices use upstream resource keys with distinct equipment, count and missing displays', () => {
  const known = new Set(resourceGroups.flatMap(([, rows]) => rows.map(([key]) => key)));
  assert.equal(new Set(allResourceOptions.map(([key]) => key)).size, allResourceOptions.length);
  for (const [key, label] of allResourceOptions) { assert.ok(known.has(key)); assert.equal(typeof label, 'string'); }
  assert.equal(resourceText(true), '가능으로 등록');
  assert.equal(resourceText(false), '불가로 등록');
  assert.equal(resourceText(0), '0');
  assert.equal(resourceText(-1), '-1');
  assert.equal(resourceText(null), '미확인');
  assert.equal(resourceValue(h, 'hv32'), null); // baseline capacity is not availability
});
test('new resource filters preserve unknown hospitals, reject zero/negative flags and stale equipment claims', () => {
  assert.equal(resourceCondition(h, ['hvctayn'], now), 'met');
  assert.equal(resourceCondition(h, ['hvmriayn'], now), 'not-met');
  assert.equal(resourceCondition(h, ['hv32'], now), 'unknown');
  assert.equal(resourceCondition({ ...h, updated: '20261114010000' }, ['hvctayn'], now), 'unknown');
  const rows = selectCandidates([h], { lat: 37.57, lon: 127 }, ['hv32'], now);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].condition, 'unknown');
});
test('registered departments and one procedure never imply overall clinical suitability', () => {
  const [stroke] = careEvidence({ departments: ['신경과'], procedures: [{ name: '뇌경색 재관류 중재술', status: 'available' }, { name: '그 외 뇌출혈 수술', status: 'unavailable', note: '재확인' }] }, ['stroke']);
  assert.deepEqual(stroke.registeredDepartments, ['신경과']);
  assert.deepEqual(stroke.items.map(item => item.status), ['available', 'unknown', 'unavailable']);
  assert.equal(stroke.items[2].note, '재확인');
  assert.equal('status' in stroke, false);
  const missing = careEvidence(undefined, careOptions.map(option => option.key));
  assert.ok(missing.every(option => option.items.every(item => item.status === 'unknown')));
  assert.deepEqual(missing.find(option => option.key === 'trauma').items, []);
});
test('changing clinical requirements invalidates previous manual acceptance even if beds are unchanged', () => {
  const key = requirementKey(['hvec', 'hvctayn'], ['stroke']);
  assert.equal(key, requirementKey(['hvctayn', 'hvec', 'hvec'], ['stroke']));
  const record = { hospitalId: h.id, status: 'accepted', requirements: key, demo: false, at: now };
  assert.equal(canStartTransfer(h, { id: h.id }, record, key, false), true);
  assert.equal(canStartTransfer(h, { id: h.id }, record, requirementKey(['hvec', 'hvctayn'], ['cardiac']), false), false);
  assert.equal(canStartTransfer(h, { id: h.id }, record, requirementKey(['hvec'], ['stroke']), false), false);
});
test('detail queries preserve administrative scope and normalize API combined Gwangju region', () => {
  const params = address => new URL(careDetailUrl({ ...h, address }), 'https://example.com').searchParams;
  assert.equal(params('서울특별시 종로구 대학로').get('district'), '종로구');
  assert.equal(params('경기 성남시 분당구').get('district'), '성남시 분당구');
  assert.equal(params('광주광역시 광산구').get('region'), '전남광주통합특별시');
  assert.equal(params('경기도 광주시').get('region'), '경기도');
  assert.equal(params(null).get('region'), 'all');
  assert.equal(params(null).get('district'), '');
});
