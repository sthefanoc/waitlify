import { describe, expect, it } from 'vitest';
import { mockApi, TEST_CSRF_TOKEN, testUser, UNAUTHENTICATED } from '../test/fake-api';
import { ApiError } from './api';
import {
  AUTH_ENDPOINTS,
  changePassword,
  confirmPasswordReset,
  fetchCurrentUser,
  isUser,
  login,
  logout,
  register,
  requestPasswordReset,
  updateProfile,
} from './auth-api';

describe('fetchCurrentUser', () => {
  it('returns the signed-in user', async () => {
    mockApi({ 'GET /api/auth/me/': { body: testUser } });
    await expect(fetchCurrentUser()).resolves.toEqual(testUser);
  });

  it('returns null when there is no session', async () => {
    mockApi({ 'GET /api/auth/me/': UNAUTHENTICATED });
    await expect(fetchCurrentUser()).resolves.toBeNull();
  });

  it('propagates server failures instead of treating them as signed out', async () => {
    mockApi({ 'GET /api/auth/me/': { status: 500, body: null } });
    await expect(fetchCurrentUser()).rejects.toBeInstanceOf(ApiError);
  });

  it('rejects a payload that is not a user', async () => {
    mockApi({ 'GET /api/auth/me/': { body: { id: 1, email: 'x' } } });
    await expect(fetchCurrentUser()).rejects.toBeInstanceOf(ApiError);
  });

  it('drops unexpected extra properties', async () => {
    mockApi({ 'GET /api/auth/me/': { body: { ...testUser, is_staff: true } } });
    await expect(fetchCurrentUser()).resolves.toEqual(testUser);
  });
});

describe('mutations', () => {
  it.each([
    ['login', () => login({ email: 'a@b.co', password: 'pw' }), AUTH_ENDPOINTS.login],
    [
      'register',
      () => register({ email: 'a@b.co', password: 'pw', first_name: '', last_name: '' }),
      AUTH_ENDPOINTS.register,
    ],
    ['logout', () => logout(), AUTH_ENDPOINTS.logout],
    [
      'changePassword',
      () => changePassword({ current_password: 'a', new_password: 'b' }),
      AUTH_ENDPOINTS.passwordChange,
    ],
    ['requestPasswordReset', () => requestPasswordReset('a@b.co'), AUTH_ENDPOINTS.passwordReset],
    [
      'confirmPasswordReset',
      () => confirmPasswordReset({ uid: 'u', token: 't', new_password: 'p' }),
      AUTH_ENDPOINTS.passwordResetConfirm,
    ],
  ])('%s posts to its endpoint with a fresh CSRF token', async (_name, call, endpoint) => {
    const api = mockApi({
      [`POST ${AUTH_ENDPOINTS.login}`]: { body: testUser },
      [`POST ${AUTH_ENDPOINTS.register}`]: { status: 202, body: { detail: 'Received.' } },
      [`POST ${AUTH_ENDPOINTS.logout}`]: { status: 204 },
      [`POST ${AUTH_ENDPOINTS.passwordChange}`]: { status: 204 },
      [`POST ${AUTH_ENDPOINTS.passwordReset}`]: { status: 202, body: { detail: 'Sent.' } },
      [`POST ${AUTH_ENDPOINTS.passwordResetConfirm}`]: { status: 204 },
    });

    await call();

    expect(api.requests[0]?.url).toBe('/api/auth/csrf/');
    expect(api.callsTo('POST', endpoint)[0]?.headers['X-CSRFToken']).toBe(TEST_CSRF_TOKEN);
  });

  it('updateProfile sends only the name fields with PATCH', async () => {
    const updated = { ...testUser, first_name: 'Grace' };
    const api = mockApi({ 'PATCH /api/auth/me/': { body: updated } });

    await expect(updateProfile({ first_name: 'Grace', last_name: 'Lovelace' })).resolves.toEqual(
      updated,
    );
    expect(api.callsTo('PATCH', '/api/auth/me/')[0]?.body).toEqual({
      first_name: 'Grace',
      last_name: 'Lovelace',
    });
  });

  it('register resolves with the generic acknowledgement', async () => {
    mockApi({
      'POST /api/auth/register/': {
        status: 202,
        body: { detail: 'Registration received. Check your email for next steps.' },
      },
    });
    await expect(
      register({ email: 'a@b.co', password: 'pw', first_name: '', last_name: '' }),
    ).resolves.toBe('Registration received. Check your email for next steps.');
  });

  it('login surfaces the server credential error', async () => {
    mockApi({
      'POST /api/auth/login/': {
        status: 400,
        body: { non_field_errors: ['Unable to sign in with the provided email and password.'] },
      },
    });
    await expect(login({ email: 'a@b.co', password: 'x' })).rejects.toThrow(
      'Unable to sign in with the provided email and password.',
    );
  });
});

describe('isUser', () => {
  it.each([null, 'user', {}, { ...testUser, id: 7 }, { ...testUser, email: null }])(
    'rejects %j',
    (value) => {
      expect(isUser(value)).toBe(false);
    },
  );

  it('accepts the documented shape', () => {
    expect(isUser(testUser)).toBe(true);
  });
});
