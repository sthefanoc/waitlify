import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { App } from './App';

function jsonResponse(body: unknown, ok = true): Response {
  return { ok, json: () => Promise.resolve(body) } as Response;
}

function stubFetch() {
  const fetchMock = vi.fn<typeof fetch>();
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('App', () => {
  it('renders the landing page landmarks and heading', () => {
    stubFetch().mockReturnValue(new Promise<Response>(() => undefined));
    render(<App />);

    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(/waitlist/i);
    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveAttribute('href', '#main');
    expect(screen.getByRole('main')).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent('Checking backend');
  });

  it('shows the backend as online when the health check succeeds', async () => {
    const fetchMock = stubFetch().mockResolvedValue(jsonResponse({ status: 'ok' }));
    render(<App />);

    expect(await screen.findByText('Backend online')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/health/',
      expect.objectContaining({ method: 'GET' }),
    );
  });

  it('shows the backend as unavailable when the request fails', async () => {
    stubFetch().mockRejectedValue(new TypeError('Failed to fetch'));
    render(<App />);

    expect(await screen.findByText('Backend unavailable')).toBeInTheDocument();
  });

  it('shows the backend as unavailable for an unexpected payload', async () => {
    stubFetch().mockResolvedValue(jsonResponse({ status: 'degraded' }));
    render(<App />);

    expect(await screen.findByText('Backend unavailable')).toBeInTheDocument();
  });

  it('re-checks the backend on demand', async () => {
    const user = userEvent.setup();
    const fetchMock = stubFetch()
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockResolvedValueOnce(jsonResponse({ status: 'ok' }));
    render(<App />);

    expect(await screen.findByText('Backend unavailable')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Check again' }));

    expect(await screen.findByText('Backend online')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
