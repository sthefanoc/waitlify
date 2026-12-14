import { useCallback, useMemo, useRef, useState, type ReactNode } from 'react';
import { fetchCurrentUser, login, logout, type Credentials, type User } from '../lib/auth-api';
import { AuthContext, type AuthContextValue, type SessionStatus } from './auth-context';

interface SessionState {
  status: SessionStatus;
  user: User | null;
}

const ANONYMOUS: SessionState = { status: 'anonymous', user: null };

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<SessionState>({ status: 'idle', user: null });
  // Mirrors `session.status` so callbacks stay stable and can de-duplicate restores.
  const statusRef = useRef<SessionStatus>('idle');
  // Incremented by every explicit sign-in/out so a slower, older restore cannot win.
  const generationRef = useRef(0);

  const commit = useCallback((next: SessionState) => {
    statusRef.current = next.status;
    setSession(next);
  }, []);

  const restore = useCallback(() => {
    if (statusRef.current !== 'idle' && statusRef.current !== 'error') {
      return;
    }
    generationRef.current += 1;
    const generation = generationRef.current;
    commit({ status: 'loading', user: null });

    fetchCurrentUser().then(
      (user) => {
        if (generation === generationRef.current) {
          commit(user ? { status: 'authenticated', user } : ANONYMOUS);
        }
      },
      () => {
        if (generation === generationRef.current) {
          commit({ status: 'error', user: null });
        }
      },
    );
  }, [commit]);

  const signIn = useCallback(
    async (credentials: Credentials) => {
      const user = await login(credentials);
      generationRef.current += 1;
      commit({ status: 'authenticated', user });
      return user;
    },
    [commit],
  );

  const signOut = useCallback(async () => {
    await logout();
    generationRef.current += 1;
    commit(ANONYMOUS);
  }, [commit]);

  const replaceUser = useCallback(
    (user: User) => {
      commit({ status: 'authenticated', user });
    },
    [commit],
  );

  const markSignedOut = useCallback(() => {
    generationRef.current += 1;
    commit(ANONYMOUS);
  }, [commit]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status: session.status,
      user: session.user,
      restore,
      signIn,
      signOut,
      replaceUser,
      markSignedOut,
    }),
    [session, restore, signIn, signOut, replaceUser, markSignedOut],
  );

  return <AuthContext value={value}>{children}</AuthContext>;
}
