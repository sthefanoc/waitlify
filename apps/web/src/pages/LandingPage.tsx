import { Link } from 'react-router';
import { HealthStatus } from '../components/HealthStatus';
import { focusRing } from '../components/ui/styles';
import { usePageTitle } from '../hooks/usePageTitle';

interface Feature {
  title: string;
  description: string;
}

const features: readonly Feature[] = [
  {
    title: 'Capture interest',
    description: 'Publish a focused sign-up page and start collecting early adopters in minutes.',
  },
  {
    title: 'Understand demand',
    description: 'Ask optional questions and filter responses by campaign.',
  },
  {
    title: 'Keep data yours',
    description: 'Manage campaign access and export your own signup data.',
  },
];

export function LandingPage() {
  usePageTitle(null);

  return (
    <div className="flex min-h-dvh flex-col bg-white text-slate-900">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-md focus:bg-slate-900 focus:px-4 focus:py-2 focus:text-white"
      >
        Skip to content
      </a>

      <header className="border-b border-slate-200">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-6 py-4">
          <Link to="/" className={`text-lg font-semibold tracking-tight ${focusRing}`}>
            Waitlify
          </Link>
          <nav aria-label="Site" className="flex items-center gap-2 sm:gap-4">
            <a
              href="/api/docs/"
              className={`hidden text-sm font-medium text-slate-600 hover:text-slate-900 sm:inline ${focusRing}`}
            >
              API docs
            </a>
            <Link
              to="/login"
              className={`px-2 py-1.5 text-sm font-medium text-slate-700 hover:text-slate-900 ${focusRing}`}
            >
              Sign in
            </Link>
            <Link
              to="/register"
              className={`bg-indigo-600 px-3 py-1.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500 ${focusRing}`}
            >
              Get started
            </Link>
          </nav>
        </div>
      </header>

      <main id="main" tabIndex={-1} className="flex-1 focus:outline-none">
        <section
          aria-labelledby="hero-heading"
          className="mx-auto max-w-5xl px-6 pt-20 pb-16 sm:pt-28"
        >
          <p className="text-sm font-semibold tracking-wide text-indigo-600 uppercase">
            Developer preview
          </p>
          <h1
            id="hero-heading"
            className="mt-4 max-w-3xl text-4xl font-semibold tracking-tight text-balance sm:text-5xl"
          >
            Turn launch interest into a waitlist you can act on.
          </h1>
          <p className="mt-6 max-w-2xl text-lg text-pretty text-slate-600">
            Waitlify is in development. Create an account to explore the workspace. Campaigns and
            signups are coming later.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              to="/register"
              className={`bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-500 ${focusRing}`}
            >
              Create an account
            </Link>
            <Link
              to="/dashboard"
              className={`border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 ${focusRing}`}
            >
              Go to dashboard
            </Link>
          </div>
        </section>

        <section aria-labelledby="features-heading" className="mx-auto max-w-5xl px-6 pb-16">
          <h2 id="features-heading" className="text-sm font-semibold text-slate-500">
            What&apos;s coming
          </h2>
          <ul className="mt-4 grid gap-6 sm:grid-cols-3">
            {features.map((feature) => (
              <li key={feature.title} className="rounded-xl border border-slate-200 p-6">
                <h3 className="font-semibold">{feature.title}</h3>
                <p className="mt-2 text-sm text-slate-600">{feature.description}</p>
              </li>
            ))}
          </ul>
        </section>

        <div className="mx-auto max-w-5xl px-6 pb-24">
          <HealthStatus />
        </div>
      </main>

      <footer className="border-t border-slate-200">
        <div className="mx-auto max-w-5xl px-6 py-6 text-sm text-slate-500">
          &copy; {new Date().getFullYear()} Waitlify
        </div>
      </footer>
    </div>
  );
}
