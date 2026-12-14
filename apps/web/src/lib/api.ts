/**
 * Centralized HTTP client for the Waitlify API.
 *
 * - Every request uses the session cookie (`credentials: 'same-origin'`).
 * - Every unsafe request first calls `GET /api/auth/csrf/` and sends the fresh token in
 *   `X-CSRFToken`. Login rotates the token, so it is never cached between mutations.
 * - Responses are never cached by the browser (`cache: 'no-store'`).
 * - `referrerPolicy: 'same-origin'` keeps the `Origin` header Django's CSRF check needs
 *   while never sending the page URL to another origin, even if a page overrides the
 *   document referrer policy.
 */

export const CSRF_ENDPOINT = '/api/auth/csrf/';

export type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export type FieldErrors = Readonly<Partial<Record<string, readonly string[]>>>;

export interface RequestOptions {
  method?: HttpMethod;
  body?: unknown;
  signal?: AbortSignal;
}

const SAFE_METHODS: ReadonlySet<HttpMethod> = new Set<HttpMethod>(['GET']);

export const NETWORK_ERROR_MESSAGE =
  'We could not reach Waitlify. Check your connection and try again.';
const THROTTLED_MESSAGE = 'Too many attempts. Please wait a while and try again.';
const SERVER_ERROR_MESSAGE = 'Something went wrong on our side. Please try again shortly.';
const GENERIC_ERROR_MESSAGE = 'The request could not be completed. Please try again.';

/** The API answered with a non-2xx status. */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: string | null;
  readonly fieldErrors: FieldErrors;

  constructor(status: number, message: string, detail: string | null, fieldErrors: FieldErrors) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.fieldErrors = fieldErrors;
  }

  /** Errors under `non_field_errors`, the DRF key for cross-field validation failures. */
  get nonFieldErrors(): readonly string[] {
    return this.fieldErrors.non_field_errors ?? [];
  }

  /** True when the server rejected the request because no valid session was present. */
  get isUnauthenticated(): boolean {
    return (
      this.status === 401 ||
      (this.status === 403 && !(this.detail ?? '').toLowerCase().startsWith('csrf failed'))
    );
  }
}

/** The request never produced an HTTP response (offline, DNS, CORS, server down). */
export class NetworkError extends Error {
  constructor() {
    super(NETWORK_ERROR_MESSAGE);
    this.name = 'NetworkError';
  }
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError';
}

function toMessages(value: unknown): string[] | null {
  if (typeof value === 'string') {
    return [value];
  }
  if (Array.isArray(value) && value.every((item): item is string => typeof item === 'string')) {
    return value;
  }
  return null;
}

/** Converts a DRF error payload into a typed {@link ApiError}. */
export function toApiError(status: number, body: unknown): ApiError {
  let detail: string | null = null;
  const fieldErrors: Record<string, readonly string[]> = {};

  if (typeof body === 'object' && body !== null && !Array.isArray(body)) {
    for (const [key, value] of Object.entries(body)) {
      if (key === 'detail') {
        detail = typeof value === 'string' ? value : null;
        continue;
      }
      const messages = toMessages(value);
      if (messages && messages.length > 0) {
        fieldErrors[key] = messages;
      }
    }
  } else {
    const messages = toMessages(body);
    if (messages?.[0] !== undefined) {
      fieldErrors.non_field_errors = messages;
    }
  }

  let fallback = GENERIC_ERROR_MESSAGE;
  if (status === 429) {
    fallback = THROTTLED_MESSAGE;
  } else if (status >= 500) {
    fallback = SERVER_ERROR_MESSAGE;
  }

  const message = detail ?? fieldErrors.non_field_errors?.[0] ?? fallback;
  return new ApiError(status, status >= 500 ? SERVER_ERROR_MESSAGE : message, detail, fieldErrors);
}

async function readBody(response: Response): Promise<unknown> {
  if (response.status === 204) {
    return undefined;
  }
  try {
    return (await response.json()) as unknown;
  } catch {
    return null;
  }
}

async function send(path: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(path, {
      ...init,
      credentials: 'same-origin',
      cache: 'no-store',
      referrerPolicy: 'same-origin',
    });
  } catch (error) {
    if (isAbortError(error)) {
      throw error;
    }
    throw new NetworkError();
  }
}

/** Requests a fresh CSRF token. Called before every unsafe request. */
export async function fetchCsrfToken(signal?: AbortSignal): Promise<string> {
  const body = await apiRequest(CSRF_ENDPOINT, signal ? { signal } : {});
  if (
    typeof body === 'object' &&
    body !== null &&
    'csrf_token' in body &&
    typeof body.csrf_token === 'string' &&
    body.csrf_token.length > 0
  ) {
    return body.csrf_token;
  }
  throw new ApiError(500, SERVER_ERROR_MESSAGE, null, {});
}

/**
 * Performs an API request and returns the parsed JSON body (`undefined` for 204).
 * Throws {@link ApiError} for non-2xx responses and {@link NetworkError} when the server
 * cannot be reached. Abort errors are re-thrown unchanged.
 */
export async function apiRequest(path: string, options: RequestOptions = {}): Promise<unknown> {
  const method = options.method ?? 'GET';
  const signal = options.signal ?? null;
  const headers: Record<string, string> = { Accept: 'application/json' };

  if (!SAFE_METHODS.has(method)) {
    headers['X-CSRFToken'] = await fetchCsrfToken(options.signal);
  }

  let body: string | null = null;
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(options.body);
  }

  const response = await send(path, { method, headers, body, signal });
  const payload = await readBody(response);

  if (!response.ok) {
    throw toApiError(response.status, payload);
  }
  return payload;
}

/** Returns a user-facing message for any error thrown by the client. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError || error instanceof NetworkError) {
    return error.message;
  }
  return GENERIC_ERROR_MESSAGE;
}

export async function downloadCsv(path: string, filters: unknown, signal: AbortSignal) {
  const response = await send(path, {
    method: 'POST',
    signal,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': await fetchCsrfToken(signal) },
    body: JSON.stringify(filters),
  });
  if (!response.ok || !response.headers.get('Content-Type')?.startsWith('text/csv'))
    throw new Error('Export failed');
  const blob = await response.blob();
  signal.throwIfAborted();
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = 'leads.csv';
  link.click();
  setTimeout(() => {
    URL.revokeObjectURL(link.href);
  }, 30000);
}
