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

const design = {
  brand: 'Studio',
  headline: 'Launch soon',
  supporting_text: 'Hello',
  cta: 'Share this page',
  theme: 'forest',
  centered: true,
  show_countdown: false,
};
const item = {
  ...design,
  public_path: null,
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

const shared = '/p/orbit/' + item.id;
const publicRequest = 'GET /api/public/campaigns/orbit/' + item.id + '/';
it('loads public copy without session requests or HTML interpretation', async () => {
  const api = mockApi({
    [publicRequest]: { body: { ...design, launch_date: null, supporting_text: '<img src=x>' } },
  });
  const { user } = renderRoute(shared);
  expect(await screen.findByRole('heading', { name: design.headline })).toBeVisible();
  expect(screen.getByText('<img src=x>')).toBeVisible();
  expect(screen.queryByRole('timer')).toBeNull();
  expect(api.requests.map((r) => r.url)).toEqual([publicRequest.slice(4)]);
  expect(api.requests[0]?.init?.credentials).toBe('omit');
  await user.click(screen.getByText(design.cta));
  expect(await screen.findByText('Link copied.')).toBeVisible();
});
it.each([
  [404, 'Page unavailable'],
  [503, 'Could not load this page. Please try again.'],
] as const)('handles public error %s', async (status, name) => {
  mockApi({ [publicRequest]: { status } });
  renderRoute(shared);
  expect(await screen.findByRole('heading', { name })).toBeVisible();
});
it.each(['2000-01-01', '2099-01-01'])('renders a UTC timer for %s', async (date) => {
  mockApi({ [publicRequest]: { body: { ...design, show_countdown: true, launch_date: date } } });
  renderRoute(shared);
  expect(await screen.findByRole('timer')).toHaveTextContent(
    date.startsWith('2000') ? /date reached/ : /d .*h .*m .*s/,
  );
  expect(screen.getByText(/00:00 UTC/)).toBeVisible();
});
it('previews edits and publishes only design fields with CSRF', async () => {
  const active = { ...item, status: 'active', transitions: ['paused'] };
  const api = mockApi({
    ...base,
    ['GET ' + path]: { body: active },
    ['PATCH ' + path]: { body: { ...active, public_path: shared, headline: 'New' } },
  });
  const { user } = renderRoute(route);
  const input = await screen.findByLabelText('Headline');
  await user.clear(input);
  await user.type(input, 'New');
  expect(screen.getByRole('heading', { name: 'New' })).toBeVisible();
  await user.click(screen.getByText('Save and publish'));
  expect(await screen.findByText('Copy public URL')).toBeVisible();
  expect(api.callsTo('PATCH', path)[0]).toMatchObject({
    body: { ...design, headline: 'New', publish: true },
    headers: { 'X-CSRFToken': TEST_CSRF_TOKEN },
  });
  await user.click(screen.getByText('Unpublish'));
  expect(api.callsTo('PATCH', path)[1]?.body).toEqual({ publish: false });
});
it('retains invalid page copy for correction', async () => {
  mockApi({ ...base, ['PATCH ' + path]: { status: 400, body: { headline: ['Plain text only'] } } });
  const { user } = renderRoute(route);
  const input = await screen.findByLabelText('Headline');
  await user.type(input, '<');
  await user.click(screen.getByText('Save page'));
  expect(await screen.findByRole('alert')).toHaveTextContent('Plain text only');
  expect(input).toHaveValue(design.headline + '<');
  expect(screen.queryByText('Save and publish')).toBeNull();
});

const questionnaire = path + 'questionnaire/';
const question = {
  kind: 'short_text',
  label: 'Role',
  description: '',
  required: false,
  options: [],
  max_length: 200,
};
const revision = 'a'.repeat(64);
it('validates choice edits and resets incompatible fields on type changes', async () => {
  const api = mockApi({
    ...base,
    ['GET ' + questionnaire]: { body: { revision, questions: [] } },
    ['PUT ' + questionnaire]: { status: 409, body: { detail: 'Reload before editing.' } },
  });
  const { user } = renderRoute(route);
  await user.click(await screen.findByText('Open questionnaire builder'));
  await user.click(await screen.findByText('Add question'));
  const save = screen.getByText('Save questionnaire');
  expect(save).toBeDisabled();
  await user.type(screen.getByLabelText('Label'), 'Role');
  await user.selectOptions(screen.getByLabelText(/Question type/), 'multiple_choice');
  expect(save).toBeDisabled();
  for (const n of [1, 2])
    await user.type(screen.getByRole('textbox', { name: 'Option ' + String(n) }), 'Same');
  expect(save).toBeDisabled();
  await user.click(screen.getByText('Add option'));
  await user.click(screen.getByLabelText('Remove option 3'));
  await user.selectOptions(screen.getByLabelText(/Question type/), 'boolean');
  await user.click(screen.getByLabelText('Required'));
  await user.click(save);
  expect(await screen.findByText('Reload before editing.')).toBeVisible();
  expect(api.callsTo('PUT', questionnaire)[0]).toMatchObject({
    body: {
      revision,
      questions: [{ ...question, kind: 'boolean', max_length: null, required: true }],
    },
    headers: { 'X-CSRFToken': TEST_CSRF_TOKEN },
  });
});
it('moves questions by keyboard and saves deletions in array order', async () => {
  const doc = {
    revision,
    questions: [question, { ...question, label: 'Notes', kind: 'long_text' }],
  };
  mockApi({
    ...base,
    ['GET ' + questionnaire]: { body: doc },
    ['PUT ' + questionnaire]: { body: { revision, questions: doc.questions.slice(1) } },
  });
  const { user } = renderRoute(route);
  await user.click(await screen.findByText('Open questionnaire builder'));
  (await screen.findAllByText('Move down'))[0]?.focus();
  await user.keyboard('{Enter}');
  expect(screen.getAllByLabelText('Label')[0]).toHaveValue('Notes');
  const second = screen.getAllByText('Delete question')[1];
  if (!second) throw new Error('Missing second question');
  await user.click(second);
  await user.click(screen.getByText('Save questionnaire'));
  expect(await screen.findByText('Questionnaire saved.')).toBeVisible();
});
it('keeps all five controls disabled when a legacy page lacks a revision', async () => {
  const key = item.id;
  const questions = ['short_text', 'long_text', 'single_choice', 'multiple_choice', 'boolean'].map(
    (kind) => ({ ...question, kind, options: ['A', 'B'] }),
  );
  const api = mockApi({
    ['GET /api/public/campaigns/orbit/' + key + '/']: { body: { ...design, questions } },
  });
  renderRoute('/p/orbit/' + key);
  expect(await screen.findByText('Questionnaire preview')).toBeVisible();
  expect(screen.getAllByRole('radio')).toHaveLength(4);
  expect(screen.getAllByRole('checkbox')).toHaveLength(2);
  expect(screen.getAllByRole('textbox')).toHaveLength(2);
  for (const role of ['radio', 'checkbox', 'textbox'])
    for (const control of screen.getAllByRole(role)) expect(control).toBeDisabled();
  expect(api.requests.every((r) => r.method === 'GET')).toBe(true);
});

const registrationPath = publicRequest.slice(4) + 'registrations/';
const published = { ...design, revision: 'current', questions: [] };
it('submits typed answers once without credentials and removes the form after receipt', async () => {
  const pending = deferred<FakeReply>();
  const questions = ['short_text', 'long_text', 'single_choice', 'multiple_choice', 'boolean'].map(
    (kind, i) => ({
      kind,
      id: 'q' + String(i),
      label: kind,
      required: true,
      options: ['A', 'B'],
      max_length: 10,
    }),
  );
  const api = mockApi({
    [publicRequest]: { body: { ...published, questions } },
    ['POST ' + registrationPath]: () => pending.promise,
  });
  const { user } = renderRoute(shared);
  await user.type(await screen.findByLabelText('Name'), 'Test');
  await user.type(screen.getByLabelText('Email'), 'visitor@example.com');
  await user.type(screen.getByLabelText('short_text'), 'Short');
  await user.type(screen.getByLabelText('long_text'), 'Long');
  await user.click(screen.getByRole('radio', { name: 'A' }));
  await user.click(screen.getByRole('radio', { name: 'No' }));
  const submit = screen.getByText('Join waitlist');
  await user.click(submit);
  expect(api.callsTo('POST', registrationPath)).toHaveLength(0);
  await user.click(screen.getByLabelText(/I agree/));
  await user.click(submit);
  expect(screen.getByRole('alert')).toHaveTextContent('multiple_choice');
  await user.click(screen.getByRole('checkbox', { name: 'B' }));
  await user.dblClick(submit);
  expect(submit).toBeDisabled();
  const calls = api.callsTo('POST', registrationPath);
  expect(calls).toHaveLength(1);
  expect(calls[0]?.init?.credentials).toBe('omit');
  expect(calls[0]?.body).toEqual({
    name: 'Test',
    email: 'visitor@example.com',
    consent: true,
    launch_opt_in: false,
    revision: 'current',
    answers: ['Short', 'Long', 'A', ['B'], false].map((value, i) => ({
      question: 'q' + String(i),
      value,
    })),
  });
  pending.resolve({ status: 202, body: { detail: 'accepted' } });
  expect(await screen.findByText(/request was received/)).toBeVisible();
  expect(screen.queryByLabelText('Email')).toBeNull();
});
it.each([
  [409, 'stale', /Questions changed/],
  [409, 'full', /waitlist is full/],
  [404, '', /waitlist is unavailable/],
  [429, '', /Too many/],
  [400, '', /Check your name/],
  [503, '', /could not confirm/],
] as const)('handles registration %s %s', async (status, detail, message) => {
  mockApi({
    [publicRequest]: { body: published },
    ['POST ' + registrationPath]: { status, body: { detail } },
  });
  const { user } = renderRoute(shared);
  await user.type(await screen.findByLabelText('Name'), 'Test');
  await user.type(screen.getByLabelText('Email'), 'visitor@example.com');
  await user.click(screen.getByLabelText(/I agree/));
  await user.click(screen.getByText('Join waitlist'));
  expect(await screen.findByText(message)).toBeVisible();
});
