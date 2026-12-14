import { useCallback, useEffect, useState } from 'react';
import { fetchBackendHealth, HEALTH_TIMEOUT_MS, type HealthState } from '../lib/health';

export interface BackendHealth {
  state: HealthState;
  refresh: () => void;
}

export function useBackendHealth(): BackendHealth {
  const [state, setState] = useState<HealthState>('checking');
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const timeoutId = window.setTimeout(() => {
      controller.abort();
    }, HEALTH_TIMEOUT_MS);

    void fetchBackendHealth(controller.signal)
      .then((healthy) => {
        if (active) {
          setState(healthy ? 'online' : 'offline');
        }
      })
      .catch(() => {
        if (active) {
          setState('offline');
        }
      })
      .finally(() => {
        window.clearTimeout(timeoutId);
      });

    return () => {
      active = false;
      window.clearTimeout(timeoutId);
      controller.abort();
    };
  }, [attempt]);

  const refresh = useCallback(() => {
    setState('checking');
    setAttempt((current) => current + 1);
  }, []);

  return { state, refresh };
}
