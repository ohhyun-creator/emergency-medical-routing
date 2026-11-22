const upstream = new URL('https://goldentime119-emergency-woh.topbull1.chatgpt.site/api/assistant');
const projectHost = /^(?:deploy-preview-[1-9]\d*--)?goldentime119-emergency\.netlify\.app$/;
const responseHeaders = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
};
const error = (message, status) => Response.json({ error: message }, { status, headers: responseHeaders });

export default async function forwardAssistant(request) {
  const site = new URL(request.url);
  if (site.protocol !== 'https:' || !projectHost.test(site.host)) return error('이 사이트에서 다시 요청해 주세요.', 403);
  if (request.method !== 'GET' && request.method !== 'POST') return error('허용되지 않은 요청입니다.', 405);

  const options = { method: request.method, redirect: 'manual', signal: AbortSignal.timeout(28000) };
  if (request.method === 'POST') {
    // Authorize the browser on this origin before sending a same-origin request upstream.
    if (request.headers.get('Origin') !== site.origin) return error('이 사이트에서 다시 요청해 주세요.', 403);
    const type = request.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase();
    if (type !== 'application/json') return error('잘못된 요청 형식입니다.', 415);
    const body = await request.arrayBuffer().catch(() => null);
    if (!body) return error('요청을 읽을 수 없습니다.', 400);
    if (body.byteLength > 64000) return error('대화가 너무 깁니다. 새 대화를 시작해 주세요.', 413);
    options.body = body;
    options.headers = { 'Content-Type': 'application/json', Origin: upstream.origin };
  }

  try {
    const response = await fetch(upstream, options);
    if (!response.headers.get('Content-Type')?.startsWith('application/json')) {
      return error('AI 연결에 문제가 있습니다. 사용 안내를 이용하거나 잠시 후 다시 시도해 주세요.', 502);
    }
    return new Response(response.body, { status: response.status, headers: responseHeaders });
  } catch {
    return error('AI 응답을 받지 못했습니다. 잠시 후 다시 시도해 주세요.', 502);
  }
}
