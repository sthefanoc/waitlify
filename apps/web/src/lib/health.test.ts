import { describe, expect, it } from 'vitest';
import { isHealthyPayload } from './health';

describe('isHealthyPayload', () => {
  it('accepts the documented healthy payload', () => {
    expect(isHealthyPayload({ status: 'ok' })).toBe(true);
  });

  it.each([null, undefined, 'ok', {}, { status: 'degraded' }, { status: true }])(
    'rejects %j',
    (body) => {
      expect(isHealthyPayload(body)).toBe(false);
    },
  );
});
