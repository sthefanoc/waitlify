import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, it, expect } from 'vitest';
import { mockApi } from '../../test/fake-api';
import { Payments, Receipt } from './Payments';
import { money, redirect } from './payment';
import { Registration } from './Registration';

afterEach(() => {
  sessionStorage.clear();
  history.replaceState({}, '', '/');
});
it('configures zero decimal money in minor units', async () => {
  const path = '/api/campaigns/demo/payments/';
  const api = mockApi({
    ['GET ' + path]: { body: { connection: 'ready', price: null } },
    ['PUT ' + path]: { status: 204 },
  });
  const user = userEvent.setup();
  render(<Payments id="demo" />);
  await user.click(screen.getByText('View payment settings'));
  await user.selectOptions(await screen.findByLabelText('Currency'), 'jpy');
  expect(screen.getByLabelText('Amount in yen')).toHaveAttribute('min', '100');
  await user.click(screen.getByText(/Set price/));
  expect(api.callsTo('PUT', path)[0]?.body).toEqual({ price: { currency: 'jpy', amount: 500 } });
  expect(money({ currency: 'usd', amount: 500 })).toMatch(/5\.00/);
  expect(() => {
    redirect('https://checkout.stripe.com.example.test/');
  }).toThrow();
});
it('blocks pricing while restricted', async () => {
  mockApi({
    'GET /api/campaigns/demo/payments/': { body: { connection: 'restricted', price: null } },
  });
  render(<Payments id="demo" />);
  await userEvent.click(screen.getByText('View payment settings'));
  expect(await screen.findByText('Connect Stripe')).toBeVisible();
  expect(screen.queryByText(/Set price/)).toBeNull();
});
it('uses a private token and only shows success after a server check', async () => {
  const api = mockApi({
    'POST /submit': { status: 201, body: { url: null } },
    'POST /api/public/payment/': { body: { state: 'paid', url: null } },
  });
  const user = userEvent.setup();
  render(
    <Registration
      button=""
      endpoint="/submit"
      price={{ currency: 'eur', amount: 100 }}
      questions={[]}
      revision="abc"
    />,
  );
  await user.type(screen.getByLabelText('Name'), 'Test');
  await user.type(screen.getByLabelText('Email'), 'test@example.test');
  await user.click(screen.getByLabelText(/I agree/));
  await user.click(screen.getByText('Continue to Stripe'));
  expect(await screen.findByText(/Awaiting/)).toBeVisible();
  expect(sessionStorage.getItem('/submit')).toMatch(/^[a-f0-9]{64}$/);
  await user.click(screen.getByText('Check payment status'));
  expect(await screen.findByText(/Payment verified/)).toBeVisible();
  expect(api.callsTo('POST', '/api/public/payment/')[0]?.body).toEqual({
    token: sessionStorage.getItem('/submit'),
    resume: false,
  });
});
it('keeps cancellation pending until expiry and offers retry', async () => {
  history.replaceState({}, '', '/?checkout=cancel');
  mockApi({ 'POST /api/public/payment/': { body: { state: 'expired', url: null } } });
  render(<Receipt endpoint="/submit" button="" reset={() => undefined} />);
  expect(screen.getByText(/Checkout cancelled/)).toBeVisible();
  await userEvent.click(screen.getByText('Resume checkout'));
  expect(await screen.findByText('Try again')).toBeVisible();
});
