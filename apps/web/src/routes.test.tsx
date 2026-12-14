import { screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import {
  AUTHENTICATED,
  deferred,
  mockApi,
  testUser,
  UNAUTHENTICATED,
  type FakeReply,
} from './test/fake-api';
import { renderRoute } from './test/render';

describe('session restore and route protection', () => {
  it('does not check the session on the public landing page', async () => {
    const api = mockApi();
    renderRoute('/');

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(/waitlist/i);
    expect(await screen.findByText('Backend online')).toBeInTheDocument();
    expect(api.callsTo('GET', '/api/auth/me/')).toHaveLength(0);
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login');
    expect(screen.getByRole('link', { name: 'Get started' })).toHaveAttribute('href', '/register');
  });

  it('shows a loading state while the session is restored', async () => {
    const pending = deferred<FakeReply>();
    mockApi({ 'GET /api/auth/me/': () => pending.promise });
    renderRoute('/dashboard');

    expect(screen.getByRole('status')).toHaveTextContent('Restoring your session');
    pending.resolve(AUTHENTICATED);
    expect(await screen.findByRole('heading', { name: 'Welcome, Ada' })).toBeInTheDocument();
  });

  it('restores an existing session once and renders the dashboard shell', async () => {
    const api = mockApi({ 'GET /api/auth/me/': AUTHENTICATED });
    const { router } = renderRoute('/dashboard');

    expect(await screen.findByRole('heading', { name: 'Welcome, Ada' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/dashboard');
    expect(api.callsTo('GET', '/api/auth/me/')).toHaveLength(1);
    expect(screen.getByRole('navigation', { name: 'Primary' })).toBeInTheDocument();
    expect(screen.getAllByText(testUser.email).length).toBeGreaterThan(0);
  });

  it('redirects anonymous visitors to sign in and returns them after signing in', async () => {
    const api = mockApi({
      'GET /api/auth/me/': UNAUTHENTICATED,
      'POST /api/auth/login/': { body: testUser },
    });
    const { router, user } = renderRoute('/settings?tab=password');

    expect(await screen.findByRole('heading', { name: 'Sign in to Waitlify' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.type(screen.getByLabelText('Password'), 'correct horse battery');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('heading', { name: 'Account settings' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/settings');
    expect(router.state.location.search).toBe('?tab=password');
    expect(api.callsTo('POST', '/api/auth/login/')[0]?.body).toEqual({
      email: 'ada@example.com',
      password: 'correct horse battery',
    });
  });

  it('sends signed-in users away from the sign-in and registration pages', async () => {
    mockApi({ 'GET /api/auth/me/': AUTHENTICATED });
    const { router } = renderRoute('/register');

    expect(await screen.findByRole('heading', { name: 'Welcome, Ada' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/dashboard');
  });

  it('offers a retry when the session cannot be checked', async () => {
    let attempts = 0;
    mockApi({
      'GET /api/auth/me/': () => {
        attempts += 1;
        if (attempts === 1) {
          throw new TypeError('Failed to fetch');
        }
        return AUTHENTICATED;
      },
    });
    const { user } = renderRoute('/dashboard');

    expect(await screen.findByRole('alert')).toHaveTextContent("We couldn't check your session");
    await user.click(screen.getByRole('button', { name: 'Try again' }));

    expect(await screen.findByRole('heading', { name: 'Welcome, Ada' })).toBeInTheDocument();
    expect(attempts).toBe(2);
  });

  it('still lets visitors reach the sign-in form when the session check fails', async () => {
    mockApi({ 'GET /api/auth/me/': { status: 503, body: null } });
    renderRoute('/login');

    expect(await screen.findByRole('heading', { name: 'Sign in to Waitlify' })).toBeInTheDocument();
  });

  it('renders a not-found page for unknown routes', async () => {
    mockApi();
    renderRoute('/does-not-exist');

    expect(await screen.findByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Go to the home page' })).toHaveAttribute('href', '/');
  });

  it('sets a descriptive document title per page', async () => {
    mockApi();
    renderRoute('/forgot-password');

    await waitFor(() => {
      expect(document.title).toBe('Reset your password · Waitlify');
    });
  });
});
