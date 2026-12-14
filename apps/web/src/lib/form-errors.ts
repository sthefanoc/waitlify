import { ApiError, errorMessage } from './api';

export type FormFieldErrors<Field extends string> = Partial<Record<Field, readonly string[]>>;

export interface FormErrorState<Field extends string> {
  fields: FormFieldErrors<Field>;
  form: string | null;
}

/**
 * Splits an error thrown by the API client into messages for known form fields and one
 * form-level message. Errors for keys the form does not render (for example `uid` or
 * `token` on the reset form) are surfaced at form level so none are silently dropped.
 */
export function toFormErrors<Field extends string>(
  error: unknown,
  knownFields: readonly Field[],
): FormErrorState<Field> {
  if (!(error instanceof ApiError)) {
    return { fields: {}, form: errorMessage(error) };
  }

  const fields: FormFieldErrors<Field> = {};
  const formMessages: string[] = [...error.nonFieldErrors];
  const known = new Set<string>(knownFields);

  for (const [key, messages] of Object.entries(error.fieldErrors)) {
    if (key === 'non_field_errors' || messages === undefined) {
      continue;
    }
    if (known.has(key)) {
      fields[key as Field] = messages;
    } else {
      formMessages.push(...messages);
    }
  }

  const hasFieldErrors = Object.keys(fields).length > 0;
  let form: string | null = formMessages.length > 0 ? formMessages.join(' ') : null;
  if (form === null && !hasFieldErrors) {
    form = error.message;
  }
  return { fields, form };
}

export function hasErrors<Field extends string>(fields: FormFieldErrors<Field>): boolean {
  return Object.values(fields).some((messages) => Array.isArray(messages) && messages.length > 0);
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function isPlausibleEmail(value: string): boolean {
  return EMAIL_PATTERN.test(value.trim());
}
