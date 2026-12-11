import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { api, tokens } from '../services/api';
import type { Tokens, User } from '../types';

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  pinLogin: (pin: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  // Only wait for /auth/me when there is a saved session to check.
  const [loading, setLoading] = useState(() => Boolean(tokens.access || tokens.refresh));

  const refreshUser = useCallback(async () => {
    if (!tokens.access && !tokens.refresh) {
      setUser(null);
      return;
    }
    try {
      const { data } = await api.get<User>('/auth/me');
      setUser(data);
    } catch {
      tokens.clear();
      setUser(null);
    }
  }, []);

  useEffect(() => {
    if (tokens.access || tokens.refresh) {
      api
        .get<User>('/auth/me')
        .then(({ data }) => setUser(data))
        .catch(() => tokens.clear())
        .finally(() => setLoading(false));
    }
    const onLoggedOut = () => setUser(null);
    window.addEventListener('leo:logged-out', onLoggedOut);
    return () => window.removeEventListener('leo:logged-out', onLoggedOut);
  }, []);

  const finish = useCallback(
    async (t: Tokens) => {
      tokens.set(t);
      await refreshUser();
    },
    [refreshUser],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const { data } = await api.post<Tokens>('/auth/login', { email, password });
      await finish(data);
    },
    [finish],
  );

  const pinLogin = useCallback(
    async (pin: string) => {
      const { data } = await api.post<Tokens>('/auth/pin-login', { pin });
      await finish(data);
    },
    [finish],
  );

  const logout = useCallback(async () => {
    const rt = tokens.refresh;
    tokens.clear();
    setUser(null);
    if (rt) await api.post('/auth/logout', { refresh_token: rt }).catch(() => undefined);
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, pinLogin, logout, refreshUser }),
    [user, loading, login, pinLogin, logout, refreshUser],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
