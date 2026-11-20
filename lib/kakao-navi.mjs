import { koreaPoint } from './geo.mjs';

// Only this intentionally public JavaScript key may be sent to the browser.
// Never fall back to the server's REST API key.
export function naviConfigResponse(request, javascriptKey) {
  if (request.method !== 'GET') return new Response(null, { status: 405, headers: { Allow: 'GET' } });
  const key = typeof javascriptKey === 'string' ? javascriptKey.trim() : '';
  return Response.json({ javascriptKey: /^[a-f0-9]{32}$/i.test(key) ? key : null }, {
    headers: { 'Cache-Control': 'no-store' },
  });
}

export function naviDestination(target) {
  if (!target || typeof target.name !== 'string' || !target.name.trim() || !koreaPoint(target.lat, target.lon)) return null;
  // WGS84 x = longitude, y = latitude. Let the app use the phone's current
  // position, not the possibly old/manual origin shown on the website.
  return { name: target.name.trim(), x: target.lon, y: target.lat, coordType: 'wgs84' };
}

export function startNavi(sdk, target) {
  const destination = naviDestination(target);
  if (!destination || !sdk?.isInitialized() || typeof sdk.Navi?.start !== 'function') {
    throw new Error('카카오내비 연결 정보와 목적지 좌표를 확인해 주세요.');
  }
  // Must run synchronously from a user click to preserve mobile app-launch permission.
  sdk.Navi.start(destination);
}
