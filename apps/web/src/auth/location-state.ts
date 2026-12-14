/** Router state carried to the sign-in page. Only produced by this app's own navigation. */
export interface AuthLocationState {
  from?: string;
  notice?: string;
  email?: string;
}

export function readAuthState(state: unknown): AuthLocationState {
  if (typeof state !== 'object' || state === null) {
    return {};
  }
  const record = state as Record<string, unknown>;
  const result: AuthLocationState = {};
  if (typeof record.from === 'string') {
    result.from = record.from;
  }
  if (typeof record.notice === 'string') {
    result.notice = record.notice;
  }
  if (typeof record.email === 'string') {
    result.email = record.email;
  }
  return result;
}
