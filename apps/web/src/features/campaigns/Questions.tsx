import type { Visible } from './question';
export function Questions({ questions, live = false }: { questions: Visible[]; live?: boolean }) {
  const box = 'w-full rounded-lg border border-current/25 bg-white/70 p-3';
  return (
    <section className="space-y-5 rounded-2xl bg-white/60 p-5 text-left">
      {!live && (
        <>
          <h3 className="font-bold">Questionnaire preview</h3>
          <p className="text-sm">Preview only. Responses cannot be entered or submitted.</p>
        </>
      )}
      {questions.map((q, i) => {
        const title = q.label || 'Untitled question';
        return (
          <fieldset disabled={!live} key={i} className="min-w-0 space-y-2">
            <legend className="font-semibold">
              {i + 1}. {title} {q.required && <span className="text-sm">(required)</span>}
            </legend>
            {q.description && <p className="text-sm whitespace-pre-wrap">{q.description}</p>}
            {q.kind === 'short_text' ? (
              <input
                name={q.id}
                maxLength={q.max_length ?? undefined}
                required={live && q.required}
                aria-label={title}
                className={box}
              />
            ) : q.kind === 'long_text' ? (
              <textarea
                name={q.id}
                maxLength={q.max_length ?? undefined}
                required={live && q.required}
                aria-label={title}
                className={box}
              />
            ) : (
              (q.kind === 'boolean' ? ['Yes', 'No'] : q.options).map((option, j) => (
                <label key={j} className="flex items-start gap-2">
                  <input
                    name={q.id}
                    value={option}
                    required={live && q.required && q.kind !== 'multiple_choice'}
                    className="mt-1.5 shrink-0"
                    type={q.kind === 'multiple_choice' ? 'checkbox' : 'radio'}
                  />
                  {option || 'Option ' + String(j + 1)}
                </label>
              ))
            )}
          </fieldset>
        );
      })}
    </section>
  );
}
