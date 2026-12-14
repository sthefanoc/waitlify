import { describe, expect, it } from 'vitest';
import { DEFAULT_AUTHENTICATED_PATH, safeRedirectPath } from './redirect';

describe('safeRedirectPath', () => {
  it.each(['/settings', '/dashboard?tab=1', '/settings#password'])('keeps %s', (path) => {
    expect(safeRedirectPath(path)).toBe(path);
  });

  it.each([
    undefined,
    null,
    42,
    '',
    'settings',
    'https://evil.example/',
    '//evil.example/path',
    '/\\evil.example',
    'javascript:alert(1)',
    '/settings\n',
    '/login',
    '/login?next=/x',
    '/register',
    '/forgot-password',
    '/reset-password/abc/def',
  ])('falls back to the dashboard for %j', (candidate) => {
    expect(safeRedirectPath(candidate)).toBe(DEFAULT_AUTHENTICATED_PATH);
  });
});
