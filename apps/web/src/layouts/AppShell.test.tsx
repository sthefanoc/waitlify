import { act, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { AUTHENTICATED, mockApi, TEST_CSRF_TOKEN, type RouteHandler } from '../test/fake-api';
import { renderRoute } from '../test/render';

async function openDashboard(overrides: Record<string, RouteHandler> = {}) {
  const api = mockApi({ 'GET /api/auth/me/': AUTHENTICATED, ...overrides });
  const rendered = renderRoute('/dashboard');
  await screen.findByRole('heading', { name: 'Welcome, Ada' });
  return { api, ...rendered };
}

describe('AppShell', () => {
  it('provides skip link, landmarks and active navigation', async () => {
    await openDashboard();

    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveAttribute('href', '#main');
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main');
    const nav = within(screen.getByRole('navigation', { name: 'Primary' }));
    expect(nav.getByRole('link', { name: 'Dashboard' })).toHaveAttribute('aria-current', 'page');
    expect(nav.getByRole('link', { name: 'Settings' })).not.toHaveAttribute('aria-current');
  });

  it('navigates between dashboard and settings', async () => {
    const { router, user } = await openDashboard();

    await user.click(screen.getByRole('link', { name: 'Settings' }));

    expect(await screen.findByRole('heading', { name: 'Account settings' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/settings');
  });

  it('signs out with a CSRF token and returns to the sign-in page', async () => {
    const { api, router, user } = await openDashboard({
      'POST /api/auth/logout/': { status: 204 },
    });

    await user.click(screen.getByRole('button', { name: 'Sign out' }));

    expect(await screen.findByRole('heading', { name: 'Sign in to Waitlify' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
    expect(api.callsTo('POST', '/api/auth/logout/')[0]?.headers['X-CSRFToken']).toBe(
      TEST_CSRF_TOKEN,
    );

    // The session is gone locally too: protected pages redirect without another /me call.
    const meCalls = api.callsTo('GET', '/api/auth/me/').length;
    await act(() => router.navigate('/dashboard'));
    expect(await screen.findByRole('heading', { name: 'Sign in to Waitlify' })).toBeInTheDocument();
    expect(api.callsTo('GET', '/api/auth/me/')).toHaveLength(meCalls);
  });

  it('keeps the user signed in and explains when sign out fails', async () => {
    const { router, user } = await openDashboard({
      'POST /api/auth/logout/': () => {
        throw new TypeError('Failed to fetch');
      },
    });

    await user.click(screen.getByRole('button', { name: 'Sign out' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Sign out failed');
    expect(router.state.location.pathname).toBe('/dashboard');
    expect(screen.getByRole('button', { name: 'Sign out' })).toBeEnabled();
  });

  it('opens and closes the mobile menu', async () => {
    const { router, user } = await openDashboard();
    const toggle = screen.getByRole('button', { name: 'Menu' });

    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('navigation', { name: 'Mobile' })).not.toBeInTheDocument();

    await user.click(toggle);
    expect(screen.getByRole('button', { name: 'Close menu' })).toHaveAttribute(
      'aria-expanded',
      'true',
    );
    const mobileNav = within(screen.getByRole('navigation', { name: 'Mobile' }));

    await user.click(mobileNav.getByRole('link', { name: 'Settings' }));
    expect(await screen.findByRole('heading', { name: 'Account settings' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/settings');
    expect(screen.queryByRole('navigation', { name: 'Mobile' })).not.toBeInTheDocument();
  });
});
