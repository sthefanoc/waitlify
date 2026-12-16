import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
const slug = 'trial' + Date.now();
const button = (page, name) => page.getByRole('button', { name, exact: true }).click();
const fill = (page, name, value) => page.locator('[name="' + name + '"]').fill(value);
async function owner(browser, key) {
  const page = await browser.newPage();
  const email = key + slug + '@example.com';
  const password = 'Disposable-cactus-84!';
  await page.goto('/register');
  for (const [name, value] of Object.entries({
    first_name: 'Test',
    last_name: 'Owner',
    email,
    password,
    confirm_password: password,
  }))
    await fill(page, name, value);
  await button(page, 'Create account');
  await page.waitForURL('**/login', { timeout: 5000 });
  await fill(page, 'email', email);
  await fill(page, 'password', password);
  await button(page, 'Sign in');
  await page.waitForURL('**/dashboard');
  return page;
}
test('publish, isolate owners, collect answers and deliver confirmation', async ({
  browser,
  page,
  request,
}) => {
  expect((await request.get('/api/ready/')).status()).toBe(200);
  const a = await owner(browser, 'a');
  await a.goto('/campaigns/new');
  await fill(a, 'name', slug);
  await fill(a, 'slug', slug);
  await button(a, 'Create campaign');
  await button(a, 'Activate');
  const path = '/api' + new URL(a.url()).pathname + '/';
  await button(a, 'Open questionnaire builder');
  await button(a, 'Add question');
  await a.locator('#question-0').fill('Preferred city');
  await button(a, 'Save questionnaire');
  await expect(a.getByText('Questionnaire saved.')).toBeVisible();
  await button(a, 'Save and publish');
  await expect(a.getByText('Public page · Published')).toBeVisible();
  await button(a, 'View payment settings');
  await expect(a.getByText(/Stripe test mode ·/)).toBeVisible();
  await button(a, 'Manage domains');
  await fill(a, 'hostname', slug);
  await button(a, 'Claim subdomain');
  await expect(a.getByText(slug + '.pages.localhost', { exact: false }).first()).toBeVisible();
  const alias = 'http://' + slug + '.pages.localhost:58100';
  const ask = '/internal/certificate/?domain=';
  expect(
    (await request.get(ask + new URL(alias).hostname, { headers: { Host: 'api:8000' } })).status(),
  ).toBe(204);
  expect(
    (await request.get(ask + 'unknown.example.org', { headers: { Host: 'api:8000' } })).status(),
  ).toBe(403);
  await page.goto(alias);
  await page.getByLabel('Preferred city').fill('Recife');
  const email = slug + '@example.com';
  await fill(page, 'name', 'Tester');
  await fill(page, 'email', email);
  await page.locator('[name=consent]').check();
  const audit = await new AxeBuilder({ page }).analyze();
  expect(audit.violations.filter((v) => v.impact === 'critical').map((v) => v.id)).toEqual([]);
  await button(page, 'Join waitlist');
  await expect(page.getByText(/Thank you/)).toBeVisible();
  expect(
    (await request.get('/api/auth/me/', { headers: { Host: new URL(alias).host } })).status(),
  ).toBe(404);
  expect((await (await a.request.get(path + 'leads/analytics/')).json()).total).toBe(1);
  const b = await owner(browser, 'b');
  for (const suffix of ['', 'domains/', 'payments/', 'leads/analytics/'])
    expect((await b.request.get(path + suffix)).status()).toBe(404);
  const csrf = (await (await a.request.get('/api/auth/csrf/')).json()).csrf_token;
  const headers = { 'X-CSRFToken': csrf };
  expect(
    (
      await a.request.put(path + 'payments/', {
        headers,
        data: { price: { amount: 500, currency: 'usd' } },
      })
    ).status(),
  ).toBe(409);
  expect(
    (await a.request.post('/api/billing/', { headers, data: { action: 'checkout' } })).status(),
  ).toBe(503);
  const exportFile = await a.request.post(path + 'leads/export/', { headers, data: {} });
  expect(await exportFile.text()).toContain(email);
  const onboarding = a.waitForResponse(
    (r) => r.url().endsWith(path + 'payments/') && r.request().method() === 'POST',
  );
  await button(a, 'Connect Stripe');
  expect((await onboarding).status()).toBe(503);
  await expect(a.getByRole('alert')).toContainText('Please try again shortly');

  expect(
    (
      await a.request.post(path + 'domains/', {
        headers,
        data: { action: 'custom', hostname: 'join.example.org' },
      })
    ).status(),
  ).toBe(409);
  await expect
    .poll(
      async () =>
        (await (await request.get('http://127.0.0.1:58125/api/v1/messages')).text()).includes(
          email,
        ),
      { timeout: 25000 },
    )
    .toBeTruthy();
});
