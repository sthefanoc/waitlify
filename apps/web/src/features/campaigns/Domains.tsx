import { useState } from 'react';
import { ApiError, apiRequest, errorMessage } from '../../lib/api';
import { Button } from '../../components/ui/Button';

type Kind = 'managed' | 'custom';
interface Summary {
  zone: string;
  plan: string;
  used: Record<Kind, number>;
  limits: Record<Kind, number>;
  items: {
    id: string;
    hostname: string;
    kind: Kind;
    state: string;
    error: string;
    proof: string | null;
    expires: string | null;
  }[];
}

export function Domains({ id }: { id: string }) {
  const [info, set] = useState<Summary>();
  const [busy, wait] = useState(false);
  const [error, fail] = useState('');
  const [notice, announce] = useState('');
  async function update(body?: object) {
    wait(true);
    fail('');
    announce('');
    try {
      set(
        (await apiRequest(
          '/api/campaigns/' + id + '/domains/',
          body ? { method: 'POST', body } : {},
        )) as Summary,
      );
      announce('Domain status refreshed.');
    } catch (e) {
      fail(
        e instanceof ApiError
          ? (e.fieldErrors.hostname?.[0] ?? e.detail ?? e.message)
          : errorMessage(e),
      );
    } finally {
      wait(false);
    }
  }
  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-6">
      <h2 className="text-xl font-semibold">Campaign domains</h2>
      <Button variant="ghost" disabled={busy} onClick={() => void update()}>
        {info ? 'Refresh domains' : 'Manage domains'}
      </Button>
      <p role="status">{busy ? 'Checking domains…' : notice}</p>
      {error && <p role="alert">{error}</p>}
      {info && (
        <>
          <p>
            {info.plan} · Account usage across all campaigns. Publish your campaign to enable
            routing.
          </p>
          {info.plan === 'Free' && (
            <a className="underline" href="/campaigns">
              Upgrade to Pro in Plans and billing for custom domains
            </a>
          )}
          {(['managed', 'custom'] as const).map((kind) => {
            const item = info.items.find((i) => i.kind === kind);
            const managed = kind === 'managed';
            return (
              <fieldset
                key={kind}
                disabled={busy}
                className="space-y-3 border-t border-slate-200 py-3 wrap-anywhere"
              >
                <legend className="font-semibold">
                  {managed ? 'Waitlify subdomain' : 'Custom domain'} · {info.used[kind]} of{' '}
                  {info.limits[kind]}
                </legend>
                {item ? (
                  <>
                    <p>
                      {item.hostname} · {item.state}
                    </p>
                    {item.proof && (
                      <>
                        <p>
                          Keep both DNS records in place. Use DNS only, without proxying. Refresh
                          after verification.
                        </p>
                        <p>
                          TXT <code>_waitlify.{item.hostname}</code> → <code>{item.proof}</code>
                        </p>
                        <p>
                          CNAME <code>{item.hostname}</code> → <code>edge.{info.zone}</code>
                        </p>
                        {item.expires && (
                          <p>
                            Proof expires {new Date(item.expires).toLocaleString()}. Retry after
                            expiry and replace the TXT value.
                          </p>
                        )}
                        {item.error && <p role="alert">{item.error}</p>}
                        <Button
                          disabled={info.plan !== 'Pro'}
                          onClick={() => void update({ action: 'retry', id: item.id })}
                        >
                          Retry verification
                        </Button>
                      </>
                    )}
                    <Button
                      variant="ghost"
                      onClick={() => {
                        if (
                          window.confirm(
                            managed
                              ? 'Permanently retire this name?'
                              : 'Remove this custom domain?',
                          )
                        )
                          void update({ action: 'remove', id: item.id });
                      }}
                    >
                      Remove {item.hostname}
                    </Button>
                  </>
                ) : info.used[kind] < info.limits[kind] ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      void update({
                        action: kind,
                        hostname: new FormData(e.currentTarget).get('hostname'),
                      });
                    }}
                  >
                    <label>
                      {managed ? 'Label under .' + info.zone : 'Hostname (join.example.com)'}
                      <input
                        className="my-2 block w-full rounded border p-2"
                        required
                        name="hostname"
                        autoCapitalize="none"
                        maxLength={managed ? 63 : 243}
                      />
                    </label>
                    <Button type="submit">
                      {managed ? 'Claim subdomain' : 'Start verification'}
                    </Button>
                  </form>
                ) : (
                  <p>Domain limit reached.</p>
                )}
              </fieldset>
            );
          })}
        </>
      )}
    </section>
  );
}
