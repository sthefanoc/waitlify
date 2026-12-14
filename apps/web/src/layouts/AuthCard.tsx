import type { ReactNode } from 'react';
import { Link } from 'react-router';
import { focusRing } from '../components/ui/styles';

interface AuthCardProps {
  title: string;
  description?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}

/** Centered, responsive card layout shared by the public account pages. */
export function AuthCard({ title, description, footer, children }: AuthCardProps) {
  return (
    <div className="flex min-h-dvh flex-col bg-slate-50 text-slate-900">
      <header className="px-6 py-6">
        <Link to="/" className={`text-lg font-semibold tracking-tight ${focusRing}`}>
          Waitlify
        </Link>
      </header>
      <main
        id="main"
        className="flex flex-1 items-start justify-center px-4 pb-16 sm:items-center sm:px-6"
      >
        <div className="w-full max-w-md">
          <div className="rounded-2xl border border-slate-200 bg-white px-6 py-8 shadow-sm sm:px-10">
            <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
            {description ? <div className="mt-2 text-sm text-slate-600">{description}</div> : null}
            <div className="mt-8">{children}</div>
          </div>
          {footer ? <div className="mt-6 text-center text-sm text-slate-600">{footer}</div> : null}
        </div>
      </main>
    </div>
  );
}
