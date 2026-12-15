import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { it, expect } from 'vitest';
import { mockApi } from '../../test/fake-api';
import { Billing } from './Billing';

it.each(['free', 'past_due'])('shows usage and safe actions for %s', async (status) => {
  const api = mockApi({
    'GET /api/billing/': {
      body: {
        plan: 'Free',
        plans: { Free: { active: 2, leads: 500 }, Pro: { active: 25, leads: 25000 } },
        used: { active: 3, leads: 2 },
        status,
        portal: true,
      },
    },
    'POST /api/billing/': { body: { url: 'https://invalid.example/' } },
  });
  render(<Billing />);
  const user = userEvent.setup();
  await user.click(screen.getByText('Plans and billing'));
  expect(await screen.findByText(/Limit reached/)).toBeVisible();
  expect(screen.getByText(/498 remaining/)).toBeVisible();
  if (status === 'past_due') expect(screen.getByText(/Update payment/)).toBeVisible();
  await user.click(
    screen.getByText(status === 'free' ? 'Upgrade to Pro' : 'Manage billing or cancel'),
  );
  expect(api.callsTo('POST', '/api/billing/')[0]?.body).toEqual({
    action: status === 'free' ? 'checkout' : 'portal',
  });
  expect(await screen.findByRole('alert')).toBeVisible();
});
