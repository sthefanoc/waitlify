import { describe, expect, it } from 'vitest';
import { ApiError, NETWORK_ERROR_MESSAGE, NetworkError, toApiError } from './api';
import { hasErrors, isPlausibleEmail, toFormErrors } from './form-errors';

describe('toFormErrors', () => {
  it('maps known fields and keeps non-field errors at form level', () => {
    const error = toApiError(400, {
      new_password: ['This password is too common.'],
      non_field_errors: ['The password reset link is invalid or has expired.'],
    });

    expect(toFormErrors(error, ['new_password'])).toEqual({
      fields: { new_password: ['This password is too common.'] },
      form: 'The password reset link is invalid or has expired.',
    });
  });

  it('surfaces errors for fields the form does not render', () => {
    const error = toApiError(400, {
      token: ['Ensure this field has no more than 128 characters.'],
    });
    expect(toFormErrors(error, ['new_password'])).toEqual({
      fields: {},
      form: 'Ensure this field has no more than 128 characters.',
    });
  });

  it('uses the error message when there is nothing field-specific', () => {
    const error = new ApiError(429, 'Slow down.', 'Slow down.', {});
    expect(toFormErrors(error, ['email'])).toEqual({ fields: {}, form: 'Slow down.' });
  });

  it('handles network failures', () => {
    expect(toFormErrors(new NetworkError(), ['email'])).toEqual({
      fields: {},
      form: NETWORK_ERROR_MESSAGE,
    });
  });
});

describe('helpers', () => {
  it('detects whether any field has messages', () => {
    expect(hasErrors({})).toBe(false);
    expect(hasErrors({ email: [] })).toBe(false);
    expect(hasErrors({ email: ['Required.'] })).toBe(true);
  });

  it('checks email plausibility without being the source of truth', () => {
    expect(isPlausibleEmail(' ada@example.com ')).toBe(true);
    expect(isPlausibleEmail('ada@example')).toBe(false);
    expect(isPlausibleEmail('ada example.com')).toBe(false);
  });
});
