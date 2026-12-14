import { screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import {
  AUTHENTICATED,
  TEST_CSRF_TOKEN,
  deferred,
  mockApi,
  type FakeReply,
} from '../../test/fake-api';
import { renderRoute } from '../../test/render';

const item = {
  id: '4ca7852c-f188-402a-93b6-2329d62e9677',
  name: 'Orbit',
  slug: 'orbit',
  launch_date: null,
  description: '',
  status: 'draft',
  transitions: ['active', 'archived'],
  created_at: '2026-12-14T00:00:00Z',
  updated_at: '2026-12-14T00:00:00Z',
};
const route = '/campaigns/' + item.id;
const path = '/api' + route + '/';
const base = { 'GET /api/auth/me/': AUTHENTICATED, ['GET ' + path]: { body: item } };

it.each(['/campaigns', '/campaigns/new', route, route + '/edit'])('protects %s', async (entry) => {
  const api = mockApi();
  renderRoute(entry);
  expect(await screen.findByRole('heading', { name: /sign in/i })).toBeInTheDocument();
  expect(api.requests.some((r) => r.url.includes('campaigns'))).toBe(false);
});
it('shows loading and empty results then combines search and status', async () => {
  const pending = deferred<FakeReply>();
  mockApi({
    ...base,
    'GET /api/campaigns/': () => pending.promise,
    'GET /api/campaigns/?search=orb&status=draft': { body: { count: 1, results: [item] } },
  });
  const { user } = renderRoute('/campaigns');
  expect(await screen.findByText('Loading campaigns…')).toBeInTheDocument();
  pending.resolve({ body: { count: 0, results: [] } });
  expect(await screen.findByText(/No campaigns yet/)).toBeInTheDocument();
  await user.type(screen.getByRole('searchbox'), 'orb');
  await user.selectOptions(screen.getByRole('combobox'), 'draft');
  await user.click(screen.getByText('Apply filters'));
  expect(await screen.findByText('Orbit')).toHaveAttribute('href', route);
});
it('creates a draft without trusted fields and loads detail', async () => {
  const api = mockApi({ ...base, 'POST /api/campaigns/': { status: 201, body: item } });
  const { user } = renderRoute('/campaigns/new');
  await user.type(await screen.findByLabelText('Name'), 'Orbit');
  await user.type(screen.getByLabelText('Slug'), 'orbit');
  await user.click(screen.getByText('Create campaign'));
  expect(await screen.findByText('Activate')).toBeInTheDocument();
  expect(api.callsTo('POST', '/api/campaigns/')[0]).toMatchObject({
    body: { name: 'Orbit', slug: 'orbit', description: '', launch_date: null },
    headers: { 'X-CSRFToken': TEST_CSRF_TOKEN },
  });
});
it('keeps edits after a slug collision', async () => {
  mockApi({
    ...base,
    ['PATCH ' + path]: { status: 400, body: { slug: ['This slug is unavailable.'] } },
  });
  const { user } = renderRoute(route + '/edit');
  const slug = await screen.findByLabelText('Slug');
  await user.type(slug, '2');
  await user.click(screen.getByText('Save changes'));
  expect(await screen.findByRole('alert')).toHaveTextContent('This slug is unavailable.');
  expect(slug).toHaveValue('orbit2');
});
it('updates the available actions and requires confirmation before deletion', async () => {
  const api = mockApi({
    ...base,
    ['PATCH ' + path]: { body: { ...item, status: 'active', transitions: ['paused'] } },
    ['DELETE ' + path]: { status: 204 },
    'GET /api/campaigns/': { body: { count: 0, results: [] } },
  });
  const { user } = renderRoute(route);
  await user.click(await screen.findByText('Activate'));
  expect(await screen.findByText('Pause')).toBeInTheDocument();
  expect(api.callsTo('PATCH', path)[0]?.body).toEqual({ status: 'active' });
  vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
  await user.click(screen.getByText('Delete campaign'));
  expect(api.callsTo('DELETE', path)).toHaveLength(0);
  await user.click(screen.getByText('Delete campaign'));
  expect(await screen.findByText(/No campaigns yet/)).toBeInTheDocument();
  expect(api.callsTo('DELETE', path)[0]?.headers['X-CSRFToken']).toBe(TEST_CSRF_TOKEN);
});
it('shows a generic 404 without edit controls', async () => {
  mockApi({ 'GET /api/auth/me/': AUTHENTICATED });
  renderRoute(route);
  expect(await screen.findByRole('alert')).toHaveTextContent('not found');
  expect(screen.queryByText('Edit campaign')).toBeNull();
});
