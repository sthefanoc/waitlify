import { describe, expect, it } from 'vitest';
import { mockApi, TEST_CSRF_TOKEN } from '../test/fake-api';
import {
  ApiError,
  apiRequest,
  CSRF_ENDPOINT,
  errorMessage,
  NETWORK_ERROR_MESSAGE,
  NetworkError,
  toApiError,
} from './api';

describe('apiRequest', () => {
  it('sends safe requests with the session cookie and without a CSRF round trip', async () => {
    const api = mockApi({ 'GET /api/thing/': { body: { value: 1 } } });

    await expect(apiRequest('/api/thing/')).resolves.toEqual({ value: 1 });

    expect(api.requests).toHaveLength(1);
    const [request] = api.requests;
    expect(request?.init).toMatchObject({
      method: 'GET',
      credentials: 'same-origin',
      cache: 'no-store',
      referrerPolicy: 'same-origin',
      body: null,
    });
    expect(request?.headers).not.toHaveProperty('X-CSRFToken');
  });

  it('fetches a CSRF token before an unsafe request and sends it as a header', async () => {
    const api = mockApi({ 'POST /api/thing/': { status: 201, body: { ok: true } } });

    await apiRequest('/api/thing/', { method: 'POST', body: { name: 'x' } });

    expect(api.requests.map((request) => `${request.method} ${request.url}`)).toEqual([
      `GET ${CSRF_ENDPOINT}`,
      'POST /api/thing/',
    ]);
    const mutation = api.callsTo('POST', '/api/thing/')[0];
    expect(mutation?.headers).toMatchObject({
      'X-CSRFToken': TEST_CSRF_TOKEN,
      'Content-Type': 'application/json',
      Accept: 'application/json',
    });
    expect(mutation?.body).toEqual({ name: 'x' });
    expect(mutation?.init?.credentials).toBe('same-origin');
  });

  it('requests a fresh token for every mutation because login rotates it', async () => {
    let issued = 0;
    const api = mockApi({
      'GET /api/auth/csrf/': () => {
        issued += 1;
        return { body: { csrf_token: `token-${String(issued)}` } };
      },
      'PATCH /api/thing/': { body: {} },
    });

    await apiRequest('/api/thing/', { method: 'PATCH', body: {} });
    await apiRequest('/api/thing/', { method: 'PATCH', body: {} });

    const tokens = api.callsTo('PATCH', '/api/thing/').map((r) => r.headers['X-CSRFToken']);
    expect(tokens).toEqual(['token-1', 'token-2']);
  });

  it('does not send the mutation when the CSRF token cannot be obtained', async () => {
    const api = mockApi({
      'GET /api/auth/csrf/': { status: 503, body: null },
      'POST /api/thing/': { body: {} },
    });

    await expect(apiRequest('/api/thing/', { method: 'POST' })).rejects.toBeInstanceOf(ApiError);
    expect(api.callsTo('POST', '/api/thing/')).toHaveLength(0);
  });

  it('rejects a malformed CSRF payload without sending the mutation', async () => {
    const api = mockApi({
      'GET /api/auth/csrf/': { body: { csrf_token: '' } },
      'POST /api/thing/': { body: {} },
    });

    await expect(apiRequest('/api/thing/', { method: 'POST' })).rejects.toBeInstanceOf(ApiError);
    expect(api.callsTo('POST', '/api/thing/')).toHaveLength(0);
  });

  it('returns undefined for 204 responses and omits the body when none is given', async () => {
    const api = mockApi({ 'POST /api/thing/': { status: 204 } });

    await expect(apiRequest('/api/thing/', { method: 'POST' })).resolves.toBeUndefined();
    const mutation = api.callsTo('POST', '/api/thing/')[0];
    expect(mutation?.init?.body).toBeNull();
    expect(mutation?.headers).not.toHaveProperty('Content-Type');
  });

  it('throws a typed ApiError with field errors for validation failures', async () => {
    mockApi({
      'POST /api/thing/': {
        status: 400,
        body: { email: ['Enter a valid email address.'], non_field_errors: ['Nope.'] },
      },
    });

    const error = await apiRequest('/api/thing/', { method: 'POST' }).catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    const apiError = error as ApiError;
    expect(apiError.status).toBe(400);
    expect(apiError.fieldErrors.email).toEqual(['Enter a valid email address.']);
    expect(apiError.nonFieldErrors).toEqual(['Nope.']);
    expect(apiError.message).toBe('Nope.');
  });

  it('wraps connection failures in a NetworkError', async () => {
    mockApi({
      'GET /api/thing/': () => {
        throw new TypeError('Failed to fetch');
      },
    });

    const error = await apiRequest('/api/thing/').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(NetworkError);
    expect(errorMessage(error)).toBe(NETWORK_ERROR_MESSAGE);
  });

  it('re-throws abort errors unchanged', async () => {
    const abort = new DOMException('The operation was aborted.', 'AbortError');
    mockApi({
      'GET /api/thing/': () => {
        throw abort;
      },
    });

    await expect(apiRequest('/api/thing/')).rejects.toBe(abort);
  });

  it('tolerates error responses without a JSON body', async () => {
    mockApi({ 'GET /api/thing/': { status: 502 } });

    const error = await apiRequest('/api/thing/').catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).message).toMatch(/something went wrong/i);
  });
});

describe('toApiError', () => {
  it('uses the DRF detail message', () => {
    const error = toApiError(403, { detail: 'CSRF Failed: CSRF token missing.' });
    expect(error.detail).toBe('CSRF Failed: CSRF token missing.');
    expect(error.message).toBe('CSRF Failed: CSRF token missing.');
  });

  it('treats a missing session as unauthenticated but not a CSRF failure', () => {
    expect(
      toApiError(403, { detail: 'Authentication credentials were not provided.' })
        .isUnauthenticated,
    ).toBe(true);
    expect(toApiError(401, {}).isUnauthenticated).toBe(true);
    expect(toApiError(403, { detail: 'CSRF Failed: CSRF token missing.' }).isUnauthenticated).toBe(
      false,
    );
    expect(toApiError(400, {}).isUnauthenticated).toBe(false);
  });

  it('explains throttling when the server gives no detail', () => {
    expect(toApiError(429, null).message).toMatch(/too many attempts/i);
    expect(toApiError(429, { detail: 'Request was throttled.' }).message).toBe(
      'Request was throttled.',
    );
  });

  it('never surfaces raw server error text for 5xx responses', () => {
    expect(toApiError(500, { detail: 'Traceback (most recent call last)' }).message).toMatch(
      /something went wrong/i,
    );
  });

  it('accepts a bare list of messages as non-field errors', () => {
    const error = toApiError(400, ['Invalid input.']);
    expect(error.nonFieldErrors).toEqual(['Invalid input.']);
    expect(error.message).toBe('Invalid input.');
  });

  it('ignores values that are not messages', () => {
    const error = toApiError(400, { nested: { deep: 1 }, count: 3 });
    expect(error.fieldErrors).toEqual({});
    expect(error.message).toMatch(/could not be completed/i);
  });
});
