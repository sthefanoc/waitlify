export type HealthState = 'checking' | 'online' | 'offline';

export const HEALTH_ENDPOINT = '/api/health/';
export const HEALTH_TIMEOUT_MS = 5000;

export function isHealthyPayload(body: unknown): boolean {
  return typeof body === 'object' && body !== null && 'status' in body && body.status === 'ok';
}

export async function fetchBackendHealth(signal: AbortSignal): Promise<boolean> {
  const response = await fetch(HEALTH_ENDPOINT, {
    method: 'GET',
    headers: { Accept: 'application/json' },
    credentials: 'same-origin',
    signal,
  });

  if (!response.ok) {
    return false;
  }

  const body: unknown = await response.json();
  return isHealthyPayload(body);
}
