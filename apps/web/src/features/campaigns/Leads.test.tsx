import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it } from 'vitest';
import { mockApi } from '../../test/fake-api';
import { Leads } from './Leads';

const base = '/api/campaigns/demo/leads/';
const row = {
  name: 'Test visitor',
  id: 'one',
  email: 'test@example.org',
  consented_at: '2026-12-10T01:02:00Z',
};
const definition = {
  label: 'Original',
  id: 'q',
  position: 0,
  kind: 'boolean',
  options: [],
  required: false,
};
const report = {
  total: 21,
  days: [{ day: '2026-12-10', count: 21 }],
  capacity: 30,
  utilization: 0.7,
  questions: [{ definition, answered: 1, counts: { false: 1, true: 0 } }],
};
const button = (name: string) => screen.getByRole('button', { name });
it('keeps filters out of URLs, pages through matches and reads saved false answers', async () => {
  const api = mockApi({
    ['GET ' + base + 'analytics/']: { body: report },
    ['POST ' + base + 'search/']: { body: { total: 21, rows: [row] } },
    ['GET ' + base + 'one/']: { body: { ...row, history: [{ definition, value: false }] } },
  });
  const user = userEvent.setup();
  render(<Leads id="demo" />);
  expect(api.requests).toHaveLength(0);
  await user.click(button('Leads and analytics'));
  expect(await screen.findByText('70.0%')).toBeVisible();
  await user.type(screen.getByLabelText('Name or email'), row.email);
  expect(screen.queryByText('Export all matches')).toBeNull();
  await user.selectOptions(screen.getByLabelText('Answered question'), '0');
  await user.selectOptions(screen.getByLabelText('Selection'), 'false');
  await user.click(button('Apply filters'));
  await user.click(button('Next page'));
  expect(api.callsTo('POST', base + 'search/').at(-1)?.body).toMatchObject({
    definition,
    selection: 'false',
    page: 2,
    search: row.email,
  });
  expect(api.requests.every((r) => !r.url.includes('@'))).toBe(true);
  await user.click(button(row.name));
  expect(await screen.findByText('No')).toBeVisible();
  await user.click(button('Export all matches'));
  expect(await screen.findByText(/Download failed/)).toBeVisible();
  expect(api.callsTo('POST', base + 'export/')[0]?.body).toEqual({
    definition,
    selection: 'false',
    search: row.email,
    sort: '-consented_at',
  });
  await user.click(button('Leads and analytics'));
  expect(screen.queryByText(row.email)).toBeNull();
});
it('handles empty campaigns', async () => {
  mockApi({
    ['GET ' + base + 'analytics/']: {
      body: { total: 0, capacity: null, utilization: null, days: [], questions: [] },
    },
    ['POST ' + base + 'search/']: { body: { total: 0, rows: [] } },
  });
  render(<Leads id="demo" />);
  await userEvent.click(button('Leads and analytics'));
  expect(await screen.findByText('No registrations yet.')).toBeVisible();
  expect(screen.queryByText('Export all matches')).toBeNull();
});
it('reports failures independently', async () => {
  mockApi();
  render(<Leads id="demo" />);
  await userEvent.click(button('Leads and analytics'));
  expect(await screen.findAllByRole('alert')).toHaveLength(2);
});
