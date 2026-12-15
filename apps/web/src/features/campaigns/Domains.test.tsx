import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { it, expect, vi } from 'vitest';
import { mockApi } from '../../test/fake-api';
import { Domains } from './Domains';
import { Published } from './PublicPage';

const path = '/api/campaigns/a/domains/';
const info = {
  plan: 'Free',
  zone: 'pages.localhost',
  items: [],
  used: { custom: 0, managed: 1 },
  limits: { managed: 2, custom: 0 },
};
it('explains limits and preserves input on a conflict', async () => {
  const user = userEvent.setup();
  const api = mockApi({
    ['GET ' + path]: { body: info },
    ['POST ' + path]: { status: 409, body: { detail: 'Name unavailable.' } },
  });
  render(<Domains id="a" />);
  await user.click(screen.getByText('Manage domains'));
  expect(await screen.findByText(/Upgrade to Pro/)).toBeVisible();
  const input = screen.getByLabelText(/Label under/);
  await user.type(input, 'join');
  await user.click(screen.getByText('Claim subdomain'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Name unavailable');
  expect(input).toHaveValue('join');
  expect(api.callsTo('POST', path)[0]?.body).toEqual({ action: 'managed', hostname: 'join' });
});

it('shows DNS proof and scopes retry and removal to the record', async () => {
  const body = {
    ...info,
    plan: 'Pro',
    limits: { custom: 5, managed: 25 },
    items: [
      {
        kind: 'custom',
        id: 'b',
        hostname: 'join.example.test',
        proof: 'proof-id',
        state: 'pending',
      },
    ],
  };
  const user = userEvent.setup();
  const api = mockApi({ ['GET ' + path]: { body }, ['POST ' + path]: { body } });
  vi.spyOn(window, 'confirm').mockReturnValue(true);
  render(<Domains id="a" />);
  await user.click(screen.getByText('Manage domains'));
  expect(await screen.findByText('_waitlify.join.example.test')).toBeVisible();
  expect(screen.getByText('edge.pages.localhost')).toBeVisible();
  await user.click(screen.getByText('Retry verification'));
  await user.click(screen.getByText(/Remove join/));
  expect(api.callsTo('POST', path).map((call) => call.body)).toEqual([
    { action: 'retry', id: 'b' },
    { action: 'remove', id: 'b' },
  ]);
});

it('uses the trusted canonical link before paid signup', async () => {
  const canonical = document.createElement('link');
  canonical.rel = 'canonical';
  canonical.href = 'https://app.example.test/p/launch/key';
  document.head.append(canonical);
  try {
    const token = 'a'.repeat(36);
    mockApi({
      ['GET /api/public/campaigns/launch/' + token + '/']: {
        body: { theme: 'forest', headline: 'Launch', price: { amount: 500 }, cta: 'Share' },
      },
    });
    render(<Published alias slug="launch" token={token} />);
    expect(await screen.findByRole('link', { name: /Continue to Waitlify/ })).toHaveAttribute(
      'href',
      canonical.href,
    );
  } finally {
    canonical.remove();
  }
});
