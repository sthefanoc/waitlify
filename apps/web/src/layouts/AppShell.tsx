import { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router';
import { useAuth } from '../auth/auth-context';
import { Alert } from '../components/ui/Alert';
import { Button } from '../components/ui/Button';
import { focusRing } from '../components/ui/styles';
import { errorMessage } from '../lib/api';

interface NavItem {
  to: string;
  label: string;
}

const navItems: readonly NavItem[] = [
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/campaigns', label: 'Campaigns' },
  { to: '/settings', label: 'Settings' },
];

function navLinkClass({ isActive }: { isActive: boolean }): string {
  return [
    'block px-3 py-2 text-sm font-medium transition-colors',
    focusRing,
    isActive
      ? 'bg-indigo-50 text-indigo-700'
      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900',
  ].join(' ');
}

/** Authenticated application frame: header, primary navigation and sign out. */
export function AppShell() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState<string | null>(null);

  async function handleSignOut() {
    setSigningOut(true);
    setSignOutError(null);
    try {
      await signOut();
      void navigate('/login', { replace: true });
    } catch (error) {
      setSignOutError(errorMessage(error));
      setSigningOut(false);
    }
  }

  const startSignOut = () => {
    void handleSignOut();
  };

  const closeMenu = () => {
    setMenuOpen(false);
  };

  return (
    <div className="flex min-h-dvh flex-col bg-slate-50 text-slate-900">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-4 focus:left-4 focus:z-50 focus:rounded-md focus:bg-slate-900 focus:px-4 focus:py-2 focus:text-white"
      >
        Skip to content
      </a>

      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-8">
            <Link to="/dashboard" className={`text-lg font-semibold tracking-tight ${focusRing}`}>
              Waitlify
            </Link>
            <nav aria-label="Primary" className="hidden sm:block">
              <ul className="flex items-center gap-1">
                {navItems.map((item) => (
                  <li key={item.to}>
                    <NavLink to={item.to} className={navLinkClass}>
                      {item.label}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </nav>
          </div>

          <div className="flex items-center gap-3">
            {user ? (
              <span
                className="hidden max-w-56 truncate text-sm text-slate-500 md:block"
                title={user.email}
              >
                {user.email}
              </span>
            ) : null}
            <Button
              variant="secondary"
              className="hidden sm:inline-flex"
              loading={signingOut}
              loadingLabel="Signing out…"
              onClick={startSignOut}
            >
              Sign out
            </Button>
            <button
              type="button"
              className={`inline-flex items-center px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 sm:hidden ${focusRing}`}
              aria-expanded={menuOpen}
              aria-controls="mobile-menu"
              onClick={() => {
                setMenuOpen((open) => !open);
              }}
            >
              {menuOpen ? 'Close menu' : 'Menu'}
            </button>
          </div>
        </div>

        {menuOpen ? (
          <div id="mobile-menu" className="border-t border-slate-200 px-4 py-3 sm:hidden">
            <nav aria-label="Mobile">
              <ul className="space-y-1">
                {navItems.map((item) => (
                  <li key={item.to}>
                    <NavLink to={item.to} className={navLinkClass} onClick={closeMenu}>
                      {item.label}
                    </NavLink>
                  </li>
                ))}
              </ul>
            </nav>
            <div className="mt-3 border-t border-slate-200 pt-3">
              {user ? <p className="truncate px-3 text-sm text-slate-500">{user.email}</p> : null}
              <Button
                variant="secondary"
                fullWidth
                className="mt-3"
                loading={signingOut}
                loadingLabel="Signing out…"
                onClick={startSignOut}
              >
                Sign out
              </Button>
            </div>
          </div>
        ) : null}
      </header>

      {signOutError ? (
        <div className="mx-auto w-full max-w-6xl px-4 pt-4 sm:px-6">
          <Alert tone="error" title="Sign out failed">
            {signOutError}
          </Alert>
        </div>
      ) : null}

      <main id="main" tabIndex={-1} className="flex-1 focus:outline-none">
        <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-10">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
