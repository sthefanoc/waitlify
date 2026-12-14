export const DEFAULT_AUTHENTICATED_PATH = '/dashboard';

const AUTH_ONLY_PREFIXES = ['/login', '/register', '/forgot-password', '/reset-password'];

/**
 * Returns `candidate` only when it is a same-origin, in-app path that is safe to send a
 * user to after signing in. Anything else (absolute URLs, protocol-relative `//host`
 * paths, backslash tricks, auth pages) falls back to the dashboard.
 */
export function safeRedirectPath(candidate: unknown): string {
  if (typeof candidate !== 'string' || !candidate.startsWith('/')) {
    return DEFAULT_AUTHENTICATED_PATH;
  }
  const hasControlCharacter = Array.from(candidate).some((char) => char.charCodeAt(0) < 0x20);
  if (candidate.startsWith('//') || candidate.includes('\\') || hasControlCharacter) {
    return DEFAULT_AUTHENTICATED_PATH;
  }
  const pathname = candidate.split(/[?#]/, 1)[0] ?? '';
  if (
    AUTH_ONLY_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`))
  ) {
    return DEFAULT_AUTHENTICATED_PATH;
  }
  return candidate;
}
