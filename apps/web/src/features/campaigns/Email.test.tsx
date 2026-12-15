import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { it, expect } from 'vitest';
import { mockApi } from '../../test/fake-api';
import { Email, Unsubscribe } from './Email';

const path = '/api/campaigns/demo/email/';
const summary = {
  eligible: 3,
  notify_at: '2030-05-01T12:00:00Z',
  announced_at: null,
  deliveries: [{ kind: 'confirmation', state: 'unknown', total: 1 }],
};
it('shows uncertain outcomes, changes a schedule and cancels it', async () => {
  const api = mockApi({
    ['GET ' + path]: { body: summary },
    ['PUT ' + path]: ({ body }) => ({ body: { ...summary, ...(body as object) } }),
  });
  const user = userEvent.setup();
  render(<Email id="demo" />);
  await user.click(screen.getByText('View email settings'));
  expect(await screen.findByText(/confirmation · unknown/)).toBeVisible();
  await user.type(screen.getByLabelText(/Launch time/), '2031-05-01T12:00');
  await user.click(screen.getByText('Reschedule'));
  expect(api.callsTo('PUT', path)[0]?.body).toEqual({
    notify_at: new Date('2031-05-01T12:00').toISOString(),
  });
  await user.click(screen.getByText('Cancel launch'));
  expect(await screen.findByText('No launch email scheduled.')).toBeVisible();
  expect(api.callsTo('PUT', path)[1]?.body).toEqual({ notify_at: null });
});

it('reports scheduling conflicts', async () => {
  mockApi({
    ['GET ' + path]: { body: summary },
    ['PUT ' + path]: { status: 409, body: { detail: 'Dispatch started.' } },
  });
  const user = userEvent.setup();
  render(<Email id="demo" />);
  await user.click(screen.getByText('View email settings'));
  await user.click(await screen.findByText('Cancel launch'));
  expect(await screen.findByRole('alert')).toBeVisible();
});

it('requires confirmation and allows retry without a session', async () => {
  const url = '/api/public/unsubscribe/';
  let first = true;
  const api = mockApi({
    ['POST ' + url]: () => {
      if (first) {
        first = false;
        return { status: 400 };
      }
      return { status: 204 };
    },
  });
  const user = userEvent.setup();
  window.history.replaceState(null, '', '/unsubscribe#example');
  render(<Unsubscribe />);
  expect(api.callsTo('POST', url)).toHaveLength(0);
  await user.click(screen.getByText('Unsubscribe'));
  expect(await screen.findByRole('alert')).toBeVisible();
  await user.click(screen.getByText('Unsubscribe'));
  expect(await screen.findByRole('status')).toHaveTextContent('unsubscribed');
  expect(api.callsTo('POST', url)[0]?.body).toEqual({ token: 'example' });
  expect(api.callsTo('POST', url)[0]?.init?.credentials).toBe('omit');
  window.history.replaceState(null, '', '/');
});
