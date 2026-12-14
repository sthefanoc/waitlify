import { useBackendHealth } from '../hooks/useBackendHealth';
import type { HealthState } from '../lib/health';

interface StatusCopy {
  label: string;
  description: string;
  indicator: string;
}

const statusCopy: Record<HealthState, StatusCopy> = {
  checking: {
    label: 'Checking backend…',
    description: 'Contacting the Waitlify API.',
    indicator: 'bg-amber-400 motion-safe:animate-pulse',
  },
  online: {
    label: 'Backend online',
    description: 'The Waitlify API responded to its health check.',
    indicator: 'bg-emerald-500',
  },
  offline: {
    label: 'Backend unavailable',
    description: 'The API health check failed. Check the server and try again.',
    indicator: 'bg-rose-500',
  },
};

export function HealthStatus() {
  const { state, refresh } = useBackendHealth();
  const { label, description, indicator } = statusCopy[state];

  return (
    <section
      aria-labelledby="system-status-heading"
      className="rounded-xl border border-slate-200 bg-slate-50 p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 id="system-status-heading" className="text-sm font-semibold text-slate-500">
          System status
        </h2>
        <button
          type="button"
          onClick={refresh}
          className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
        >
          Check again
        </button>
      </div>
      <p role="status" aria-live="polite" className="mt-4 flex items-center gap-2">
        <span aria-hidden="true" className={`inline-block size-2.5 rounded-full ${indicator}`} />
        <span className="font-medium">{label}</span>
      </p>
      <p className="mt-1 text-sm text-slate-600">{description}</p>
    </section>
  );
}
