import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { mockApi, TEST_CSRF_TOKEN } from '../test/fake-api';
import { renderRoute } from '../test/render';

const RESET_ACCEPTED =
  'If an account exists for that email address, a password reset link has been sent.';

describe('ForgotPasswordPage', () => {
  it('shows the generic acknowledgement after requesting a link', async () => {
    const api = mockApi({
      'POST /api/auth/password/reset/': { status: 202, body: { detail: RESET_ACCEPTED } },
    });
    const { user } = renderRoute('/forgot-password');

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));

    expect(await screen.findByRole('heading', { name: 'Check your email' })).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent(RESET_ACCEPTED);
    const [call] = api.callsTo('POST', '/api/auth/password/reset/');
    expect(call?.headers['X-CSRFToken']).toBe(TEST_CSRF_TOKEN);
    expect(call?.body).toEqual({ email: 'ada@example.com' });
  });

  it('does not need a session check', () => {
    const api = mockApi();
    renderRoute('/forgot-password');

    expect(screen.getByRole('heading', { name: 'Reset your password' })).toBeInTheDocument();
    expect(api.callsTo('GET', '/api/auth/me/')).toHaveLength(0);
  });

  it('validates the email locally', async () => {
    const api = mockApi();
    const { user } = renderRoute('/forgot-password');

    await user.click(screen.getByRole('button', { name: 'Send reset link' }));
    expect(screen.getByText('Enter your email address.')).toBeInTheDocument();

    await user.type(screen.getByLabelText('Email'), 'nope');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));
    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument();
    expect(api.callsTo('POST', '/api/auth/password/reset/')).toHaveLength(0);
  });

  it('reports throttling', async () => {
    mockApi({ 'POST /api/auth/password/reset/': { status: 429, body: null } });
    const { user } = renderRoute('/forgot-password');

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));

    expect(await screen.findByRole('alert')).toHaveTextContent(/too many attempts/i);
  });

  it('lets the user start over from the confirmation', async () => {
    mockApi({
      'POST /api/auth/password/reset/': { status: 202, body: { detail: RESET_ACCEPTED } },
    });
    const { user } = renderRoute('/forgot-password');

    await user.type(screen.getByLabelText('Email'), 'ada@example.com');
    await user.click(screen.getByRole('button', { name: 'Send reset link' }));
    await user.click(await screen.findByRole('button', { name: 'try again' }));

    expect(screen.getByRole('heading', { name: 'Reset your password' })).toBeInTheDocument();
  });
});
