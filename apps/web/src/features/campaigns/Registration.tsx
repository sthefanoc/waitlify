import { useState, type SubmitEvent } from 'react';
import { Questions } from './Questions';
import type { Visible } from './question';

import { Receipt } from './Payments';
import { money, redirect, type Price } from './payment';
interface Props {
  price?: Price | undefined;
  questions: Visible[];
  revision: string;
  endpoint: string;
  button: string;
}
const input = 'mt-1 block w-full rounded-lg border border-current/40 bg-white p-3';
export function Registration({ questions, revision, endpoint, button, price }: Props) {
  const [pending, show] = useState(() => {
    try {
      return !!sessionStorage.getItem(endpoint);
    } catch {
      return false;
    }
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState('');
  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = new FormData(event.currentTarget);
    const answers = [];
    for (const q of questions) {
      if (!q.id) {
        setError('Reload this page to refresh the questions.');
        return;
      }
      const values = form.getAll(q.id);
      const first = typeof values[0] === 'string' ? values[0] : '';
      if (!first.trim()) {
        if (q.required) {
          setError('Please answer “' + q.label + '”.');
          return;
        }
        continue;
      }
      answers.push({
        question: q.id,
        value:
          q.kind === 'multiple_choice' ? values : q.kind === 'boolean' ? first === 'Yes' : first,
      });
    }
    const name = form.get('name');
    if (typeof name !== 'string' || !name.trim()) {
      setError('Enter your name.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      let token: string | undefined;
      if (price) {
        token =
          sessionStorage.getItem(endpoint) ??
          Array.from(crypto.getRandomValues(new Uint8Array(32)), (n) =>
            n.toString(16).padStart(2, '0'),
          ).join('');
        sessionStorage.setItem(endpoint, token);
      }
      const response = await fetch(endpoint, {
        method: 'POST',
        credentials: 'omit',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name,
          email: form.get('email'),
          consent: form.has('consent'),
          launch_opt_in: form.has('launch'),
          price,
          token,
          answers,
          revision,
        }),
      });
      if (response.status === 201) {
        show(true);
        const { url } = (await response.json()) as { url: string | null };
        if (url) redirect(url);
        return;
      }
      if (price && response.status >= 500) {
        show(true);
        return;
      }
      if (price && response.status !== 429) sessionStorage.removeItem(endpoint);
      if (response.status === 202) setDone('Thank you. Your request was received.');
      else if (response.status === 404) setDone('This waitlist is unavailable.');
      else if (response.status === 409) {
        const data = (await response.json()) as { detail: string };
        setDone(
          data.detail === 'unavailable'
            ? 'Cannot start another checkout. Check your original tab or contact the organizer.'
            : data.detail === 'full'
              ? 'This waitlist is full.'
              : price
                ? 'The price or questions changed. Reload before continuing.'
                : 'Questions changed. Reload the page before submitting again.',
        );
      } else if (response.status === 400)
        setError('Check your name, email and answers. Use an email address with ASCII characters.');
      else if (response.status === 429)
        setError('Too many requests. Please wait a minute and try again.');
      else throw new Error();
    } catch {
      if (price) {
        try {
          if (sessionStorage.getItem(endpoint)) {
            show(true);
            return;
          }
        } catch {
          setError('Allow temporary browser storage to resume Stripe Checkout.');
          return;
        }
      }
      setError('We could not confirm your request. Please try again.');
    } finally {
      setBusy(false);
    }
  }
  if (pending)
    return (
      <Receipt
        endpoint={endpoint}
        button={button}
        reset={() => {
          sessionStorage.removeItem(endpoint);
          show(false);
        }}
      />
    );
  return done ? (
    <p role="status" className="font-semibold">
      {done}
    </p>
  ) : (
    <form
      method="post"
      autoComplete="off"
      onSubmit={(e) => void submit(e)}
      className="mx-auto max-w-xl rounded-2xl bg-white/70 p-5 text-left"
    >
      <fieldset disabled={busy} className="min-w-0 space-y-5">
        <legend className="mb-4 text-xl font-bold">Join the waitlist</legend>
        <label className="block">
          Name
          <input className={input} required name="name" maxLength={120} />
        </label>
        <label className="block">
          Email
          <input className={input} required name="email" type="email" maxLength={254} />
        </label>
        {questions.length > 0 && <Questions questions={questions} live />}
        <label className="flex items-start gap-3 text-sm">
          <input className="mt-1" required type="checkbox" name="consent" />I agree to share my
          name, email and answers with the campaign organizer for this waitlist and receive a
          registration receipt. Waitlist details are scheduled for deletion after 180 days. Contact
          the organizer for earlier removal. Please omit sensitive information.
        </label>
        <label className="flex items-start gap-3 text-sm">
          <input type="checkbox" name="launch" className="mt-1" />
          Email me once when this campaign launches (optional). Unsubscribe in your receipt.
        </label>
        {price && (
          <p>
            One-time reservation · <strong>{money(price)}</strong>. Stripe test mode only. Use test
            details only. Checkout holds a place for up to three hours. Confirmation requires
            verified payment.
          </p>
        )}
        {price && (
          <p className="text-sm">
            Stripe processes checkout details separately. Waitlify keeps payment references for 180
            days or longer for unresolved attempts. Keep this tab open to resume.
          </p>
        )}
        {error && <p role="alert">{error}</p>}
        <button className={button} type="submit">
          {busy ? 'Submitting…' : price ? 'Continue to Stripe' : 'Join waitlist'}
        </button>
      </fieldset>
    </form>
  );
}
