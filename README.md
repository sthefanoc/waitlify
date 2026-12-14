# Waitlify

Waitlify is a waitlist platform in development. Milestone 01 provides a live API connection indicator, a custom Django identity model, PostgreSQL persistence and an OpenAPI contract. Registration, campaigns and payments are future milestones.

## Local setup

Use Python 3.12, Node 24 with npm, Git and Docker with Compose v2 or newer. Run from a fresh checkout. After the foundation PR merges, replace `feat/project-foundation` with `staging`.

```sh
git clone -b feat/project-foundation https://github.com/sthefanoc/waitlify.git
cd waitlify
cp .env.example .env
docker compose up -d --wait
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r apps/api/requirements.txt
python apps/api/manage.py migrate
python apps/api/manage.py runserver 127.0.0.1:8001
```

In another terminal from the repository root run

```sh
cd apps/web
npm ci
npm run dev
```

Open [Waitlify](http://127.0.0.1:5173). Check the same route through both servers.

```sh
curl -fsS http://127.0.0.1:8001/api/health/
curl -fsS http://127.0.0.1:5173/api/health/
```

Both should return HTTP 200 with `{"status":"ok"}`. This is a liveness check. Verify database access independently with `docker compose exec db psql -U waitlify -c 'select current_database()'`.

Use only disposable local data. The example key and password are public development defaults. Keep the password in DATABASE_URL consistent with POSTGRES_PASSWORD. PostgreSQL initializes credentials on first volume creation. Stop servers with Ctrl+C and run `docker compose down` to retain the volume. The database binds to loopback port 55432.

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

pytest-django creates a separate test database. Use a local role allowed to create databases. Format Python with `ruff format apps/api` and frontend sources with `cd apps/web && npx prettier --write src`.

## Project guide

- [Architecture and stack](docs/architecture/overview.md)
- [Milestone checklist](docs/milestones/01-foundation.md)
- [Engineering article](blog/01-building-a-django-react-monorepo.md)
- [Contribution workflow](AGENTS.md)

## License pending

MIT is recommended for straightforward reuse with attribution. The owner has yet to approve a license. Public visibility alone does not grant an open-source license.

Browse [Swagger UI](http://127.0.0.1:8001/api/docs/) or download the [OpenAPI schema](http://127.0.0.1:8001/api/schema/). Django reads the root environment file with django-environ. The template enables local debug mode. Keep debug disabled and supply independent credentials outside local development. React uses strict TypeScript and Tailwind via Vite. Django defaults to authenticated session access. Health and documentation are public.
