import { screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import {
  AUTHENTICATED,
  mockApi,
  TEST_CSRF_TOKEN,
  testUser,
  UNAUTHENTICATED,
  type RouteHandler,
} from '../test/fake-api';
import { renderRoute } from '../test/render';

async function openSettings(overrides: Record<string, RouteHandler> = {}) {
  const api = mockApi({ 'GET /api/auth/me/': AUTHENTICATED, ...overrides });
  const rendered = renderRoute('/settings');
  await screen.findByRole('heading', { name: 'Account settings' });
  return { api, ...rendered };
}

function profileSection() {
  return within(screen.getByRole('region', { name: 'Profile' }));
}

function passwordSection() {
  return within(screen.getByRole('region', { name: 'Password' }));
}

describe('SettingsPage profile', () => {
  it('prefills the profile and shows the email as read-only', async () => {
    await openSettings();
    const profile = profileSection();

    expect(profile.getByLabelText('First name')).toHaveValue('Ada');
    expect(profile.getByLabelText('Last name')).toHaveValue('Lovelace');
    expect(profile.getByLabelText('Email')).toHaveValue(testUser.email);
    expect(profile.getByLabelText('Email')).toBeDisabled();
  });

  it('saves only the name fields and updates the cached user', async () => {
    const { api, user } = await openSettings({
      'PATCH /api/auth/me/': { body: { ...testUser, first_name: 'Augusta', last_name: 'King' } },
    });
    const profile = profileSection();

    await user.clear(profile.getByLabelText('First name'));
    await user.type(profile.getByLabelText('First name'), ' Augusta ');
    await user.clear(profile.getByLabelText('Last name'));
    await user.type(profile.getByLabelText('Last name'), 'King');
    await user.click(profile.getByRole('button', { name: 'Save profile' }));

    expect(await profile.findByRole('status')).toHaveTextContent('Profile updated.');
    const [call] = api.callsTo('PATCH', '/api/auth/me/');
    expect(call?.headers['X-CSRFToken']).toBe(TEST_CSRF_TOKEN);
    expect(call?.body).toEqual({ first_name: 'Augusta', last_name: 'King' });

    await user.click(screen.getByRole('link', { name: 'Dashboard' }));
    expect(await screen.findByRole('heading', { name: 'Welcome, Augusta' })).toBeInTheDocument();
  });

  it('shows field errors returned by the API', async () => {
    const { user } = await openSettings({
      'PATCH /api/auth/me/': {
        status: 400,
        body: { last_name: ['Ensure this field has no more than 150 characters.'] },
      },
    });
    const profile = profileSection();

    await user.click(profile.getByRole('button', { name: 'Save profile' }));

    expect(
      await profile.findByText('Ensure this field has no more than 150 characters.'),
    ).toBeInTheDocument();
    expect(profile.getByLabelText('Last name')).toHaveAttribute('aria-invalid', 'true');
  });

  it('sends the user to sign in when the session has expired', async () => {
    const { router, user } = await openSettings({ 'PATCH /api/auth/me/': UNAUTHENTICATED });

    await user.click(profileSection().getByRole('button', { name: 'Save profile' }));

    expect(await screen.findByRole('heading', { name: 'Sign in to Waitlify' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
  });
});

describe('SettingsPage password change', () => {
  it('changes the password, clears the form and keeps the user signed in', async () => {
    const { api, router, user } = await openSettings({
      'POST /api/auth/password/change/': { status: 204 },
    });
    const password = passwordSection();

    await user.type(password.getByLabelText('Current password'), 'old-passphrase');
    await user.type(password.getByLabelText('New password'), 'new-passphrase-2026');
    await user.type(password.getByLabelText('Confirm new password'), 'new-passphrase-2026');
    await user.click(password.getByRole('button', { name: 'Change password' }));

    expect(await password.findByRole('status')).toHaveTextContent(/password changed/i);
    expect(password.getByLabelText('Current password')).toHaveValue('');
    expect(password.getByLabelText('New password')).toHaveValue('');
    expect(password.getByLabelText('Confirm new password')).toHaveValue('');
    expect(router.state.location.pathname).toBe('/settings');

    const [call] = api.callsTo('POST', '/api/auth/password/change/');
    expect(call?.headers['X-CSRFToken']).toBe(TEST_CSRF_TOKEN);
    expect(call?.body).toEqual({
      current_password: 'old-passphrase',
      new_password: 'new-passphrase-2026',
    });
  });

  it('shows an incorrect current password on its field', async () => {
    const { user } = await openSettings({
      'POST /api/auth/password/change/': {
        status: 400,
        body: { current_password: ['Current password is incorrect.'] },
      },
    });
    const password = passwordSection();

    await user.type(password.getByLabelText('Current password'), 'wrong');
    await user.type(password.getByLabelText('New password'), 'new-passphrase-2026');
    await user.type(password.getByLabelText('Confirm new password'), 'new-passphrase-2026');
    await user.click(password.getByRole('button', { name: 'Change password' }));

    expect(await password.findByText('Current password is incorrect.')).toBeInTheDocument();
    expect(password.getByLabelText('Current password')).toHaveAttribute('aria-invalid', 'true');
  });

  it('validates locally before calling the API', async () => {
    const { api, user } = await openSettings();
    const password = passwordSection();

    await user.type(password.getByLabelText('New password'), 'one');
    await user.type(password.getByLabelText('Confirm new password'), 'two');
    await user.click(password.getByRole('button', { name: 'Change password' }));

    expect(password.getByText('Enter your current password.')).toBeInTheDocument();
    expect(password.getByText('Passwords do not match.')).toBeInTheDocument();
    expect(api.callsTo('POST', '/api/auth/password/change/')).toHaveLength(0);
  });
});
