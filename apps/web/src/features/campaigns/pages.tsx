import { Domains } from './Domains';
import { Billing } from './Billing';
import { Payments } from './Payments';
import { Email } from './Email';
import { Leads } from './Leads';
import { Builder } from './Builder';
import { PageEditor } from './PageEditor';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router';
import { Button } from '../../components/ui/Button';
import { textLink } from '../../components/ui/styles';
import { ApiError, errorMessage } from '../../lib/api';
import { usePageTitle } from '../../hooks/usePageTitle';
import {
  create,
  list,
  remove,
  retrieve,
  statuses,
  update,
  type Design,
  type Campaign,
  type Results,
  type Status,
} from './api';

const panel = 'rounded-xl border border-slate-200 bg-white p-5 sm:p-7 space-y-5 wrap-anywhere';
const input =
  'mt-1 block w-full rounded-md border border-slate-300 bg-white p-2 text-base font-normal focus:outline-indigo-600';
const row = 'flex flex-wrap items-center gap-4';
const heading = 'text-2xl font-semibold tracking-tight';
const primary =
  'inline-flex rounded-md bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500';
const verbs: Record<Status, string> = {
  active: 'Activate',
  paused: 'Pause',
  draft: 'Restore to draft',
  archived: 'Archive',
};

function message(e: unknown) {
  if (e instanceof ApiError) {
    if (e.status === 404) return 'Campaign or page not found.';
    const errors = Object.entries(e.fieldErrors).map(
      ([k, v]) => k.replaceAll('_', ' ') + ': ' + (v?.join(' ') ?? ''),
    );
    if (errors.length) return errors.join(' ');
  }
  return errorMessage(e);
}
function Feedback({ error }: { error: string }) {
  return error ? (
    <p className="text-red-700" role="alert">
      {error}
    </p>
  ) : null;
}
function field(values: FormData, key: string) {
  const value = values.get(key);
  return typeof value === 'string' ? value : '';
}
export function CampaignList() {
  const [params] = useSearchParams();
  return <FilteredList key={params.toString()} />;
}
function FilteredList() {
  usePageTitle('Campaigns');
  const [params, setParams] = useSearchParams();
  const search = params.get('search') ?? '';
  const status = params.get('status') ?? '';
  const page = Number(params.get('page') ?? 1);
  const [data, setData] = useState<Results>();
  const [error, setError] = useState('');
  const query = params.size ? '?' + params.toString() : '';
  useEffect(() => {
    const controller = new AbortController();

    list(query, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setData(result);
      })
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setError(message(e));
      });
    return () => {
      controller.abort();
    };
  }, [query]);
  function go(n: number) {
    const next = new URLSearchParams(params);
    next.set('page', String(n));
    setParams(next);
  }
  return (
    <section className="space-y-6">
      <div className={row + ' justify-between'}>
        <h1 className={heading}>Campaigns</h1>
        <Link className={primary} to="/campaigns/new">
          New campaign
        </Link>
      </div>
      <Billing />
      <form
        key={query}
        className="flex flex-wrap items-end gap-3 text-sm font-medium"
        onSubmit={(e) => {
          e.preventDefault();
          const values = new FormData(e.currentTarget);
          const next = new URLSearchParams();
          for (const key of ['search', 'status']) {
            const value = field(values, key).trim();
            if (value) next.set(key, value);
          }
          setParams(next);
        }}
      >
        <label className="min-w-0 grow">
          Search by name or slug
          <input className={input} type="search" name="search" defaultValue={search} />
        </label>
        <label>
          Status
          <select className={input} name="status" defaultValue={status}>
            <option value="">All statuses</option>
            {statuses.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <Button type="submit" variant="secondary">
          Apply filters
        </Button>
        {query && (
          <Link className={textLink} to="/campaigns">
            Clear
          </Link>
        )}
      </form>
      <Feedback error={error} />
      {!data && !error && <p role="status">Loading campaigns…</p>}
      {data &&
        (data.count === 0 ? (
          <p role="status" className={panel}>
            {search || status
              ? 'No matching campaigns.'
              : 'No campaigns yet. Create a campaign to get started.'}
          </p>
        ) : (
          <>
            <p role="status">
              {data.count} {data.count === 1 ? 'campaign' : 'campaigns'}
            </p>
            <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
              {data.results.map((c) => (
                <li key={c.id} className={row + ' justify-between p-5'}>
                  <div className="min-w-0 wrap-anywhere">
                    <Link className={textLink} to={'/campaigns/' + c.id}>
                      {c.name}
                    </Link>
                    <p className="text-sm text-slate-600">{c.slug}</p>
                  </div>
                  <span className="rounded-full bg-indigo-50 px-3 py-1 text-sm text-indigo-800 capitalize">
                    {c.status}
                  </span>
                </li>
              ))}
            </ul>
            {(data.previous ?? data.next) && (
              <nav aria-label="Campaign pages" className={row}>
                <Button
                  disabled={!data.previous}
                  onClick={() => {
                    go(page - 1);
                  }}
                >
                  Previous
                </Button>
                Page {page}
                <Button
                  disabled={!data.next}
                  onClick={() => {
                    go(page + 1);
                  }}
                >
                  Next
                </Button>
              </nav>
            )}
          </>
        ))}
    </section>
  );
}

export function CampaignForm({ item }: { item?: Campaign }) {
  const title = item ? 'Edit campaign' : 'New campaign';
  usePageTitle(title);
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  async function submit(e: React.SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const values = new FormData(e.currentTarget);
    const fields = {
      name: field(values, 'name'),
      slug: field(values, 'slug'),
      capacity: Number(field(values, 'capacity')) || null,
      description: field(values, 'description'),
      launch_date: field(values, 'launch_date') || null,
    };
    setSaving(true);
    setError('');
    try {
      const saved = item ? await update(item.id, fields) : await create(fields);
      await navigate('/campaigns/' + saved.id, { replace: true });
    } catch (e) {
      setError(message(e));
      setSaving(false);
    }
  }
  return (
    <form
      className={panel + ' mx-auto max-w-2xl text-sm font-medium'}
      onSubmit={(e) => {
        void submit(e);
      }}
    >
      <h1 className={heading}>{title}</h1>
      <label className="block">
        Name
        <input name="name" required maxLength={120} defaultValue={item?.name} className={input} />
      </label>
      <label className="block">
        Slug
        <input
          name="slug"
          required
          maxLength={80}
          defaultValue={item?.slug}
          className={input}
          aria-describedby="slug-help"
        />
      </label>
      <p id="slug-help" className="text-slate-600 font-normal">
        Changing a published slug replaces its public link. Choose a unique slug. Spaces become
        hyphens and letters are lowercased.
      </p>
      <label className="block">
        Description (optional)
        <textarea
          name="description"
          rows={5}
          maxLength={3000}
          defaultValue={item?.description}
          className={input}
        />
      </label>
      <label className="block">
        Waitlist capacity (blank for unlimited)
        <input
          name="capacity"
          type="number"
          min={1}
          max={2147483647}
          defaultValue={item?.capacity ?? ''}
          className={input}
        />
      </label>
      <label className="block">
        Launch date (optional)
        <input
          type="date"
          name="launch_date"
          defaultValue={item?.launch_date ?? ''}
          className={input}
        />
      </label>
      <Feedback error={error} />
      <div className={row}>
        <Button type="submit" loading={saving} loadingLabel="Saving…">
          {item ? 'Save changes' : 'Create campaign'}
        </Button>
        <Link className={textLink} to={item ? '/campaigns/' + item.id : '/campaigns'}>
          Cancel
        </Link>
      </div>
    </form>
  );
}

export function CampaignPage({ edit = false }: { edit?: boolean }) {
  const { id = '' } = useParams();
  return <RecordPage key={id + String(edit)} id={id} edit={edit} />;
}

function RecordPage({ id, edit }: { id: string; edit: boolean }) {
  const [item, setItem] = useState<Campaign>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  usePageTitle(edit ? 'Edit campaign' : (item?.name ?? 'Campaign'));
  useEffect(() => {
    const controller = new AbortController();
    retrieve(id, controller.signal)
      .then((c) => {
        if (!controller.signal.aborted) setItem(c);
      })
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setError(message(e));
      });
    return () => {
      controller.abort();
    };
  }, [id]);
  async function change(status?: Status, design?: Partial<Design> & { publish?: boolean }) {
    if (
      !design &&
      !status &&
      !window.confirm('Permanently delete “' + (item?.name ?? '') + '”? This cannot be undone.')
    )
      return undefined;
    setBusy(true);
    setError('');
    try {
      if (design) {
        const saved = await update(id, design);
        setItem(saved);
        return saved;
      } else if (status) setItem(await update(id, { status }));
      else {
        await remove(id);
        await navigate('/campaigns', { replace: true });
      }
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
    return undefined;
  }
  if (item && edit) return <CampaignForm item={item} />;
  return (
    <section className="space-y-5">
      <Link className={textLink} to="/campaigns">
        ← All campaigns
      </Link>
      <Feedback error={error} />
      {!item && !error && <p role="status">Loading campaign…</p>}
      {item && (
        <div className={panel}>
          <div className={row + ' justify-between'}>
            <h1 className={heading}>{item.name}</h1>
            <Link className={textLink} to="edit">
              Edit campaign
            </Link>
          </div>
          <p className="whitespace-pre-wrap">{item.description || 'No description yet.'}</p>
          <dl className="grid gap-4 sm:grid-cols-3">
            {[
              ['Slug', item.slug],
              ['Status', item.status],
              ['Capacity', String(item.capacity ?? 'Unlimited')],
              ['Launch date', item.launch_date ?? 'Unscheduled'],
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-sm text-slate-600">{label}</dt>
                <dd className="font-semibold">{value}</dd>
              </div>
            ))}
          </dl>
          <div className={row}>
            {item.transitions.map((s) => (
              <Button
                key={s}
                variant="secondary"
                disabled={busy}
                onClick={() => {
                  void change(s);
                }}
              >
                {verbs[s]}
              </Button>
            ))}
            <Button
              variant="ghost"
              className="text-red-700"
              disabled={busy}
              onClick={() => {
                void change();
              }}
            >
              Delete campaign
            </Button>
          </div>
          {busy && <p role="status">Updating campaign…</p>}
        </div>
      )}
      {item && (
        <>
          {' '}
          <Domains key={'domains-' + item.id} id={item.id} />
          <Payments key={'payment-' + item.id} id={item.id} />
          <Email key={'email-' + item.id} id={item.id} />
          <Leads key={'leads-' + item.id} id={item.id} />
          <Builder key={item.id} item={item} />
          <PageEditor
            item={item}
            busy={busy}
            save={(design) => change(undefined, design)}
            error={error}
          />
        </>
      )}
    </section>
  );
}
