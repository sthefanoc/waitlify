import { ApiError, apiRequest } from './api';

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
}

export interface Credentials {
  email: string;
  password: string;
}

export interface RegistrationInput extends Credentials {
  first_name: string;
  last_name: string;
}

export interface ProfileInput {
  first_name: string;
  last_name: string;
}

export interface PasswordChangeInput {
  current_password: string;
  new_password: string;
}

export interface PasswordResetConfirmInput {
  uid: string;
  token: string;
  new_password: string;
}

export const AUTH_ENDPOINTS = {
  register: '/api/auth/register/',
  login: '/api/auth/login/',
  logout: '/api/auth/logout/',
  me: '/api/auth/me/',
  passwordChange: '/api/auth/password/change/',
  passwordReset: '/api/auth/password/reset/',
  passwordResetConfirm: '/api/auth/password/reset/confirm/',
} as const;

const UNEXPECTED_RESPONSE = 'The server returned an unexpected response.';

export function isUser(value: unknown): value is User {
  if (typeof value !== 'object' || value === null) {
    return false;
  }
  const candidate = value as Record<string, unknown>;
  return (
    typeof candidate.id === 'string' &&
    typeof candidate.email === 'string' &&
    typeof candidate.first_name === 'string' &&
    typeof candidate.last_name === 'string'
  );
}

function asUser(value: unknown): User {
  if (!isUser(value)) {
    throw new ApiError(500, UNEXPECTED_RESPONSE, null, {});
  }
  return {
    id: value.id,
    email: value.email,
    first_name: value.first_name,
    last_name: value.last_name,
  };
}

function asDetail(value: unknown): string {
  if (
    typeof value === 'object' &&
    value !== null &&
    'detail' in value &&
    typeof value.detail === 'string'
  ) {
    return value.detail;
  }
  throw new ApiError(500, UNEXPECTED_RESPONSE, null, {});
}

/** Returns the signed-in user, or `null` when there is no valid session. */
export async function fetchCurrentUser(signal?: AbortSignal): Promise<User | null> {
  try {
    return asUser(await apiRequest(AUTH_ENDPOINTS.me, signal ? { signal } : {}));
  } catch (error) {
    if (error instanceof ApiError && error.isUnauthenticated) {
      return null;
    }
    throw error;
  }
}

export async function login(credentials: Credentials): Promise<User> {
  return asUser(await apiRequest(AUTH_ENDPOINTS.login, { method: 'POST', body: credentials }));
}

/** Always resolves with the server's generic acknowledgement; never signs the caller in. */
export async function register(input: RegistrationInput): Promise<string> {
  return asDetail(await apiRequest(AUTH_ENDPOINTS.register, { method: 'POST', body: input }));
}

export async function logout(): Promise<void> {
  await apiRequest(AUTH_ENDPOINTS.logout, { method: 'POST' });
}

export async function updateProfile(input: ProfileInput): Promise<User> {
  return asUser(await apiRequest(AUTH_ENDPOINTS.me, { method: 'PATCH', body: input }));
}

export async function changePassword(input: PasswordChangeInput): Promise<void> {
  await apiRequest(AUTH_ENDPOINTS.passwordChange, { method: 'POST', body: input });
}

/** Always resolves with the server's generic acknowledgement. */
export async function requestPasswordReset(email: string): Promise<string> {
  return asDetail(
    await apiRequest(AUTH_ENDPOINTS.passwordReset, { method: 'POST', body: { email } }),
  );
}

export async function confirmPasswordReset(input: PasswordResetConfirmInput): Promise<void> {
  await apiRequest(AUTH_ENDPOINTS.passwordResetConfirm, { method: 'POST', body: input });
}
