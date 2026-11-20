import { koreaPoint, kmBetween } from './geo.mjs';
import { readResources } from './bed-resources.mjs';

const root = 'https://apis.data.go.kr/B552657/';
const emergency = 'ErmctInfoInqireService/';
const clinic = 'HsptlAsembySearchService/';
const entities = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };

function field(xml, tag) {
  const match = xml.match(new RegExp('<' + tag + '(?:\\s[^>]*)?>([\\s\\S]*?)</' + tag + '>', 'i'));
  if (!match) return null;
  const raw = match[1].trim();
  if (!raw || /^(null|none|-)$/i.test(raw)) return null;
  if (raw.startsWith('<![CDATA[') && raw.endsWith(']]>')) return raw.slice(9, -3);
  return raw.replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos);/gi, (_, code) => {
    if (code[0] !== '#') return entities[code.toLowerCase()];
    const value = code[1].toLowerCase() === 'x' ? parseInt(code.slice(2), 16) : Number(code.slice(1));
    return value > 0 && value <= 0x10ffff ? String.fromCodePoint(value) : '';
  });
}

function number(xml, tag) {
  const value = field(xml, tag);
  return value !== null && /^-?\d+$/.test(value) && Number.isSafeInteger(Number(value)) ? Number(value) : null;
}

export function readPage(xml) {
  const code = field(xml, 'resultCode') ?? field(xml, 'returnReasonCode');
  if (!['00', '0'].includes(code)) throw new Error(code && /^\d{1,3}$/.test(code) ? 'NEMC_CODE_' + code : 'NEMC_RESPONSE');
  const total = number(xml, 'totalCount');
  const items = Array.from(xml.matchAll(/<item(?:\s[^>]*)?>([\s\S]*?)<\/item>/gi), match => match[1]);
  if (total === null || total < 0 || !/<\/response\s*>/i.test(xml)) {
    throw new Error('NEMC_RESPONSE');
  }
  return { items, total };
}

export function mergeHospitals(directory, availability) {
  const beds = new Map();
  for (const row of availability) {
    const id = field(row, 'hpid');
    if (!id) continue;
    const updated = field(row, 'hvidate');
    if (beds.has(id) && (beds.get(id).updated ?? '') >= (updated ?? '')) continue;
    beds.set(id, { er: number(row, 'hvec'), standard: number(row, 'hvs01'), icu: number(row, 'hvicc'), or: number(row, 'hvoc'), updated, resources: readResources(tag => field(row, tag)) });
  }
  return directory.flatMap(row => {
    const id = field(row, 'hpid');
    const name = field(row, 'dutyName');
    if (!id || !name) return [];
    const lat = Number(field(row, 'wgs84Lat') ?? field(row, 'latitude'));
    const lon = Number(field(row, 'wgs84Lon') ?? field(row, 'longitude'));
    const located = koreaPoint(lat, lon);
    return [{
      id, name, lat: located ? lat : null, lon: located ? lon : null,
      type: field(row, 'dutyEmclsName') ?? field(row, 'dutyDivNam') ?? field(row, 'dutyDivName'),
      address: field(row, 'dutyAddr'), phone: field(row, 'dutyTel3'), mainPhone: field(row, 'dutyTel1'),
      ...(beds.get(id) ?? { er: null, standard: null, icu: null, or: null, updated: null }),
    }];
  });
}

async function requestPage(key, path, params, page, count) {
  const url = new URL(path, root);
  url.search = new URLSearchParams({ ...params, serviceKey: key.trim(), pageNo: String(page), numOfRows: String(count) });
  let response;
  try {
    response = await fetch(url.href, { redirect: 'manual', signal: AbortSignal.timeout(12000) });
  } catch (error) {
    const message = error?.message ?? '';
    const reason = error?.name === 'TimeoutError' || error?.name === 'AbortError' ? 'NEMC_TIMEOUT' :
      /ssl|certificate|tls/i.test(message) ? 'NEMC_TLS' :
      /name resolution|enotfound|dns/i.test(message) ? 'NEMC_DNS' : 'NEMC_NETWORK';
    throw new Error(reason);
  }
  if (!response.ok) throw new Error('NEMC_HTTP_' + response.status);
  return readPage(await response.text());
}

async function allPages(key, path, params) {
  const first = await requestPage(key, path, params, 1, 100);
  if (!first.items.length) {
    if (first.total) throw new Error('NEMC_RESPONSE');
    return [];
  }
  const pages = Math.ceil(first.total / first.items.length);
  if (pages > 35) throw new Error('NEMC_LIMIT');
  const items = [...first.items];
  for (let page = 2; page <= pages; page += 2) {
    const batch = [requestPage(key, path, params, page, 100)];
    if (page < pages) batch.push(requestPage(key, path, params, page + 1, 100));
    for (const result of await Promise.all(batch)) items.push(...result.items);
  }
  return items;
}

async function nearbyPages(key, params) {
  const path = clinic + 'getHsptlMdcncLcinfoInqire';
  const first = await requestPage(key, path, params, 1, 100);
  if (!first.items.length && first.total) throw new Error('NEMC_RESPONSE');
  const totalPages = first.items.length ? Math.ceil(first.total / first.items.length) : 1;
  const pages = Math.min(totalPages, 35);
  const items = [...first.items];
  let partial = totalPages > pages;
  for (let page = 2; page <= pages; page += 2) {
    const batch = [requestPage(key, path, params, page, 100)];
    if (page < pages) batch.push(requestPage(key, path, params, page + 1, 100));
    const results = await Promise.allSettled(batch);
    for (const result of results) {
      if (result.status === 'fulfilled') {
        items.push(...result.value.items);
        if (!result.value.items.length) partial = true;
      } else partial = true;
    }
    if (results.some(result => result.status === 'rejected')) break;
  }
  if (items.length < first.total) partial = true;
  return { items, partial };
}

async function clinicSearch(key, url, address) {
  const { searchParams: params } = url;
  const keyword = (params.get('keyword') ?? '').trim();
  const specialty = params.get('specialty') ?? '';
  if (specialty && !/^D0(?:0[1-9]|1[0-9]|2[0-9]|34)$/.test(specialty)) throw new Error('NEMC_INPUT');
  const location = params.has('lat') && params.has('lon') ? { lat: Number(params.get('lat')), lon: Number(params.get('lon')) } : null;
  if (location && !koreaPoint(location.lat, location.lon)) throw new Error('NEMC_INPUT');
  const filter = { ...address, ...(keyword && { QN: keyword }), ...(specialty && { QD: specialty }), ORD: 'NAME' };
  const list = clinic + 'getHsptlMdcncListInfoInqire';
  if (location) {
    const nearest = await nearbyPages(key, { WGS84_LAT: String(location.lat), WGS84_LON: String(location.lon) });
    let partial = nearest.partial;
    let rows = mergeHospitals(nearest.items, []);
    const distance = row => row.lat === null ? Infinity : kmBetween(location, row);
    rows.sort((a, b) => distance(a) - distance(b));
    rows = rows.filter(row => distance(row) <= 5);
    let scope = null;
    if (specialty || keyword) {
      // The location endpoint does not support QD. Query the directory for districts
      // represented by the nearby results and then apply the radius to coordinates.
      const areas = new Map();
      for (const row of rows) {
        const match = row.address?.match(/^([^ ]+(?:시|도))\s+([^ ]+(?:시|군|구))(?:\s+([^ ]+구))?/);
        if (match) {
          const district = match[3] ? match[2] + ' ' + match[3] : match[2];
          areas.set(match[1] + '/' + district, { Q0: match[1], Q1: district });
        } else if (row.address?.startsWith('세종특별자치시 ')) areas.set('세종특별자치시', { Q0: '세종특별자치시' });
      }
      if (areas.size === 0 && address.Q0) areas.set(address.Q0, address);
      const areaList = [...areas.values()].slice(0, 5);
      if (areas.size > areaList.length) partial = true;
      scope = areaList.map(area => [area.Q0, area.Q1].filter(Boolean).join(' ')).join(' · ');
      const located = new Map(rows.map(row => [row.id, row]));
      const matches = [];
      for (const area of areaList) {
        const { Q0, Q1, ...criteria } = filter;
        matches.push(...await allPages(key, list, { ...criteria, ...area }));
      }
      rows = mergeHospitals(matches, []).map(row => row.lat === null && located.has(row.id) ? { ...row, lat: located.get(row.id).lat, lon: located.get(row.id).lon } : row);
    }
    const hospitals = [...new Map(rows.filter(row => distance(row) <= 5).map(row => [row.id, { ...row, distanceKm: distance(row) }])).values()]
      .sort((a, b) => a.distanceKm - b.distanceKm);
    return { hospitals, total: hospitals.length, scope, partial };
  }
  const page = Number(params.get('page') ?? '1');
  if (!Number.isInteger(page) || page < 1 || page > 10000) throw new Error('NEMC_INPUT');
  const result = await requestPage(key, list, filter, page, 20);
  return { hospitals: mergeHospitals(result.items, []), total: result.total };
}

const procedureLabels = [
  '심근경색 재관류 중재술', '뇌경색 재관류 중재술', '거미막하출혈 수술', '그 외 뇌출혈 수술',
  '흉부 대동맥 응급', '복부 대동맥 응급', '담낭질환', '담도 포함 질환', '비외상 복부 응급수술',
  '영유아 장중첩·장폐색', '성인 위장관 응급내시경', '영유아 위장관 응급내시경', '성인 기관지 응급내시경',
  '영유아 기관지 응급내시경', '저체중 출생아 집중치료', '응급 분만', '산과 수술', '부인과 수술',
  '중증화상 전문치료', '손가락·발가락 접합', '그 외 사지접합', '응급 혈액투석', '지속적 신대체요법',
  '정신과 응급 폐쇄병동 입원', '응급 안과 수술', '성인 영상의학 혈관중재', '영유아 영상의학 혈관중재',
];
const procedureCache = new Map();
const departmentCache = new Map();

async function cachedDetails(cache, cacheKey, ttl, load) {
  const hit = cache.get(cacheKey);
  if (hit && Date.now() < hit.expires) return hit.result;
  if (cache.size >= 800) cache.delete(cache.keys().next().value);
  const result = load();
  const entry = { expires: Date.now() + ttl, result };
  cache.set(cacheKey, entry);
  try {
    return await result;
  } catch (error) {
    if (cache.get(cacheKey) === entry) cache.delete(cacheKey);
    throw error;
  }
}

async function hospitalDetails(key, id, region, district) {
  const stage = region !== 'all' && { STAGE1: region, ...(district && { STAGE2: district }) };
  const [basic, capabilities] = await Promise.allSettled([
    cachedDetails(departmentCache, id, 3600000, async () => {
      const page = await requestPage(key, emergency + 'getEgytBassInfoInqire', { HPID: id }, 1, 1);
      const names = field(page.items[0] ?? '', 'dgidIdName') ?? '';
      return [...new Set(names.split(/[,，]/).map(name => name.trim()).filter(Boolean))];
    }),
    stage && cachedDetails(procedureCache, region + '/' + district, 60000, () =>
      allPages(key, emergency + 'getSrsillDissAceptncPosblInfoInqire', stage)),
  ]);
  const row = capabilities.status === 'fulfilled' && Array.isArray(capabilities.value) &&
    capabilities.value.find(item => (field(item, 'hpid') ?? field(item, 'dutyName')) === id);
  const procedures = row ? procedureLabels.map((name, i) => {
    const value = field(row, 'MKioskTy' + (i + 1));
    const status = ['Y', '가능'].includes(value) ? 'available' : ['N', '불가능', '불가'].includes(value) ? 'unavailable' : 'unknown';
    return { name, status, note: field(row, 'MKioskTy' + (i + 1) + 'Msg') };
  }) : [];
  if (basic.status === 'rejected' && (!stage || capabilities.status === 'rejected')) throw basic.reason;
  return { departments: basic.status === 'fulfilled' ? basic.value : [], procedures, partial: basic.status === 'rejected' || Boolean(stage && capabilities.status === 'rejected') };
}

const regionCache = new Map();
export async function nemcResponse(request, key) {
  const url = new URL(request.url);
  const json = (body, status = 200) => Response.json(body, { status, headers: { 'Cache-Control': 'no-store' } });
  if (request.method !== 'GET') return json({ error: '지원하지 않는 요청입니다.' }, 405);
  if (!key) return json({ error: '서버에 공공데이터 인증키가 설정되지 않았습니다.' }, 503);
  const region = (url.searchParams.get('region') ?? '').trim();
  const district = (url.searchParams.get('district') ?? '').trim();
  const keyword = (url.searchParams.get('keyword') ?? '').trim();
  if ((region !== 'all' && !/^[가-힣]{2,16}$/.test(region)) || (region === 'all' && district) || district.length > 35 || keyword.length > 50) return json({ error: '지역 또는 검색어를 확인해 주세요.' }, 400);
  const address = region === 'all' ? {} : district ? { Q0: region, Q1: district } : { Q0: region };
  try {
    if (url.searchParams.get('mode') === 'detail') {
      const id = url.searchParams.get('hpid') ?? '';
      if (!/^[A-Z][0-9]{7}$/.test(id)) throw new Error('NEMC_INPUT');
      return json(await hospitalDetails(key, id, region, district));
    }
    if (url.searchParams.get('mode') === 'clinic') {
      if (!url.searchParams.has('lat') && region === 'all' && !keyword && !url.searchParams.get('specialty')) return json({ error: '시·도, 진료과 또는 기관명을 선택해 주세요.' }, 400);
      return json({ ...await clinicSearch(key, url, address), checked: new Date().toISOString() });
    }
    const cacheKey = region + '/' + district;
    const hit = regionCache.get(cacheKey);
    if (hit && Date.now() - hit.saved < 45000) return json(hit.data);
    const [directory, availability] = await Promise.allSettled([
      allPages(key, emergency + 'getEgytListInfoInqire', address),
      allPages(key, emergency + 'getEmrrmRltmUsefulSckbdInfoInqire', region === 'all' ? {} : district ? { STAGE1: region, STAGE2: district } : { STAGE1: region }),
    ]);
    if (directory.status === 'rejected') throw directory.reason;
    const hospitals = mergeHospitals(directory.value, availability.status === 'fulfilled' ? availability.value : []);
    const data = { hospitals, total: hospitals.length, checked: new Date().toISOString(), partial: availability.status === 'rejected' };
    if (!data.partial) {
      if (regionCache.size >= 100) regionCache.delete(regionCache.keys().next().value);
      regionCache.set(cacheKey, { data, saved: Date.now() });
    }
    return json(data);
  } catch (error) {
    const reason = error instanceof Error && /^NEMC_[A-Z0-9_]+$/.test(error.message) ? error.message : 'NEMC_UNKNOWN';
    if (reason === 'NEMC_INPUT') return json({ error: '진료과, 페이지 또는 위치 값을 확인해 주세요.' }, 400);
    const message = reason === 'NEMC_TIMEOUT' ? '공공데이터 서버 응답이 지연되고 있습니다.' :
      reason === 'NEMC_CODE_30' ? '공공데이터포털이 인증키를 인식하지 못했습니다.' :
      '공공데이터를 불러오지 못했습니다. 잠시 후 다시 조회해 주세요.';
    return json({ error: message, reason }, 502);
  }
}
