# Waitlify

Waitlify is a waitlist platform in development. Milestone 01 provided a live API connection indicator, a custom Django identity model, PostgreSQL persistence and an OpenAPI contract. Milestone 02 adds email-based accounts with session authentication: registration, sign-in, sign-out, profile edits, password change and password reset by email. Milestone 03 adds private campaign management. Milestone 04 adds customizable public pages. Milestone 05 adds a questionnaire builder and read-only visitor previews. Milestone 06 opens published waitlists to registrations. Milestone 07 adds owner lead reporting. Milestone 08 queues receipts, launch announcements and password resets. Milestone 09 adds optional test-mode Stripe Connect reservations. Milestone 10 adds account-wide quotas and sandbox Stripe Billing. Milestone 11 adds managed subdomains and DNS-verified custom hostnames.

## Local setup

Use Python 3.12, Node 24 with npm, Git and Docker with Compose v2 or newer. Run from a fresh checkout of `staging`, the base branch for all work.

```sh
git clone -b staging https://github.com/sthefanoc/waitlify.git
cd waitlify
cp .env.example .env
docker compose up -d --wait
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r apps/api/requirements.txt
python apps/api/manage.py migrate
docker compose --profile jobs up -d --build worker beat
python apps/api/manage.py runserver 127.0.0.1:8001
```

In another terminal from the repository root run

```sh
cd apps/web
npm ci
npm run dev
```

Open [Waitlify](http://127.0.0.1:5173). Use `127.0.0.1`, not `localhost`, in the browser. Session and CSRF cookies are scoped to the host name, and password reset links point at `DJANGO_FRONTEND_URL`, which defaults to `http://127.0.0.1:5173`.

Check the same route through both servers.

```sh
curl -fsS http://127.0.0.1:8001/api/health/
curl -fsS http://127.0.0.1:5173/api/health/
```

Both should return HTTP 200 with `{"status":"ok"}`. This is a liveness check. Verify database access independently with `docker compose exec db psql -U waitlify -c 'select current_database()'`.

Use only disposable local data. The example key and password are public development defaults. Keep the password in DATABASE_URL consistent with POSTGRES_PASSWORD. PostgreSQL initializes credentials on first volume creation. Stop servers with Ctrl+C and run `docker compose down` to retain the volume. The database binds to loopback port 55432.

### Upgrading an existing checkout

Milestone 02 replaces `username` with a canonical email address. Migration `0002_canonicalize_user_emails` lowercases and trims every stored email, falling back to `username` when `email` is blank. It aborts without changing data when a row has no usable address or when two rows collapse to the same address, and lists only user UUIDs in the error. Resolve those rows in the admin or shell, then run `python apps/api/manage.py migrate` again. Recreating the disposable local volume with `docker compose down -v` is the simpler option when local data does not matter.

## Accounts and authentication

Create an administrator with `python apps/api/manage.py createsuperuser`. It prompts for an email address and password; there is no username.

The React client provides these routes.

| Route | Access | Purpose |
| --- | --- | --- |
| `/register` | Anonymous | Create an account. The server always answers with the same acknowledgement. |
| `/login` | Anonymous | Start a session. Honours a safe in-app return path. |
| `/forgot-password` | Anonymous | Request a password reset email. |
| `/reset-password/:uid/:token` | Anonymous | Choose a new password from an emailed link. |
| `/dashboard` | Signed in | Default destination after sign-in. |
| `/settings` | Signed in | Edit first and last name, change password. |

Open [Mailpit](http://127.0.0.1:58025) for local email. Use synthetic addresses only. Mailpit captures messages independently of database deletion. Clear it after testing. Keep SMTP on loopback port 51025 and leave relay disabled. Rebuild the jobs profile after backend edits. Use `docker compose --profile jobs down` to stop all services.

Publish a campaign, submit a registration with optional launch permission and check the receipt. Under **Campaign email**, open settings and select a future local time. Refresh status to inspect aggregate results. The countdown does not send mail. See the [API and recovery guide](docs/api/email.md), [decision](docs/decisions/0008-email.md) and [validation record](docs/milestones/08-celery-based-email-workflows.md).

The host uses `CELERY_BROKER_URL` on Redis port 56379 and `CACHE_URL` on an independent Redis port 56380. Compose supplies internal addresses. SMTP uses `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD`. Keep credentials outside Git.

Registration does not sign the caller in, and there is no email verification step yet. Sign in after registering.

These optional environment variables affect authentication. Defaults suit local development.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_FRONTEND_URL` | `http://127.0.0.1:5173` | Trusted origin used to build links in emails. Never derived from the request `Host`. |
| `DJANGO_PASSWORD_RESET_TIMEOUT` | `3600` | Reset link lifetime in seconds. |
| `DJANGO_EMAIL_BACKEND` | SMTP (Mailpit) | Django email backend. |
| `DJANGO_EMAIL_FILE_PATH` | `apps/api/var/emails` | Output directory for the file-based backend. |
| `DJANGO_DEFAULT_FROM_EMAIL` | `Waitlify <no-reply@localhost>` | Sender address. |
| `DJANGO_SECURE_COOKIES` | opposite of `DJANGO_DEBUG` | Marks session and CSRF cookies `Secure`. Must be false for plain HTTP local use. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | empty | Extra origins allowed for unsafe requests. Not needed when the browser uses the Vite proxy. |
| `DJANGO_NUM_PROXIES` | `0` | Number of trusted reverse proxies in front of Django. Controls which client IP throttles use. |

Endpoints, throttle rates and security behavior are documented in the [authentication API reference](docs/api/authentication.md). Registration is limited to five attempts per hour per IP address, so repeated local testing may return HTTP 429. Redis shares throttle counters across API workers.

## Campaigns

Run `python apps/api/manage.py migrate` with the virtual environment active, sign in and open **Campaigns** from the dashboard. Use `/campaigns/new` to create a private draft, then open `/campaigns/:id` to change status or `/campaigns/:id/edit` to change its details. Activation does not publish a page. Deletion permanently releases the slug.

To check isolation locally, use two independent browser profiles. Create a campaign in each and try opening the other profile’s detail URL. Expect a missing campaign and no matching search result. See the [campaign contract](docs/api/campaigns.md) for authenticated write checks.

### Public pages

Apply campaign migration 0002 before starting the API. Existing campaigns stay private. On a campaign detail page, customize the brand, headline, supporting text, copy button, palette and alignment. Set an optional launch date under **Edit campaign** and enable its countdown to midnight UTC. **Save page** persists a private preview or updates a live page immediately. Choose **Activate**, then **Save and publish** and **Copy public URL**. Open the link in a signed-out window. The share button still copies the link independently of registration.

Unpublishing, pausing, archiving, changing the slug or deleting invalidates the old link on subsequent requests. Share the new URL after republishing or renaming the slug. See [publication rules](docs/decisions/0004-public-pages.md), [acceptance checks](docs/milestones/04-public-pages-and-customization.md) and the [draft article](blog/04-public-campaign-pages-and-customization.md).

## Dynamic questionnaires

After migrating, open a campaign and choose **Open questionnaire builder**. Add up to 25 questions, adjust required flags and text limits or choice options, then use Move up and Move down to order them. The builder previews your unsaved draft with the saved page theme. Save questionnaire commits the entire list and updates an existing publication immediately. Discard and reload replaces local edits with the server version. Leaving the page discards unsaved edits.

Owner previews have disabled controls. See the [API](docs/api/questionnaires.md), [decision](docs/decisions/0005-questionnaires.md), [acceptance checks](docs/milestones/05-dynamic-questionnaire-builder.md) and [draft article](blog/05-dynamic-questionnaire-builder.md).

## Lead registration

Apply all migrations before deploying both clients. **Existing active published links now accept registrations**, even without questions. Unpublish first if necessary. Review the copy, remove sensitive questions and provide an organizer contact in the supporting text. Set a positive capacity under Edit campaign or leave it blank for unlimited places. Open the published URL anonymously, answer required questions, consent and select Join waitlist. The acknowledgement deliberately says nothing about prior submissions.

Celery Beat schedules the purge daily at 03:00 UTC. Run `python apps/api/manage.py purge_leads` manually after missed runs. It permanently deletes leads aged 180 days with their answers and deliveries. See the [registration contract and removal procedure](docs/api/registrations.md), [decision](docs/decisions/0006-registration.md), [checks](docs/milestones/06-lead-registration-and-data-protection.md) and [draft article](blog/06-lead-registration-and-data-protection.md).

## Lead dashboard

Run migrations and restart the API after upgrading. Open a campaign and expand **Leads and analytics**. Choose a saved question and selection or search by name, email and inclusive UTC dates. Apply filters before exporting. Select a name for the original answers. Reopen the panel to refresh campaign totals.

CSV files contain personal data. Restrict access, use them only for the agreed waitlist purpose and remove copies when registrations expire or are removed. The database purge cannot recall downloads.

See the [API](docs/api/leads.md), [decision](docs/decisions/0007-lead-reporting.md), [acceptance checks](docs/milestones/07-lead-dashboard-export-and-analytics.md) and [article](blog/07-lead-dashboard-export-and-analytics.md).

## Paid reservations

Campaigns start free. Install the updated requirements, migrate and rebuild worker and beat using the setup above. Use only a Stripe sandbox configured for Connect. Set `STRIPE_SECRET_KEY` to a test secret in the ignored root .env and `STRIPE_WEBHOOK_SECRET` to the signing secret for connected account events. Keep both out of Vite. Restart Django and recreate the jobs after configuration changes. Empty values disable Stripe.

With an authorized sandbox and Stripe CLI, run `stripe listen --forward-connect-to http://127.0.0.1:8001/api/stripe/webhook/` and use the listener's signing secret for local development. Use the exact frontend origin configured in `DJANGO_FRONTEND_URL`. Under Reservations, open payment settings, complete hosted onboarding, return to the campaign and refresh. Choose a test price. Register in the same browser tab through the public link, then check payment status. Use only test data and Mailpit. Check the [contract and recovery guide](docs/api/payments.md), [architecture decision](docs/decisions/0009-stripe-connect.md) and [verification record](docs/milestones/09-stripe-connect-and-payment-processing.md) before testing.

## Checks

From the root with the virtual environment active and PostgreSQL running, use

```sh
(
  cd apps/api
  ruff check .
  ruff format --check .
  python manage.py check
  python manage.py makemigrations --check --dry-run
  python manage.py migrate --noinput
  python manage.py spectacular --validate --fail-on-warn --file /tmp/schema.yml
  pytest
)
(
  cd apps/web
  npm run format:check
  npm run lint
  npm test
  npm run build
)
```

pytest-django creates a separate test database. Use a local role allowed to create databases. Constraint, transaction and concurrency tests require PostgreSQL. Format Python with `ruff format apps/api` and frontend sources with `cd apps/web && npx prettier --write src`.

## Project guide

- [Architecture and stack](docs/architecture/overview.md)
- [Data model](docs/architecture/data-model.md)
- [Authentication API reference](docs/api/authentication.md)
- [Campaign API](docs/api/campaigns.md), [ownership decision](docs/decisions/0003-campaign-ownership.md), [acceptance checks](docs/milestones/03-multi-tenancy-and-campaigns.md) and [draft article](blog/03-django-multi-tenancy-campaign-management.md)
- Decisions: [0001 foundation](docs/decisions/0001-foundation.md), [0002 session authentication](docs/decisions/0002-session-authentication.md)
- Milestone checklists: [01 foundation](docs/milestones/01-foundation.md), [02 authentication](docs/milestones/02-authentication.md)
- Engineering articles: [01 monorepo](blog/01-building-a-django-react-monorepo.md), [02 session authentication](blog/02-django-react-session-authentication.md)
- [Contribution workflow](AGENTS.md)

## License pending

MIT is recommended for straightforward reuse with attribution. The owner has yet to approve a license. Public visibility alone does not grant an open-source license.

Browse [Swagger UI](http://127.0.0.1:8001/api/docs/) or download the [OpenAPI schema](http://127.0.0.1:8001/api/schema/). Django reads the root environment file with django-environ. The template enables local debug mode. Keep debug disabled and supply independent credentials outside local development. React uses strict TypeScript and Tailwind via Vite. Django defaults to authenticated session access. Public campaign reads and registration, health, documentation and the public authentication endpoints are explicit exceptions.

## Creator billing sandbox

Run migrations and rebuild worker and beat as above. Open Campaigns → Plans and billing. Existing accounts start on Free without any Stripe setup. Free includes two active campaigns and 500 retained leads. Pro costs US$19 monthly for 25 active campaigns and 25,000 retained leads. Both include all other tools, including Connect reservations. Existing rows survive a downgrade.

For hosted tests use an existing sandbox only. Set STRIPE_SECRET_KEY to a test key and BILLING_PRICE_ID to a licensed USD 19 monthly recurring price. Configure the default Customer Portal for payment updates, invoice payment and cancellation at period end. Disable price and quantity changes. Use test cards only and disable outbound email. Forward platform events separately from connected events.

~~~sh
stripe listen --events checkout.session.completed,customer.subscription.created,customer.subscription.updated,customer.subscription.deleted,invoice.paid,invoice.payment_failed --forward-to http://127.0.0.1:8001/api/billing/webhook/
~~~

Put this listener's signing secret in BILLING_WEBHOOK_SECRET locally. Keep STRIPE_WEBHOOK_SECRET for Connect. Restart API and jobs. Refresh usage after delivery. See the [contract](docs/api/billing.md), [decision](docs/decisions/0010-billing.md) and [verification checklist](docs/milestones/10-subscription-plans-and-feature-quotas.md).

## Campaign domains

Run the setup above including migrations, Redis, worker and Beat. Use `CAMPAIGN_ZONE=pages.localhost` locally. Keep `DJANGO_ALLOWED_HOSTS` limited to exact application hosts and set `DJANGO_FRONTEND_URL` to the dashboard origin. Run `npm run build` in `apps/web` after frontend changes. Django reads this build for aliases while Vite serves the dashboard.

Open a campaign, choose **Manage domains**, claim a disposable label such as `demo`, then activate and publish. Open [demo.pages.localhost](http://demo.pages.localhost:8001/) with Django running on port 8001. If wildcard localhost resolution is unavailable, try `curl --resolve demo.pages.localhost:8001:127.0.0.1 http://demo.pages.localhost:8001/`. Removed managed names stay retired. The canonical share URL remains available independently.

Free allows two managed names. Pro allows 25 managed and five custom. Use `cd apps/api && pytest modules/campaigns/tests/test_domains.py` for simulated DNS with two owners. Localhost is unsuitable as a public CNAME target. See the [domain contract](docs/api/domains.md), [DNS and TLS decision](docs/decisions/0011-domains.md), [validation record](docs/milestones/11-subdomains-and-custom-domains.md) and [draft](blog/11-subdomains-and-custom-domains.md).

## Release rehearsal

Use the [deployment and recovery guide](docs/operations.md) and [release decision](docs/decisions/0012-release.md). Keep the disposable project name below. It isolates the browser database, throttle counters, broker and mail from development. Start fresh for each run. Only use the cleanup command on this synthetic project.

```sh
docker compose -p waitlify12 -f compose.smoke.yml up -d --build --wait
sh infrastructure/check-release.sh
(cd apps/web && npm ci && npx playwright install chromium && npx playwright test)
docker compose -p waitlify12 -f compose.smoke.yml down -v
```

Open http://127.0.0.1:58100 before cleanup. Mailpit runs on 58125. The script needs curl, OpenSSL and loopback port 58443. It validates release configuration and checks TLS with an ephemeral local issuer. The browser runs against the built app over loopback HTTP. Review [Milestone 12](docs/milestones/12-production-readiness-security-and-deployment.md) before any release. Payments remain test-only.
