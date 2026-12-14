import { useState } from 'react';
import { apiRequest, errorMessage } from '../../lib/api';
import { Button } from '../../components/ui/Button';
import { Canvas } from './PublicPage';
import { types, type Visible } from './question';
import type { Campaign } from './api';

type Question = Visible & { id?: string; max_length: number | null };
interface Document {
  revision: string;
  questions: Question[];
}
type Kind = Visible['kind'];
const field =
  'mt-1 block w-full min-w-0 rounded-lg border border-slate-300 bg-white p-2 font-normal';
function config(kind: Kind) {
  return {
    kind,
    options: kind.endsWith('_choice') ? ['', ''] : [],
    max_length: kind === 'short_text' ? 200 : kind === 'long_text' ? 2000 : null,
  };
}
function validate(q: Question) {
  if (!q.label.trim()) return 'Enter a label.';
  if ([q.label, q.description, ...q.options].some((value) => /[<>]/.test(value)))
    return 'Remove angle brackets from the text.';
  const values = q.options.map((v) => v.trim().toLowerCase());
  if (values.includes('') || new Set(values).size !== values.length)
    return 'Enter distinct, nonempty options.';
  const limit = config(q.kind).max_length;
  if (limit && (!q.max_length || q.max_length > limit || !Number.isInteger(q.max_length)))
    return 'Enter a whole number between 1 and ' + String(limit) + '.';
  return undefined;
}

export function Builder({ item }: { item: Campaign }) {
  const url = '/api/campaigns/' + item.id + '/questionnaire/';
  const [doc, set] = useState<Document>();
  const [busy, wait] = useState(false);
  const [error, fail] = useState('');
  const [message, announce] = useState('');
  const rows = doc?.questions ?? [];
  async function sync(body?: Document) {
    fail('');
    announce('');
    wait(true);
    try {
      const result = (await apiRequest(
        url,
        body ? { method: 'PUT', body } : {},
      )) as Document | null;
      if (!Array.isArray(result?.questions) || !result.revision) throw new Error();
      set(result);
      if (body) announce('Questionnaire saved.');
    } catch (e) {
      fail(errorMessage(e));
    } finally {
      wait(false);
    }
  }
  function change(questions: Question[], message = 'Unsaved changes') {
    if (doc) set({ ...doc, questions });
    fail('');
    announce(message);
  }
  function move(i: number, to: number) {
    const next = [...rows];
    next.splice(to, 0, ...next.splice(i, 1));
    change(next, 'Moved to position ' + String(to + 1) + '. Unsaved changes.');
    requestAnimationFrame(() => document.getElementById('question-' + String(to))?.focus());
  }
  return (
    <section className="min-w-0 space-y-4 rounded-xl border border-slate-200 bg-white p-5 wrap-anywhere">
      <h2 className="text-xl font-semibold">Questionnaire</h2>
      <p>
        Optional questions for your waitlist. Saved changes appear immediately on published pages.
      </p>
      {!doc ? (
        <Button disabled={busy} onClick={() => void sync()}>
          Open questionnaire builder
        </Button>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <fieldset disabled={busy} className="min-w-0 space-y-4">
            <legend className="mb-3 font-semibold">{rows.length} of 25 questions</legend>
            {rows.map((q, i) => {
              function patch(fields: Partial<Question>) {
                change(rows.map((row, index) => (i === index ? { ...row, ...fields } : row)));
              }
              return (
                <fieldset
                  key={i}
                  className="min-w-0 space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm"
                >
                  <legend className="font-semibold">Question {i + 1}</legend>
                  <label className="block">
                    Label
                    <input
                      id={'question-' + String(i)}
                      className={field}
                      maxLength={120}
                      value={q.label}
                      onChange={(e) => {
                        patch({ label: e.target.value });
                      }}
                    />
                  </label>
                  <label className="block">
                    Description
                    <textarea
                      className={field}
                      maxLength={500}
                      value={q.description}
                      onChange={(e) => {
                        patch({ description: e.target.value });
                      }}
                    />
                  </label>
                  <label className="block">
                    Question type
                    <select
                      className={field}
                      value={q.kind}
                      onChange={(e) => {
                        patch(config(e.target.value as Kind));
                      }}
                    >
                      {Object.entries(types).map(([key, name]) => (
                        <option key={key} value={key}>
                          {name}
                        </option>
                      ))}
                    </select>
                  </label>
                  {q.max_length !== null && (
                    <label className="block">
                      Character limit
                      <input
                        className={field}
                        type="number"
                        min={1}
                        max={config(q.kind).max_length ?? undefined}
                        value={q.max_length || ''}
                        onChange={(e) => {
                          patch({ max_length: Number(e.target.value) });
                        }}
                      />
                    </label>
                  )}
                  {q.options.map((value, j) => (
                    <div key={j} className="flex items-end gap-1">
                      <label className="min-w-0 grow">
                        Option {j + 1}
                        <input
                          className={field}
                          maxLength={80}
                          value={value}
                          onChange={(e) => {
                            patch({
                              options: q.options.map((v, k) => (j === k ? e.target.value : v)),
                            });
                          }}
                        />
                      </label>
                      <Button
                        variant="ghost"
                        aria-label={'Remove option ' + String(j + 1)}
                        disabled={q.options.length <= 2}
                        onClick={() => {
                          patch({ options: q.options.filter((_, k) => k !== j) });
                        }}
                      >
                        Remove
                      </Button>
                    </div>
                  ))}
                  {q.options.length > 0 && (
                    <Button
                      variant="secondary"
                      disabled={q.options.length >= 12}
                      onClick={() => {
                        patch({ options: [...q.options, ''] });
                      }}
                    >
                      Add option
                    </Button>
                  )}
                  <label className="block">
                    <input
                      type="checkbox"
                      checked={q.required}
                      onChange={(e) => {
                        patch({ required: e.target.checked });
                      }}
                    />{' '}
                    Required
                  </label>
                  <div className="flex flex-wrap gap-1">
                    <Button
                      variant="secondary"
                      disabled={!i}
                      onClick={() => {
                        move(i, i - 1);
                      }}
                    >
                      Move up
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={i === rows.length - 1}
                      onClick={() => {
                        move(i, i + 1);
                      }}
                    >
                      Move down
                    </Button>
                    <Button
                      variant="ghost"
                      className="text-red-700"
                      onClick={() => {
                        change(rows.filter((_, j) => i !== j));
                      }}
                    >
                      Delete question
                    </Button>
                  </div>
                  {validate(q) && <p className="text-red-700">{validate(q)}</p>}
                </fieldset>
              );
            })}
            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                disabled={rows.length >= 25}
                onClick={() => {
                  change([
                    ...rows,
                    { ...config('short_text'), label: '', description: '', required: false },
                  ]);
                }}
              >
                Add question
              </Button>
              <Button disabled={rows.some(validate)} onClick={() => void sync(doc)}>
                Save questionnaire
              </Button>
              <Button variant="ghost" onClick={() => void sync()}>
                Discard and reload
              </Button>
            </div>
            <p role="status">{message}</p>
          </fieldset>
          <div className="min-w-0">
            {rows.length > 0 && <Canvas page={{ ...item, questions: rows }} />}
          </div>
        </div>
      )}
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
    </section>
  );
}
