import { type Price, money, redirect } from './payment';
import { useState } from 'react';
import { Button } from '../../components/ui/Button';
import { apiRequest, errorMessage } from '../../lib/api';

interface Info {
  price: Price | null;
  connection: string;
}
export function Payments({ id }: { id: string }) {
  const [info, set] = useState<Info>();
  const [amount, change] = useState('500');
  const [currency, choose] = useState('usd');
  const [busy, wait] = useState(false);
  const [error, fail] = useState('');
  const path = '/api/campaigns/' + id + '/payments/';
  async function update(action: 'load' | 'connect' | 'save' | 'free') {
    wait(true);
    fail('');
    try {
      if (action === 'connect') {
        const { url } = (await apiRequest(path, { method: 'POST' })) as { url: string };
        if (!url.startsWith('https://connect.stripe.com/')) throw new Error();
        location.assign(url);
        return;
      }
      if (action !== 'load')
        await apiRequest(path, {
          method: 'PUT',
          body: { price: action === 'free' ? null : { currency, amount: Number(amount) } },
        });
      const data = (await apiRequest(path)) as Info;
      set(data);
      if (data.price) {
        change(String(data.price.amount));
        choose(data.price.currency);
      }
    } catch (e) {
      fail(errorMessage(e));
    } finally {
      wait(false);
    }
  }
  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold">Reservations</h2>
        <Button disabled={busy} variant="ghost" onClick={() => void update('load')}>
          {info ? 'Refresh Stripe status' : 'View payment settings'}
        </Button>
      </div>
      {info && (
        <>
          <p role="status">
            Stripe test mode · {info.connection} · {info.price ? money(info.price) : 'Free'}
          </p>
          {info.connection === 'ready' ? (
            <form
              className="flex flex-wrap items-end gap-4"
              onSubmit={(e) => {
                e.preventDefault();
                void update('save');
              }}
            >
              <label>
                Currency
                <select
                  className="block rounded border p-2"
                  value={currency}
                  onChange={(e) => {
                    choose(e.target.value);
                  }}
                >
                  {['usd', 'eur', 'jpy'].map((c) => (
                    <option key={c} value={c}>
                      {c.toUpperCase()}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {currency === 'jpy' ? 'Amount in yen' : 'Amount in cents'}
                <input
                  className="block rounded border p-2"
                  type="number"
                  required
                  min={currency === 'jpy' ? 100 : 50}
                  max={999999}
                  step={1}
                  value={amount}
                  onChange={(e) => {
                    change(e.target.value);
                  }}
                />
              </label>
              <Button disabled={busy} type="submit">
                Set price · {money({ currency, amount: Number(amount) })}
              </Button>
            </form>
          ) : (
            <>
              <p>
                Connect once for all campaigns. After onboarding, return here and refresh your
                status.
              </p>
              <Button disabled={busy} onClick={() => void update('connect')}>
                Connect Stripe
              </Button>
            </>
          )}
          {info.price && (
            <Button disabled={busy} variant="secondary" onClick={() => void update('free')}>
              Switch to free
            </Button>
          )}
          <p className="text-sm text-slate-600">
            Changes apply to new reservations. Open checkouts keep their original price.
          </p>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

export function Receipt({
  endpoint,
  button,
  reset,
}: {
  endpoint: string;
  button: string;
  reset: () => void;
}) {
  const [state, set] = useState('pending');
  const [busy, wait] = useState(false);
  const [error, fail] = useState(false);
  async function check(resume: boolean) {
    wait(true);
    fail(false);
    try {
      const response = await fetch('/api/public/payment/', {
        method: 'POST',
        credentials: 'omit',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token: sessionStorage.getItem(endpoint), resume }),
      });
      if (response.status === 404) {
        set('failed');
        return;
      }
      if (!response.ok) throw new Error();
      const data = (await response.json()) as { state: string; url: string | null };
      set(data.state);
      if (data.url) redirect(data.url);
      else if (resume && data.state === 'pending') fail(true);
    } catch {
      fail(true);
    } finally {
      wait(false);
    }
  }
  return (
    <section className="space-y-4 rounded-xl bg-white/70 p-6">
      <p role="status">
        {state === 'paid'
          ? 'Payment verified. Your reservation is confirmed.'
          : state === 'pending'
            ? new URLSearchParams(location.search).get('checkout') === 'cancel'
              ? 'Checkout cancelled. Your place is temporarily held.'
              : 'Awaiting payment verification. Check again shortly.'
            : 'Reservation ' + state + '. Contact the organizer if you need help.'}
      </p>
      {state === 'pending' && (
        <div className="flex flex-wrap gap-3">
          <button disabled={busy} className={button} onClick={() => void check(false)}>
            Check payment status
          </button>
          <button disabled={busy} className="underline" onClick={() => void check(true)}>
            Resume checkout
          </button>
        </div>
      )}
      {['expired', 'failed'].includes(state) && (
        <button className={button} onClick={reset}>
          Try again
        </button>
      )}
      {error && <p role="alert">Checkout unavailable. Please check again later.</p>}
    </section>
  );
}
