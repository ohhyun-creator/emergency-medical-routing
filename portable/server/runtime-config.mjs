// Prefer an explicit domain; otherwise use the HTTPS URL assigned by Render.
export function publicOrigin(env) {
  const origin = env.PUBLIC_ORIGIN ?? env.RENDER_EXTERNAL_URL ?? 'http://localhost:3000';
  const parsed = new URL(origin);
  if (!['http:', 'https:'].includes(parsed.protocol) || parsed.origin !== origin) {
    throw Error('PUBLIC_ORIGIN must be an origin without trailing slash');
  }
  return origin;
}
