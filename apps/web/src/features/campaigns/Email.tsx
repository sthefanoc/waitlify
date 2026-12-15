import { useState } from 'react';
import { Button } from '../../components/ui/Button';
import { apiRequest, errorMessage } from '../../lib/api';

interface Summary {
  notify_at: string | null;
  announced_at: string | null;
  eligible: number;
  deliveries: { kind: string; state: string; total: number }[];
}

export function Email({ id }: { id: string }) {
  const [info, setInfo] = useState<Summary>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [date, setDate] = useState('');
  async function update(when?: string | null) {
    setBusy(true);
    setError('');
    try {
      const response = await apiRequest(
        '/api/campaigns/' + id + '/email/',
        when === undefined ? {} : { method: 'PUT', body: { notify_at: when } },
      );
      setInfo(response as Summary);
      setDate('');
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">Campaign email</h2>
        <Button variant="ghost" disabled={busy} onClick={() => void update()}>
          {info ? 'Refresh status' : 'View email settings'}
        </Button>
      </div>
      {info && (
        <>
          <p>
            New signups receive a receipt. {info.eligible} currently opted in for one launch email.
          </p>
          <p role="status">
            {info.announced_at
              ? 'Launch dispatch started ' + new Date(info.announced_at).toLocaleString()
              : info.notify_at
                ? 'Scheduled for ' + new Date(info.notify_at).toLocaleString()
                : 'No launch email scheduled.'}
          </p>
          {!info.announced_at && (
            <>
              <p>
                Publish first. This schedule is independent of the countdown. You can change or
                cancel it until dispatch starts. Unpublishing cancels the schedule.
              </p>
              <form
                className="flex flex-wrap items-end gap-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  if (date) void update(new Date(date).toISOString());
                }}
              >
                <label>
                  Launch time (local)
                  <input
                    className="block rounded border p-2"
                    type="datetime-local"
                    required
                    value={date}
                    onChange={(e) => {
                      setDate(e.target.value);
                    }}
                  />
                </label>
                <Button type="submit" disabled={busy}>
                  {info.notify_at ? 'Reschedule' : 'Schedule launch'}
                </Button>
                {info.notify_at && (
                  <Button
                    variant="ghost"
                    type="button"
                    disabled={busy}
                    onClick={() => void update(null)}
                  >
                    Cancel launch
                  </Button>
                )}
              </form>
            </>
          )}
          <h3 className="font-semibold">Delivery totals</h3>
          {info.deliveries.length === 0 && <p>No deliveries yet.</p>}
          <ul>
            {info.deliveries.map((row) => (
              <li key={row.kind + row.state}>
                {row.kind} · {row.state} · {row.total}
              </li>
            ))}
          </ul>
          <p className="text-sm">
            Sent means accepted by the mail server. Failed or unknown deliveries need operator
            review and will not retry.
          </p>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

export function Unsubscribe() {
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState('');
  async function submit() {
    setBusy(true);
    setError('');
    try {
      const result = await fetch('/api/public/unsubscribe/', {
        method: 'POST',
        credentials: 'omit',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: location.hash.slice(1) }),
      });
      if (!result.ok) {
        setError('Could not unsubscribe. Check the original link and try again.');
        return;
      }
      setDone(true);
    } catch {
      setError('Connection failed. Please try again.');
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="mx-auto max-w-lg space-y-5 p-8">
      <h1 className="text-2xl font-semibold">Launch email preferences</h1>
      <p>
        This affects only the launch email for this registration. Your place on the waitlist is
        unchanged.
      </p>
      {done ? (
        <p role="status">You are unsubscribed.</p>
      ) : (
        <Button disabled={busy} onClick={() => void submit()}>
          Unsubscribe
        </Button>
      )}
      {error && <p role="alert">{error}</p>}
    </main>
  );
}
