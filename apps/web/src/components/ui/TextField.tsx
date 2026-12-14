import { useId, useState, type InputHTMLAttributes } from 'react';

type NativeInputProps = Omit<
  InputHTMLAttributes<HTMLInputElement>,
  'id' | 'aria-invalid' | 'aria-describedby' | 'type'
>;

interface TextFieldProps extends NativeInputProps {
  label: string;
  type?: 'text' | 'email' | 'password';
  hint?: string | undefined;
  errors?: readonly string[] | undefined;
  /** Adds a show/hide toggle to password inputs. */
  revealable?: boolean;
}

export function TextField({
  label,
  type = 'text',
  hint,
  errors,
  revealable = false,
  className,
  ...inputProps
}: TextFieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const [revealed, setRevealed] = useState(false);
  const hasErrors = errors !== undefined && errors.length > 0;
  const describedBy =
    [hint ? hintId : null, hasErrors ? errorId : null].filter(Boolean).join(' ') || undefined;
  const showToggle = type === 'password' && revealable;
  const inputType = showToggle && revealed ? 'text' : type;

  return (
    <div className={className}>
      <label htmlFor={id} className="block text-sm font-medium text-slate-800">
        {label}
      </label>
      <div className="relative mt-1.5">
        <input
          {...inputProps}
          id={id}
          type={inputType}
          aria-invalid={hasErrors || undefined}
          aria-describedby={describedBy}
          className={[
            'block w-full rounded-md border bg-white px-3 py-2 text-sm text-slate-900 shadow-sm placeholder:text-slate-400',
            'focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/30 focus:outline-none',
            'disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-500',
            hasErrors ? 'border-rose-400' : 'border-slate-300',
            showToggle ? 'pr-16' : '',
          ].join(' ')}
        />
        {showToggle ? (
          <button
            type="button"
            onClick={() => {
              setRevealed((current) => !current);
            }}
            aria-pressed={revealed}
            aria-label={revealed ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
            className="absolute inset-y-0 right-0 my-1 mr-1 rounded px-2 text-xs font-medium text-slate-500 hover:text-slate-800 focus-visible:outline-2 focus-visible:outline-indigo-600"
          >
            {revealed ? 'Hide' : 'Show'}
          </button>
        ) : null}
      </div>
      {hint ? (
        <p id={hintId} className="mt-1.5 text-xs text-slate-500">
          {hint}
        </p>
      ) : null}
      {hasErrors ? (
        <ul id={errorId} className="mt-1.5 space-y-0.5 text-xs text-rose-700">
          {errors.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}
