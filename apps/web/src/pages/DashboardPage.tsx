import { Link } from 'react-router';
import { useAuth } from '../auth/auth-context';
import { textLink } from '../components/ui/styles';
import { usePageTitle } from '../hooks/usePageTitle';
import { displayName, greetingName } from '../lib/user';

export function DashboardPage() {
  usePageTitle('Dashboard');
  const { user } = useAuth();

  return (
    <div className="space-y-8">
      <section aria-labelledby="dashboard-heading">
        <h1 id="dashboard-heading" className="text-2xl font-semibold tracking-tight sm:text-3xl">
          Welcome, {greetingName(user)}
        </h1>
        <p className="mt-2 text-slate-600">Manage your campaigns and account settings.</p>
      </section>

      <div className="grid gap-6 lg:grid-cols-3">
        <section
          aria-labelledby="campaigns-heading"
          className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center lg:col-span-2"
        >
          <h2 id="campaigns-heading" className="font-semibold">
            Your campaigns
          </h2>
          <p className="mx-auto mt-2 max-w-md text-sm text-slate-600">
            <Link className={textLink} to="/campaigns">
              View campaigns
            </Link>{' '}
            or{' '}
            <Link className={textLink} to="/campaigns/new">
              create a campaign
            </Link>
            .
          </p>
        </section>

        <section
          aria-labelledby="account-heading"
          className="rounded-xl border border-slate-200 bg-white p-6"
        >
          <h2 id="account-heading" className="font-semibold">
            Your account
          </h2>
          <dl className="mt-4 space-y-3 text-sm">
            <div>
              <dt className="text-slate-500">Name</dt>
              <dd className="font-medium break-words">{displayName(user)}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Email</dt>
              <dd className="font-medium break-all">{user?.email}</dd>
            </div>
          </dl>
          <p className="mt-6 text-sm">
            <Link to="/settings" className={textLink}>
              Manage account settings
            </Link>
          </p>
        </section>
      </div>
    </div>
  );
}
