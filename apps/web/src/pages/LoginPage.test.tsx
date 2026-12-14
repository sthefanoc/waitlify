import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { deferred, mockApi, testUser, TEST_CSRF_TOKEN, type FakeReply } from '../test/fake-api';
import { renderRoute } from '../test/render';

const INVALID_CREDENTIALS = 'Unable to sign in with the provided email and password.';

async function openLogin(entry: Parameters<typeof renderRoute>[0] = '/login') {
  const rendered = renderRoute(entry);
  await screen.findByRole('heading', { name: 'Sign in to Waitlify' });
  return rendered;
}

describe('LoginPage', () => {
  it('validates required fields before calling the API', async () => {
    const api = mockApi();
    const { user } = await openLogin();

    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(screen.getByText('Enter your email address.')).toBeInTheDocument();
    expect(screen.getByText('Enter your password.')).toBeInTheDocument();
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true');
    expect(api.callsTo('POST', '/api/auth/login/')).toHaveLength(0);
  });

  it('signs in with a CSRF token and lands on the dashboard', async () => {
    const api = mockApi({ 'POST /api/auth/login/': { body: testUser } });
    const { router, user } = await openLogin();

    await user.type(screen.getByLabelText('Email'), '  ada@example.com ');
    await user.type(screen.getByLabelText('Password'), 'secret-pass');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('heading', { name: 'Welcome, Ada' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/dashboard');
    const [loginCall] = api.callsTo('POST', '/api/auth/login/');
    expect(loginCall?.headers['X-CSRFToken']).toBe(TEST_CSRF_TOKEN);
    expect(loginCall?.body).toEqual({ email: 'ada@example.com', password: 'secret-pass' });
  });

  it('shows the generic credential error and clears the password', async () => {
    mockApi({
      'POST /api/auth/login/': { status: 400, body: { non_field_errors: [INVALID_CREDENTIALS] } },
    });
    const { user } = await openLogin();

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.type(screen.getByLabelText('Password'), 'wrong');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(INVALID_CREDENTIALS);
    expect(screen.getByLabelText('Password')).toHaveValue('');
    expect(screen.getByLabelText('Email')).toHaveValue('ada@example.com');
  });

  it('explains throttling', async () => {
    mockApi({
      'POST /api/auth/login/': {
        status: 429,
        body: { detail: 'Request was throttled. Expected available in 60 seconds.' },
      },
    });
    const { user } = await openLogin();

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.type(screen.getByLabelText('Password'), 'pw');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Request was throttled');
  });

  it('reports network failures', async () => {
    mockApi({
      'POST /api/auth/login/': () => {
        throw new TypeError('Failed to fetch');
      },
    });
    const { user } = await openLogin();

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.type(screen.getByLabelText('Password'), 'pw');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(/could not reach Waitlify/i);
  });

  it('disables the button while signing in', async () => {
    const pending = deferred<FakeReply>();
    mockApi({ 'POST /api/auth/login/': () => pending.promise });
    const { user } = await openLogin();

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.type(screen.getByLabelText('Password'), 'pw');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    const busy = await screen.findByRole('button', { name: 'Signing in…' });
    expect(busy).toBeDisabled();
    pending.resolve({ body: testUser });
    expect(await screen.findByRole('heading', { name: 'Welcome, Ada' })).toBeInTheDocument();
  });

  it('shows a notice and prefilled email passed from another page', async () => {
    mockApi();
    await openLogin({
      pathname: '/login',
      state: { notice: 'Registration received.', email: 'ada@example.com' },
    });

    expect(screen.getByRole('status')).toHaveTextContent('Registration received.');
    expect(screen.getByLabelText('Email')).toHaveValue('ada@example.com');
  });

  it('toggles password visibility', async () => {
    mockApi();
    const { user } = await openLogin();
    const password = screen.getByLabelText('Password');

    expect(password).toHaveAttribute('type', 'password');
    await user.click(screen.getByRole('button', { name: 'Show password' }));
    expect(password).toHaveAttribute('type', 'text');
    await user.click(screen.getByRole('button', { name: 'Hide password' }));
    expect(password).toHaveAttribute('type', 'password');
  });

  it('links to registration and password recovery', async () => {
    mockApi();
    await openLogin();

    expect(screen.getByRole('link', { name: 'Create an account' })).toHaveAttribute(
      'href',
      '/register',
    );
    expect(screen.getByRole('link', { name: 'Forgot your password?' })).toHaveAttribute(
      'href',
      '/forgot-password',
    );
  });
});
