import { Fragment, useEffect, useRef, useState } from 'react';
import { Button } from '../../components/ui/Button';
import { apiRequest, downloadCsv } from '../../lib/api';
import { types, type Visible } from './question';

interface Definition extends Visible {
  id: string;
  position: number;
}
interface Report {
  total: number;
  capacity: number | null;
  utilization: number | null;
  days: { day: string; count: number }[];
  questions: { definition: Definition; answered: number; counts: Record<string, number> }[];
}
interface Row {
  id: string;
  name: string;
  email: string;
  reservation?: string;
  consented_at: string;
}
interface Results {
  rows: Row[];
  total: number;
}
interface Detail extends Row {
  history: { definition: Definition; value: string | string[] | boolean }[];
}
interface Filters {
  search?: string;
  start?: string;
  end?: string;
  sort?: string;
  definition?: Definition;
  selection?: string;
}
const input =
  'block mt-1 w-full min-w-0 rounded-md border border-slate-300 bg-white px-2 py-2 text-sm';
const grid = 'grid gap-3 sm:grid-cols-2 lg:grid-cols-3';
const actions = 'flex flex-wrap items-center gap-2';

function isResults(input: unknown): input is Results {
  const result = input as Partial<Results> | null;
  return (
    typeof result?.total === 'number' &&
    Array.isArray(result.rows) &&
    result.rows.every((row) => typeof row.id === 'string' && typeof row.consented_at === 'string')
  );
}
function isReport(input: unknown): input is Report {
  const report = input as Partial<Report> | null;
  return (
    typeof report?.total === 'number' &&
    Array.isArray(report.days) &&
    Array.isArray(report.questions)
  );
}
function isDetail(input: unknown): input is Detail {
  return Array.isArray((input as Partial<Detail> | null)?.history);
}
function useReport<T>(path: string, check: (input: unknown) => input is T, body?: object) {
  const [data, setData] = useState<T>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    const signal = controller.signal;
    void apiRequest(path, body ? { method: 'POST', body, signal } : { signal })
      .then((result) => {
        if (!check(result)) throw new Error('Invalid report');
        if (!signal.aborted) setData(result);
      })
      .catch(() => {
        if (!signal.aborted) setFailed(true);
      });
    return () => {
      controller.abort();
    };
  }, [path, body, check]);
  return { data, failed };
}

function Metrics({ report }: { report: Report }) {
  const max = Math.max(1, ...report.days.map((d) => d.count));
  return (
    <section className="space-y-3">
      <h3 className="text-lg font-semibold">Campaign activity</h3>
      <div className="flex flex-wrap gap-6 rounded-xl bg-indigo-50 p-4 text-indigo-950">
        <p>
          <strong className="block text-2xl">{report.total}</strong>Retained registrations
        </p>
        <p>
          <strong className="block text-2xl">
            {report.utilization === null
              ? 'Unlimited'
              : (report.utilization * 100).toFixed(1) + '%'}
          </strong>
          Capacity {report.capacity !== null && '· ' + String(report.capacity) + ' places'}
        </p>
      </div>
      {report.total === 0 ? (
        <p>No registrations yet.</p>
      ) : (
        <figure>
          <figcaption className="mb-2 font-medium">Registrations on active days · UTC</figcaption>
          <ol className="max-h-52 overflow-auto" aria-label="Daily registrations" tabIndex={0}>
            {report.days.map(({ day, count }) => (
              <li key={day} className="flex items-center gap-3 py-1 tabular-nums">
                <time>{day}</time>
                <span className="flex-1">
                  <span
                    aria-hidden
                    className="block h-3 rounded bg-indigo-500"
                    style={{ width: String((100 * count) / max) + '%' }}
                  />
                </span>
                {count}
              </li>
            ))}
          </ol>
        </figure>
      )}
      {report.questions.length > 0 && (
        <details>
          <summary className="cursor-pointer font-medium">Responses by saved question</summary>
          <p>Each version counts only answered prompts. Multiple selections count separately.</p>
          {report.questions.map(({ definition: q, answered, counts }, i) => (
            <div key={i} className="mt-3 border-l-2 border-indigo-300 pl-3">
              <strong>
                #{i + 1} · {q.label}
              </strong>{' '}
              · {answered} answered
              <Prompt q={q} />
              <ul>
                {Object.entries(counts).map(([label, n]) => (
                  <li key={label}>
                    {label} — {n}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </details>
      )}
    </section>
  );
}
function Prompt({ q }: { q: Definition }) {
  return (
    <p className="text-sm text-slate-600">
      Position {q.position + 1} · {types[q.kind]} · {q.required ? 'Required' : 'Optional'}{' '}
      {q.description} {q.options.length > 0 && ' · Choices ' + JSON.stringify(q.options)}
    </p>
  );
}

function History({ path }: { path: string }) {
  const { data, failed } = useReport(path, isDetail);
  if (failed) return <p role="alert">Could not load this registration.</p>;
  if (!data) return <p role="status">Loading responses…</p>;
  return (
    <section className="space-y-3 rounded-lg bg-slate-50 p-4">
      <h4 className="font-semibold">Saved answers for {data.name}</h4>
      {data.history.length === 0 && <p>No answers recorded.</p>}
      {data.history.map(({ definition: q, value }) => (
        <div key={q.id}>
          <strong>{q.label}</strong>
          <Prompt q={q} />
          <p className="whitespace-pre-wrap">
            {Array.isArray(value)
              ? JSON.stringify(value)
              : typeof value === 'boolean'
                ? value
                  ? 'Yes'
                  : 'No'
                : value}
          </p>
        </div>
      ))}
    </section>
  );
}

function ExportButton({ path, filters }: { path: string; filters: Filters }) {
  const [message, setMessage] = useState('');
  const request = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      request.current?.abort();
    },
    [],
  );
  async function save() {
    const controller = new AbortController();
    request.current = controller;
    setMessage('Preparing CSV…');
    try {
      await downloadCsv(path + 'export/', filters, controller.signal);
      setMessage('Download started. Keep this file private.');
    } catch {
      setMessage('Download failed. Please try again.');
    }
  }
  return (
    <>
      <Button
        variant="secondary"
        disabled={message === 'Preparing CSV…'}
        onClick={() => {
          void save();
        }}
      >
        Export all matches
      </Button>
      <span role="status">{message}</span>
    </>
  );
}

function Table({
  path,
  filters,
  page,
  dirty,
  move,
}: {
  path: string;
  filters: Filters;
  dirty: boolean;
  page: number;
  move: (n: number) => void;
}) {
  const [query] = useState(() => ({ ...filters, page }));
  const { data, failed } = useReport(path + 'search/', isResults, query);
  const [selected, select] = useState('');
  if (failed)
    return <p role="alert">Could not load leads. Check the dates and apply filters again.</p>;
  if (!data) return <p role="status">Loading leads…</p>;
  return (
    <section className="space-y-4">
      <div className={actions}>
        <p role="status">
          {data.total} {data.total === 1 ? 'match' : 'matches'} · Page {page}
        </p>
        {dirty ? (
          <p role="status">Apply changes before exporting.</p>
        ) : (
          data.total > 0 && <ExportButton path={path} filters={filters} />
        )}
      </div>
      {data.rows.length === 0 ? (
        <p>No leads on this page.</p>
      ) : (
        <table className="w-full table-fixed text-left text-sm">
          <caption className="sr-only">Matching registrations</caption>
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Registered (UTC)</th>
            </tr>
          </thead>
          <tbody>
            {data.rows.map((r) => (
              <Fragment key={r.id}>
                <tr className="border-t border-slate-200 align-top">
                  <td className="py-3 pr-2">
                    <button
                      className="cursor-pointer font-semibold text-indigo-700 underline"
                      aria-expanded={selected === r.id}
                      onClick={() => {
                        select(selected === r.id ? '' : r.id);
                      }}
                    >
                      {r.name}
                    </button>
                    <div className="text-xs capitalize">{r.reservation}</div>
                  </td>
                  <td className="py-3 pr-2">{r.email}</td>
                  <td className="py-3">{r.consented_at.slice(0, 16).replace('T', ' ')}</td>
                </tr>
                {selected === r.id && (
                  <tr>
                    <td colSpan={3}>
                      <History path={path + selected + '/'} />
                    </td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
      )}

      <div className={actions}>
        <Button
          variant="secondary"
          disabled={page === 1}
          onClick={() => {
            move(page - 1);
          }}
        >
          Previous page
        </Button>
        <Button
          variant="secondary"
          disabled={page * 20 >= data.total}
          onClick={() => {
            move(page + 1);
          }}
        >
          Next page
        </Button>
      </div>
    </section>
  );
}

function Panel({ path }: { path: string }) {
  const { data, failed } = useReport(path + 'analytics/', isReport);
  const [dirty, markDirty] = useState(false);
  const [version, setVersion] = useState('');
  const [filters, apply] = useState<Filters>({});
  const [page, move] = useState(1);
  const [revision, refresh] = useState(0);
  const question = version ? data?.questions[Number(version)] : undefined;
  return (
    <div className="mt-5 space-y-5 text-sm [overflow-wrap:anywhere]">
      {failed ? (
        <p role="alert">Analytics unavailable. Reopen this panel to retry.</p>
      ) : data ? (
        <Metrics report={data} />
      ) : (
        <p role="status">Loading analytics…</p>
      )}
      <h3 className="border-t border-slate-200 pt-4 text-lg font-semibold">Find leads</h3>
      <form
        onChange={() => {
          markDirty(true);
        }}
        className={grid}
        autoComplete="off"
        onSubmit={(e) => {
          e.preventDefault();
          const fields = Object.fromEntries(
            [...new FormData(e.currentTarget)].filter(([key, v]) => key !== 'version' && v !== ''),
          );
          markDirty(false);
          apply(question ? { ...fields, definition: question.definition } : fields);
          move(1);
          refresh((n) => n + 1);
        }}
      >
        <label>
          Name or email
          <input type="search" name="search" maxLength={254} className={input} />
        </label>
        <label>
          From (UTC)
          <input name="start" type="date" className={input} />
        </label>
        <label>
          Through (UTC)
          <input name="end" type="date" className={input} />
        </label>
        <label>
          Sort by
          <select name="sort" className={input}>
            <option value="-consented_at">Newest first</option>
            <option value="consented_at">Oldest first</option>
            <option value="name">Name A–Z</option>
            <option value="email">Email A–Z</option>
          </select>
        </label>
        <label>
          Answered question
          <select
            className={input}
            name="version"
            value={version}
            onChange={(e) => {
              setVersion(e.target.value);
            }}
          >
            <option value="">Any registration</option>
            {data?.questions.map(({ definition }, i) => (
              <option key={i} value={i}>
                #{i + 1} · {definition.label}
              </option>
            ))}
          </select>
        </label>
        {question && Object.keys(question.counts).length > 0 && (
          <label>
            Selection
            <select key={version} name="selection" className={input}>
              <option value="">Any answer</option>
              {Object.keys(question.counts).map((label) => (
                <option key={label}>{label}</option>
              ))}
            </select>
          </label>
        )}
        <div className="self-end">
          <Button type="submit">Apply filters</Button>
        </div>
      </form>
      <Table
        dirty={dirty}
        key={String(revision) + '-' + String(page)}
        path={path}
        filters={filters}
        page={page}
        move={move}
      />
    </div>
  );
}

export function Leads({ id }: { id: string }) {
  const [open, toggle] = useState(false);
  return (
    <section className="my-5 min-w-0 rounded-xl border border-slate-200 bg-white p-4">
      <h2>
        <Button
          variant="secondary"
          aria-expanded={open}
          onClick={() => {
            toggle(!open);
          }}
        >
          Leads and analytics
        </Button>
      </h2>
      {open && <Panel path={'/api/campaigns/' + id + '/leads/'} />}
    </section>
  );
}
