import { Navigate, Outlet, useLocation, type Location } from 'react-router';
import { Button } from '../components/ui/Button';
import { Spinner } from '../components/ui/Spinner';
import { safeRedirectPath } from '../lib/redirect';
import { useSession } from './auth-context';
import { readAuthState, type AuthLocationState } from './location-state';

function pathOf(location: Location): string {
  return `${location.pathname}${location.search}${location.hash}`;
}

export function SessionLoading() {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex min-h-dvh items-center justify-center gap-3 bg-slate-50 text-sm text-slate-600"
    >
      <Spinner className="size-5 text-indigo-600" />
      Restoring your session…
    </div>
  );
}

function SessionUnavailable({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="flex min-h-dvh items-center justify-center bg-slate-50 px-6">
      <div
        role="alert"
        className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm"
      >
        <h1 className="text-lg font-semibold text-slate-900">
          We couldn&apos;t check your session
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Waitlify is temporarily unreachable. Check your connection and try again.
        </p>
        <Button className="mt-6" onClick={onRetry}>
          Try again
        </Button>
      </div>
    </div>
  );
}

/** Renders child routes only for a signed-in user; otherwise redirects to sign in. */
export function RequireAuth() {
  const { status, restore } = useSession();
  const location = useLocation();

  if (status === 'idle' || status === 'loading') {
    return <SessionLoading />;
  }
  if (status === 'error') {
    return <SessionUnavailable onRetry={restore} />;
  }
  if (status === 'anonymous') {
    const state: AuthLocationState = { from: pathOf(location) };
    return <Navigate to="/login" replace state={state} />;
  }
  return <Outlet />;
}

/**
 * Renders child routes (sign in, register) only for visitors without a session. A
 * signed-in user is sent to the page they originally asked for, or the dashboard.
 */
export function GuestOnly() {
  const { status } = useSession();
  const location = useLocation();

  if (status === 'idle' || status === 'loading') {
    return <SessionLoading />;
  }
  if (status === 'authenticated') {
    return <Navigate to={safeRedirectPath(readAuthState(location.state).from)} replace />;
  }
  // Anonymous visitors, and visitors whose session check failed, can still try to sign in.
  return <Outlet />;
}
