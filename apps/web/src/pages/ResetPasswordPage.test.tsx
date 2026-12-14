import { screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { mockApi, TEST_CSRF_TOKEN } from '../test/fake-api';
import { renderRoute } from '../test/render';
import { RESET_SUCCESS_NOTICE } from './ResetPasswordPage';

const UID = 'MTIzNDU2';
const TOKEN = 'c8k2qf-0123456789abcdef0123456789abcdef';
const LINK = `/reset-password/${UID}/${TOKEN}`;
const INVALID_LINK = 'The password reset link is invalid or has expired.';

function referrerMeta(): HTMLMetaElement | null {
  return document.head.querySelector<HTMLMetaElement>('meta[name="referrer"]');
}

describe('ResetPasswordPage', () => {
  it('removes the uid and token from the URL as soon as the page opens', async () => {
    mockApi();
    const { router } = renderRoute(LINK);

    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/reset-password');
    });
    // Replaced, not pushed: going back cannot reveal the token.
    expect(router.state.historyAction).toBe('REPLACE');
    expect(screen.getByRole('heading', { name: 'Choose a new password' })).toBeInTheDocument();
    expect(document.body.innerHTML).not.toContain(TOKEN);
    expect(document.title).not.toContain(TOKEN);
  });

  it('disables the referrer while mounted and restores it afterwards', async () => {
    mockApi();
    const { router, unmount } = renderRoute(LINK);

    expect(referrerMeta()?.content).toBe('no-referrer');
    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/reset-password');
    });
    unmount();
    expect(referrerMeta()).toBeNull();
  });

  it('submits the captured link values with a CSRF token, then asks the user to sign in', async () => {
    const api = mockApi({ 'POST /api/auth/password/reset/confirm/': { status: 204 } });
    const { router, user } = renderRoute(LINK);
    await waitFor(() => {
      expect(router.state.location.pathname).toBe('/reset-password');
    });

    await user.type(screen.getByLabelText('New password'), 'a-brand-new-passphrase');
    await user.type(screen.getByLabelText('Confirm new password'), 'a-brand-new-passphrase');
    await user.click(screen.getByRole('button', { name: 'Reset password' }));

    expect(await screen.findByRole('heading', { name: 'Sign in to Waitlify' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
    expect(screen.getByRole('status')).toHaveTextContent(RESET_SUCCESS_NOTICE);

    const [call] = api.callsTo('POST', '/api/auth/password/reset/confirm/');
    expect(call?.headers['X-CSRFToken']).toBe(TEST_CSRF_TOKEN);
    expect(call?.body).toEqual({ uid: UID, token: TOKEN, new_password: 'a-brand-new-passphrase' });
    // The API client pins a referrer policy that never exposes the page URL cross-origin.
    expect(call?.init?.referrerPolicy).toBe('same-origin');
    // No request was made while the token was still in the address bar.
    expect(api.requests.every((request) => !request.url.includes(TOKEN))).toBe(true);
  });

  it('shows an invalid or expired link error with a way to request a new one', async () => {
    mockApi({
      'POST /api/auth/password/reset/confirm/': {
        status: 400,
        body: { non_field_errors: [INVALID_LINK] },
      },
    });
    const { user } = renderRoute(LINK);

    await user.type(await screen.findByLabelText('New password'), 'a-brand-new-passphrase');
    await user.type(screen.getByLabelText('Confirm new password'), 'a-brand-new-passphrase');
    await user.click(screen.getByRole('button', { name: 'Reset password' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(INVALID_LINK);
    expect(screen.getByRole('link', { name: 'Request a new reset link' })).toHaveAttribute(
      'href',
      '/forgot-password',
    );
  });

  it('shows password validator errors on the field', async () => {
    mockApi({
      'POST /api/auth/password/reset/confirm/': {
        status: 400,
        body: { new_password: ['This password is entirely numeric.'] },
      },
    });
    const { user } = renderRoute(LINK);

    await user.type(await screen.findByLabelText('New password'), '12345678901');
    await user.type(screen.getByLabelText('Confirm new password'), '12345678901');
    await user.click(screen.getByRole('button', { name: 'Reset password' }));

    expect(await screen.findByText('This password is entirely numeric.')).toBeInTheDocument();
    expect(screen.getByLabelText('New password')).toHaveAttribute('aria-invalid', 'true');
  });

  it('checks that the passwords match before calling the API', async () => {
    const api = mockApi();
    const { user } = renderRoute(LINK);

    await user.type(await screen.findByLabelText('New password'), 'first-passphrase');
    await user.type(screen.getByLabelText('Confirm new password'), 'second-passphrase');
    await user.click(screen.getByRole('button', { name: 'Reset password' }));

    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument();
    expect(api.callsTo('POST', '/api/auth/password/reset/confirm/')).toHaveLength(0);
  });

  it.each(['/reset-password', `/reset-password/${UID}`])(
    'explains that %s is not a usable link',
    (path) => {
      mockApi();
      renderRoute(path);

      expect(screen.getByRole('heading', { name: 'Reset link unavailable' })).toBeInTheDocument();
      expect(screen.queryByLabelText('New password')).not.toBeInTheDocument();
      expect(screen.getByRole('link', { name: 'Request a new reset link' })).toBeInTheDocument();
    },
  );
});
