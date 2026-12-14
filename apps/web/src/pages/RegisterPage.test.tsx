import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { mockApi, TEST_CSRF_TOKEN } from '../test/fake-api';
import { renderRoute } from '../test/render';

const REGISTER_ACCEPTED = 'Registration received. Check your email for next steps.';

async function openRegister() {
  const rendered = renderRoute('/register');
  await screen.findByRole('heading', { name: 'Create your account' });
  return rendered;
}

describe('RegisterPage', () => {
  it('shows the generic acknowledgement on the sign-in page without signing in', async () => {
    const api = mockApi({
      'POST /api/auth/register/': { status: 202, body: { detail: REGISTER_ACCEPTED } },
    });
    const { router, user } = await openRegister();

    await user.type(screen.getByLabelText('First name'), ' Ada ');
    await user.type(screen.getByLabelText('Last name'), 'Lovelace');
    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.type(screen.getByLabelText('Password'), 'analytical-engine-1843');
    await user.type(screen.getByLabelText('Confirm password'), 'analytical-engine-1843');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByRole('heading', { name: 'Sign in to Waitlify' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
    expect(screen.getByRole('status')).toHaveTextContent(REGISTER_ACCEPTED);
    expect(screen.getByLabelText('Email')).toHaveValue('ada@example.com');

    const [call] = api.callsTo('POST', '/api/auth/register/');
    expect(call?.headers['X-CSRFToken']).toBe(TEST_CSRF_TOKEN);
    expect(call?.body).toEqual({
      email: 'ada@example.com',
      password: 'analytical-engine-1843',
      first_name: 'Ada',
      last_name: 'Lovelace',
    });
    expect(call?.body).not.toHaveProperty('confirm_password');
    expect(api.callsTo('POST', '/api/auth/login/')).toHaveLength(0);
  });

  it('validates email, password and confirmation locally', async () => {
    const api = mockApi();
    const { user } = await openRegister();

    await user.type(screen.getByLabelText('Email'), 'not-an-email');
    await user.type(screen.getByLabelText('Password'), 'one-password');
    await user.type(screen.getByLabelText('Confirm password'), 'another-password');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument();
    expect(screen.getByText('Passwords do not match.')).toBeInTheDocument();
    expect(api.callsTo('POST', '/api/auth/register/')).toHaveLength(0);
  });

  it('shows server password validation messages on the password field', async () => {
    mockApi({
      'POST /api/auth/register/': {
        status: 400,
        body: {
          password: [
            'This password is too short. It must contain at least 8 characters.',
            'This password is too common.',
          ],
        },
      },
    });
    const { user } = await openRegister();

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.type(screen.getByLabelText('Password'), 'abc');
    await user.type(screen.getByLabelText('Confirm password'), 'abc');
    await user.click(screen.getByRole('button', { name: 'Create account' }));

    expect(await screen.findByText('This password is too common.')).toBeInTheDocument();
    const password = screen.getByLabelText('Password');
    expect(password).toHaveAttribute('aria-invalid', 'true');
    expect(password).toHaveAccessibleDescription(/too short/);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('describes the password rules up front', async () => {
    mockApi();
    await openRegister();

    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription(/at least 8 characters/i);
  });
});
