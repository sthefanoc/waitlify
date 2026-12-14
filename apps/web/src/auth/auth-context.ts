import { createContext, useContext, useEffect } from 'react';
import type { Credentials, User } from '../lib/auth-api';

/**
 * `idle`: no session check has been requested yet (public pages never trigger one).
 * `loading`: `GET /api/auth/me/` is in flight.
 * `error`: the session could not be checked (network or server failure).
 */
export type SessionStatus = 'idle' | 'loading' | 'authenticated' | 'anonymous' | 'error';

export interface AuthContextValue {
  status: SessionStatus;
  user: User | null;
  /** Starts a session check when none has run yet or the last one failed. */
  restore: () => void;
  signIn: (credentials: Credentials) => Promise<User>;
  signOut: () => Promise<void>;
  /** Replaces the cached user after a profile update. */
  replaceUser: (user: User) => void;
  /** Drops the cached session after the server reports it is no longer valid. */
  markSignedOut: () => void;
}

export const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) {
    throw new Error('useAuth must be used inside <AuthProvider>.');
  }
  return value;
}

/** Like {@link useAuth}, but also restores the session from the server on first use. */
export function useSession(): AuthContextValue {
  const auth = useAuth();
  const { restore } = auth;
  useEffect(() => {
    restore();
  }, [restore]);
  return auth;
}
