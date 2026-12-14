import type { ReactNode } from 'react';

export type AlertTone = 'error' | 'success' | 'info';

const toneStyles: Record<AlertTone, string> = {
  error: 'border-rose-200 bg-rose-50 text-rose-900',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-900',
  info: 'border-indigo-200 bg-indigo-50 text-indigo-900',
};

interface AlertProps {
  tone: AlertTone;
  title?: string;
  children?: ReactNode;
}

/** Errors are announced assertively (`role="alert"`); other tones politely. */
export function Alert({ tone, title, children }: AlertProps) {
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={`rounded-lg border px-4 py-3 text-sm ${toneStyles[tone]}`}
    >
      {title ? <p className="font-semibold">{title}</p> : null}
      {children ? <div className={title ? 'mt-1' : undefined}>{children}</div> : null}
    </div>
  );
}
