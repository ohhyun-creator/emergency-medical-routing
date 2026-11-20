export const API_ORIGIN = 'https://goldentime119-emergency-woh.topbull1.chatgpt.site';
const paths = new Set(['/api/hospitals', '/api/routes', '/api/kakao-navi-config', '/api/facilities', '/api/assistant']);
export function apiUrl(input) {
  const url = new URL(input, API_ORIGIN);
  if (url.origin !== API_ORIGIN || !paths.has(url.pathname)) return null;
  return url.href;
}
export function nativeApiFetch(http, fallback) {
  return async (input, init = {}) => {
    const target = typeof input === 'string' ? apiUrl(input) : null;
    if (!target) return fallback(input, init);
    const assistant = new URL(target).pathname === '/api/assistant';
    const method = (init.method ?? 'GET').toUpperCase();
    if (!['GET', 'POST'].includes(method)) throw new Error('Unsupported API method');
    const signal = init.signal;
    signal?.throwIfAborted();
    return new Promise((resolve, reject) => {
      const abort = () => reject(new DOMException('Aborted', 'AbortError'));
      signal?.addEventListener('abort', abort, { once: true });
      Promise.resolve().then(() => {
        signal?.throwIfAborted();
        // Native HTTP does not supply the WebView Origin. This fixed transport
        // marker is not authentication; all credentials remain on the server.
        return http.request({ url: target, method, headers: { Accept: 'application/json', 'Content-Type': 'application/json', ...(assistant ? { Origin: 'https://localhost' } : {}) },
          ...(init.body ? { data: JSON.parse(String(init.body)) } : {}), responseType: 'json', connectTimeout: 15000, readTimeout: assistant ? 35000 : 20000 });
      }).then(result => {
        if (signal?.aborted) return;
        const body = typeof result.data === 'string' ? result.data : JSON.stringify(result.data);
        const headers = new Headers(result.headers);
        if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
        resolve(new Response(body, { status: result.status, headers }));
      }).catch(reject).finally(() => signal?.removeEventListener('abort', abort));
    });
  };
}
export function navigationUrl(target) {
  if (!target || typeof target.name !== 'string' || !target.name.trim() ||
      !Number.isFinite(target.lat) || !Number.isFinite(target.lon) || target.lat < 32.8 || target.lat > 39 || target.lon < 124 || target.lon > 132.2) throw new Error('Invalid navigation destination');
  return API_ORIGIN + '/navigate?' + new URLSearchParams({ name: target.name, lat: String(target.lat), lon: String(target.lon) });
}
