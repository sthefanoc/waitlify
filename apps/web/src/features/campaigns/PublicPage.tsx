import { Registration } from './Registration';
import { Questions } from './Questions';
import type { Visible } from './question';
import { useState, useEffect } from 'react';
import { useParams } from 'react-router';
import { usePageTitle } from '../../hooks/usePageTitle';
import type { Design } from './api';

import type { Price } from './payment';
type Page = Design & {
  price?: Price;
  revision?: string;
  questions?: Visible[];
  launch_date: string | null;
};
const themes = {
  indigo: ['bg-indigo-50 text-indigo-950', 'bg-indigo-800'],
  forest: ['bg-emerald-50 text-emerald-950', 'bg-emerald-800'],
  sunset: ['bg-orange-50 text-orange-950', 'bg-orange-800'],
} as const;

export function CopyLink({ url, label, style }: { url: string; label: string; style: string }) {
  const [message, set] = useState('');
  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      set('Link copied.');
    } catch {
      set('Copy this link manually: ' + url);
    }
  }
  return (
    <div>
      <button type="button" className={style} onClick={() => void copy()}>
        {label}
      </button>
      <p role="status" className="mt-2 text-sm">
        {message}
      </p>
    </div>
  );
}

function Countdown({ date }: { date: string }) {
  const [now, set] = useState(Date.now);
  useEffect(() => {
    const id = setInterval(() => {
      set(Date.now());
    }, 1000);
    return () => {
      clearInterval(id);
    };
  }, []);
  const seconds = Math.ceil((Date.parse(date + 'T00:00:00Z') - now) / 1000);
  return (
    <div>
      <p className="text-sm">Launch · {date} at 00:00 UTC</p>
      <p role="timer" className="text-2xl font-bold tabular-nums">
        {seconds > 0
          ? `${String(Math.floor(seconds / 86400))}d ${String(Math.floor(seconds / 3600) % 24)}h ${String(Math.floor(seconds / 60) % 60)}m ${String(seconds % 60)}s`
          : 'Launch date reached'}
      </p>
    </div>
  );
}

export function Canvas({
  page,
  url,
  alias,
}: {
  page: Page;
  url?: string;
  alias?: boolean | undefined;
}) {
  const [surface, accent] = themes[page.theme];
  const Heading = url ? 'h1' : 'h3';
  const button =
    accent +
    ' rounded-full px-6 py-3 text-white font-semibold focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-black';
  return (
    <article
      className={
        surface +
        ' @container grid items-center wrap-anywhere ' +
        (url ? 'min-h-dvh' : 'rounded-2xl min-h-96') +
        (page.centered ? ' text-center' : '')
      }
    >
      <div className="mx-auto w-full max-w-4xl space-y-7 px-6 py-14 @lg:px-12">
        <div className="inline-flex max-w-full items-center gap-3 text-sm font-bold tracking-widest uppercase">
          <span
            aria-hidden
            className={accent + ' size-4 shrink-0 rounded-full ring-4 ring-current/10'}
          />
          <span>{page.brand}</span>
        </div>
        <Heading className="text-4xl font-bold text-balance tracking-tight @lg:text-6xl @2xl:text-7xl">
          {page.headline}
        </Heading>
        <p className="text-lg leading-relaxed whitespace-pre-wrap">{page.supporting_text}</p>
        {page.show_countdown && page.launch_date && <Countdown date={page.launch_date} />}
        {alias && page.price ? (
          <a
            className={button + ' inline-block'}
            href={document.querySelector<HTMLLinkElement>('link[rel="canonical"]')?.href}
          >
            Continue to Waitlify to reserve
          </a>
        ) : url && page.revision ? (
          <Registration
            price={page.price}
            questions={page.questions ?? []}
            revision={page.revision}
            endpoint={'/api/public/campaigns/' + new URL(url).pathname.slice(3) + '/registrations/'}
            button={button}
          />
        ) : page.questions?.length ? (
          <Questions questions={page.questions} />
        ) : null}
        {url ? (
          <CopyLink url={alias ? location.origin + '/' : url} label={page.cta} style={button} />
        ) : (
          <button disabled className={button}>
            {page.cta}
          </button>
        )}
      </div>
    </article>
  );
}

export function PublicPage() {
  const { slug = '', key = '' } = useParams();
  return <Published key={slug + '/' + key} slug={slug} token={key} />;
}
export function Published({
  slug,
  token,
  alias,
}: {
  slug: string;
  token: string;
  alias?: boolean;
}) {
  const [page, set] = useState<Page>();
  const [error, fail] = useState('');
  usePageTitle(page?.headline ?? 'Campaign');
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      if (!/^[a-z0-9]+(-[a-z0-9]+)*$/i.test(slug) || !/^[a-f0-9-]{36}$/.test(token)) {
        fail('Page unavailable');
        return;
      }
      try {
        const response = await fetch('/api/public/campaigns/' + slug + '/' + token + '/', {
          credentials: 'omit',
          signal: controller.signal,
        });
        if (response.status === 404) {
          fail('Page unavailable');
          return;
        }
        if (!response.ok) throw new Error();
        const data = (await response.json()) as Page;
        if (typeof data.headline !== 'string' || !Object.hasOwn(themes, data.theme))
          throw new Error();
        if (!controller.signal.aborted) set(data);
      } catch {
        if (!controller.signal.aborted) fail('Could not load this page. Please try again.');
      }
    }
    void load();
    return () => {
      controller.abort();
    };
  }, [slug, token]);
  return (
    <main>
      {page ? (
        <Canvas alias={alias} page={page} url={location.origin + '/p/' + slug + '/' + token} />
      ) : (
        <div className="mx-auto max-w-xl p-10">
          {error ? (
            <>
              <h1 className="text-3xl font-bold">{error}</h1>
              <a className="underline" href="/">
                Visit Waitlify
              </a>
            </>
          ) : (
            <p role="status">Loading page…</p>
          )}
        </div>
      )}
    </main>
  );
}
