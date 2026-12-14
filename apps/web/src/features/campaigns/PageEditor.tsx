import { useState } from 'react';
import type { Campaign, Design } from './api';
import { Canvas, CopyLink } from './PublicPage';
import { Button } from '../../components/ui/Button';
import { textLink } from '../../components/ui/styles';

const fields = [
  ['brand', 'Brand', 60],
  ['headline', 'Headline', 140],
  ['supporting_text', 'Supporting text', 1000],
  ['cta', 'Copy button label', 40],
] as const;
const input = 'block mt-1 w-full rounded-md border border-slate-300 bg-white p-2 font-normal';
function design({
  brand,
  headline,
  supporting_text,
  cta,
  theme,
  centered,
  show_countdown,
}: Campaign): Design {
  return { brand, headline, supporting_text, cta, theme, centered, show_countdown };
}

export function PageEditor({
  item,
  busy,
  save,
  error,
}: {
  item: Campaign;
  busy: boolean;
  save: (data: Partial<Design> & { publish?: boolean }) => Promise<Campaign | undefined>;
  error: string;
}) {
  const [draft, set] = useState(() => design(item));
  const [action, mark] = useState('');
  const url = item.public_path ? location.origin + item.public_path : '';
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 sm:p-7 space-y-5 wrap-anywhere">
      <h2 className="text-xl font-semibold">Public page · {url ? 'Published' : 'Private'}</h2>
      {url ? (
        <>
          <p>
            Saved changes go live immediately. Pausing, archiving or unpublishing retires this link.
          </p>
          <a className={textLink} href={url}>
            {url}
          </a>
          <div className="flex flex-wrap gap-4">
            <CopyLink key={url} url={url} label="Copy public URL" style={textLink} />
            <Button
              disabled={busy}
              variant="secondary"
              onClick={() => {
                mark('');
                void save({ publish: false });
              }}
            >
              Unpublish
            </Button>
          </div>
        </>
      ) : (
        <p>
          {item.status === 'active'
            ? 'Save and publish to share this preview.'
            : 'Activate the campaign to enable publishing.'}
        </p>
      )}
      <p>
        Published pages accept waitlist registrations. Include a contact for removal requests in the
        supporting text. Avoid asking for sensitive information.
      </p>
      <div className="grid gap-6 lg:grid-cols-2">
        <form
          onChange={() => {
            mark('');
          }}
          onSubmit={(e) => {
            e.preventDefault();
            const publish = e.nativeEvent.submitter?.getAttribute('name') === 'publish';
            mark('');
            void save(publish ? { ...draft, publish: true } : draft).then((saved) => {
              if (saved) {
                set(design(saved));
                mark(publish ? 'Published' : 'Page saved');
              }
            });
          }}
        >
          <fieldset className="min-w-0 space-y-4 font-medium" disabled={busy}>
            {fields.map(([name, label, maxLength]) => {
              const props = {
                className: input,
                maxLength,
                name,
                value: draft[name],
                onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
                  set({ ...draft, [name]: e.target.value });
                },
              };
              return (
                <label className="block" key={name}>
                  {label}
                  {name === 'supporting_text' ? (
                    <textarea rows={4} {...props} />
                  ) : (
                    <input required {...props} />
                  )}
                </label>
              );
            })}
            <p className="text-sm font-normal">
              Use plain text. The button copies the page link. It does not register visitors.
            </p>
            <label className="block">
              Color theme
              <select
                className={input}
                value={draft.theme}
                onChange={(e) => {
                  set({ ...draft, theme: e.target.value as Design['theme'] });
                }}
              >
                <option value="indigo">Indigo</option>
                <option value="forest">Forest</option>
                <option value="sunset">Sunset</option>
              </select>
            </label>
            <label className="block">
              <input
                type="checkbox"
                checked={draft.centered}
                onChange={(e) => {
                  set({ ...draft, centered: e.target.checked });
                }}
              />{' '}
              Center content
            </label>
            <label className="block">
              <input
                type="checkbox"
                checked={draft.show_countdown}
                onChange={(e) => {
                  set({ ...draft, show_countdown: e.target.checked });
                }}
              />{' '}
              Show countdown ·{' '}
              {item.launch_date
                ? item.launch_date + ' at midnight UTC'
                : 'Set a launch date in Edit campaign'}
            </label>
            {error && <p className="text-red-700">{error}</p>}
            <div className="flex flex-wrap gap-3">
              <Button type="submit" variant="secondary">
                Save page
              </Button>
              {!url && item.status === 'active' && (
                <Button name="publish" type="submit">
                  Save and publish
                </Button>
              )}
            </div>
            {!busy && !error && action && <p role="status">{action}</p>}
          </fieldset>
        </form>
        <div className="min-w-0">
          <p className="mb-3 font-semibold">Live preview</p>
          <Canvas page={{ ...draft, launch_date: item.launch_date }} />
        </div>
      </div>
    </section>
  );
}
