import { vi } from 'vitest';
import type { User } from '../lib/auth-api';

export interface RecordedRequest {
  method: string;
  url: string;
  headers: Record<string, string>;
  body: unknown;
  init: RequestInit | undefined;
}

export interface FakeReply {
  status?: number;
  body?: unknown;
}

export type RouteHandler =
  FakeReply | ((request: RecordedRequest) => FakeReply | Promise<FakeReply>);

export const TEST_CSRF_TOKEN = 'test-csrf-token';

export const testUser: User = {
  id: '6f1c7a2e-3b8d-4c1e-9a55-0d2f4e6b8a10',
  email: 'ada@example.com',
  first_name: 'Ada',
  last_name: 'Lovelace',
};

export const UNAUTHENTICATED: FakeReply = {
  status: 403,
  body: { detail: 'Authentication credentials were not provided.' },
};

export const AUTHENTICATED: FakeReply = { body: testUser };

/** Minimal `Response` stand-in; the API client only reads `ok`, `status` and `json()`. */
export function fakeResponse({ status = 200, body }: FakeReply): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: () =>
      body === undefined
        ? Promise.reject(new SyntaxError('Unexpected end of JSON input'))
        : Promise.resolve(body),
  } as Response;
}

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === 'string') {
    return input;
  }
  return input instanceof URL ? input.href : input.url;
}

/**
 * Stubs `fetch` with an in-memory API keyed by `"METHOD /path/"`. Unknown routes answer
 * 404. Defaults: a CSRF token, an anonymous `/me`, and a healthy backend.
 */
export function mockApi(overrides: Record<string, RouteHandler> = {}) {
  const routes: Record<string, RouteHandler> = {
    'GET /api/auth/csrf/': { body: { csrf_token: TEST_CSRF_TOKEN } },
    'GET /api/auth/me/': UNAUTHENTICATED,
    'GET /api/health/': { body: { status: 'ok' } },
    ...overrides,
  };
  const requests: RecordedRequest[] = [];

  const fetchMock = vi.fn<typeof fetch>(async (input, init) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    const url = urlOf(input);
    const headers = { ...(init?.headers as Record<string, string> | undefined) };
    const body: unknown =
      typeof init?.body === 'string' ? (JSON.parse(init.body) as unknown) : undefined;
    const request: RecordedRequest = { method, url, headers, body, init };
    requests.push(request);

    const handler = routes[`${method} ${url}`];
    if (handler === undefined) {
      return fakeResponse({ status: 404, body: { detail: 'Not found.' } });
    }
    return fakeResponse(typeof handler === 'function' ? await handler(request) : handler);
  });
  vi.stubGlobal('fetch', fetchMock);

  return {
    fetchMock,
    requests,
    callsTo(method: string, url: string): RecordedRequest[] {
      return requests.filter((request) => request.method === method && request.url === url);
    },
  };
}

export function deferred<T>() {
  let resolve: (value: T) => void = () => undefined;
  const promise = new Promise<T>((settle) => {
    resolve = settle;
  });
  return { promise, resolve };
}
