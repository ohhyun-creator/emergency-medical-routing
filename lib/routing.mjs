import { koreaPoint } from './geo.mjs';

const isPoint = point => point && koreaPoint(point.lat, point.lon);
const coordinate = point => point.lon.toFixed(6) + ',' + point.lat.toFixed(6);

async function directions(key, origin, target) {
  const url = new URL('https://apis-navi.kakaomobility.com/v1/directions');
  url.search = new URLSearchParams({ origin: coordinate(origin), destination: coordinate(target), priority: 'TIME' });
  let response;
  try {
    response = await fetch(url.href, { headers: { Authorization: 'KakaoAK ' + key.trim() }, redirect: 'manual', signal: AbortSignal.timeout(10000) });
  } catch (error) {
    throw new Error(['TimeoutError', 'AbortError'].includes(error?.name) ? 'TIMEOUT' : 'NETWORK');
  }
  if (!response.ok) throw new Error(response.status === 401 || response.status === 403 ? 'AUTH' : 'HTTP_' + response.status);
  const data = await response.json().catch(() => { throw new Error('RESPONSE_FORMAT'); });
  const route = data.routes?.[0];
  if (route && Number(route.result_code) !== 0) throw new Error('NO_ROUTE');
  if (!route || !Number.isFinite(route.summary?.duration) || !Number.isFinite(route.summary?.distance)) throw new Error('NO_ROUTE');
  const line = [];
  for (const section of route.sections ?? []) {
    for (const road of section.roads ?? []) {
      const points = road.vertexes ?? [];
      for (let i = 0; i + 1 < points.length; i += 2) {
        const [lon, lat] = [points[i], points[i + 1]];
        if (koreaPoint(lat, lon)) line.push([lat, lon]);
      }
    }
  }
  if (line.length < 2) throw new Error('NO_ROUTE');
  return { id: target.id, name: target.name, seconds: route.summary.duration, meters: route.summary.distance, line };
}

export async function routeResponse(request, key) {
  const json = (data, status = 200) => Response.json(data, { status, headers: { 'Cache-Control': 'no-store' } });
  if (request.method !== 'POST') return json({ error: '지원하지 않는 요청입니다.' }, 405);
  if (!key) return json({ error: '카카오모빌리티 REST API 키가 서버에 설정되면 교통 경로를 조회할 수 있습니다.' }, 503);
  let data;
  try { data = await request.json(); } catch { return json({ error: '경로 요청을 확인해 주세요.' }, 400); }
  const { origin, targets } = data ?? {};
  if (!isPoint(origin) || !Array.isArray(targets) || targets.length < 1 || targets.length > 3 ||
      !targets.every(target => isPoint(target) && typeof target.id === 'string' && target.id.length <= 32 &&
        typeof target.name === 'string' && target.name.length <= 100)) {
    return json({ error: '한국 내 출발지와 최대 3개 목적지를 선택해 주세요.' }, 400);
  }
  const attempts = await Promise.allSettled(targets.map(target => directions(key, origin, target)));
  const routes = attempts.flatMap(attempt => attempt.status === 'fulfilled' ? [attempt.value] : []).sort((a, b) => a.seconds - b.seconds);
  if (!routes.length) {
    const codes = attempts.map(attempt => attempt.status === 'rejected' ? attempt.reason?.message : '');
    const reason = codes.includes('AUTH') ? 'AUTH' : codes.includes('TIMEOUT') ? 'TIMEOUT' :
      codes.includes('NETWORK') ? 'NETWORK' : codes.every(code => code === 'NO_ROUTE') ? 'NO_ROUTE' :
      codes.find(code => typeof code === 'string' && /^HTTP_\d{3}$/.test(code)) ?? 'RESPONSE_FORMAT';
    const error = reason === 'NO_ROUTE' ? '선택한 두 지점 사이에 자동차 경로가 반환되지 않았습니다.' :
      '카카오모빌리티 경로 조회에 실패했습니다. 병원 목록은 계속 볼 수 있습니다.';
    return json({ error, reason }, 502);
  }
  return json({ routes, checked: new Date().toISOString(), failed: attempts.length - routes.length });
}
