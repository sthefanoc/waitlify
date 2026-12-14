import { useLayoutEffect } from 'react';

/**
 * Overrides the document referrer policy while the calling component is mounted and
 * restores the previous policy on unmount. Used on pages whose URL carries secrets.
 */
export function useReferrerPolicy(policy: ReferrerPolicy): void {
  useLayoutEffect(() => {
    const existing = document.head.querySelector<HTMLMetaElement>('meta[name="referrer"]');
    const previous = existing?.content ?? null;
    const meta = existing ?? document.createElement('meta');
    meta.name = 'referrer';
    meta.content = policy;
    if (!existing) {
      document.head.prepend(meta);
    }

    return () => {
      if (previous === null) {
        meta.remove();
      } else {
        meta.content = previous;
      }
    };
  }, [policy]);
}
