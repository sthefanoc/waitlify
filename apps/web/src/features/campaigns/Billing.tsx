import { useState } from 'react';
import { apiRequest, errorMessage } from '../../lib/api';
import { Button } from '../../components/ui/Button';

interface Limits {
  active: number;
  leads: number;
}
interface Info {
  plan: 'Free' | 'Pro';
  plans: Record<'Free' | 'Pro', Limits>;
  used: Limits;
  status: string;
  ends: string | null;
  grace: string | null;
  cancel: boolean;
  portal: boolean;
}
export function Billing() {
  const [info, set] = useState<Info>();
  const [busy, wait] = useState(false);
  const [error, fail] = useState('');
  async function load(action?: 'checkout' | 'portal') {
    wait(true);
    fail('');
    try {
      const path = '/api/billing/';
      if (!action) {
        set((await apiRequest(path)) as Info);
        return;
      }
      const { url } = (await apiRequest(path, { method: 'POST', body: { action } })) as {
        url: string;
      };
      if (
        !url.startsWith(
          action === 'portal' ? 'https://billing.stripe.com/' : 'https://checkout.stripe.com/',
        )
      )
        throw new Error();
      location.assign(url);
    } catch (e) {
      fail(errorMessage(e));
    } finally {
      wait(false);
    }
  }
  return (
    <section
      aria-label="Subscription"
      className="space-y-3 rounded-xl border border-slate-200 bg-white p-5"
    >
      <Button disabled={busy} onClick={() => void load()}>
        {info ? 'Refresh plan and usage' : 'Plans and billing'}
      </Button>
      {new URLSearchParams(location.search).has('billing') && (
        <p>Refresh your plan here after Stripe confirms changes.</p>
      )}
      {error && <p role="alert">{error}</p>}
      {info && (
        <div aria-live="polite" className="space-y-3">
          <h2 className="text-lg font-semibold">
            {info.plan} · {info.status.replaceAll('_', ' ')}
          </h2>
          {(['active', 'leads'] as const).map((key) => {
            const limit = info.plans[info.plan][key],
              used = info.used[key];
            return (
              <p key={key}>
                {key === 'active' ? 'Active campaigns' : 'Retained leads'} · {used} of {limit} used
                · {Math.max(0, limit - used)} remaining{' '}
                {used >= limit && (
                  <strong>
                    Limit reached. Reduce usage{info.plan === 'Free' ? ' or upgrade' : ''} to
                    resume.
                  </strong>
                )}
              </p>
            );
          })}
          {info.ends && (
            <p>
              {info.cancel ? 'Cancels' : info.status === 'active' ? 'Renews' : 'Period ends'}{' '}
              {new Date(info.ends).toLocaleDateString()}
            </p>
          )}
          {['past_due', 'unpaid', 'incomplete'].includes(info.status) && (
            <p>
              Update payment or pay the outstanding invoice in billing.{' '}
              {info.grace && 'Grace ends ' + new Date(info.grace).toLocaleString()}
            </p>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            {(['Free', 'Pro'] as const).map((name) => (
              <div key={name} className="rounded-lg bg-slate-50 p-3">
                <strong>
                  {name} · {name === 'Free' ? '$0' : 'US$19/month'}
                </strong>
                <p>
                  {info.plans[name].active} active campaigns · {info.plans[name].leads} retained
                  leads
                </p>
              </div>
            ))}
          </div>
          <p>
            Both include analytics, export, email and paid reservations. Pending reservations count.
            Cancel to return to Free at term end. Existing data stays subject to normal retention.
          </p>
          {info.status === 'free' && (
            <Button disabled={busy} onClick={() => void load('checkout')}>
              Upgrade to Pro
            </Button>
          )}
          {info.portal && (
            <Button disabled={busy} onClick={() => void load('portal')}>
              Manage billing or cancel
            </Button>
          )}
        </div>
      )}
    </section>
  );
}
