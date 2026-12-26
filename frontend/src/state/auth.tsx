// Who is logged in. Loaded once from GET /api/auth/me; updated by log-in, sign-up, log-out.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api, type User } from '../lib/api';

interface AuthValue {
  /** undefined while the first /auth/me is in flight. */
  user: User | null | undefined;
  login: (email: string, password: string) => Promise<User>;
  signup: (email: string, username: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  /** Shows a newly equipped avatar in the top bar without reloading the user. */
  setAvatar: (avatar: string | null) => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null | undefined>(undefined);

  // A failed check (network, 429, 5xx) is retried before treating the visitor as a guest,
  // so a logged-in player isn't shown the logged-out site because of one bad response.
  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = (attempt: number) => {
      api
        .me()
        .then((u) => live && setUser(u))
        .catch(() => {
          if (!live) return;
          if (attempt >= 3) setUser(null);
          else timer = setTimeout(() => load(attempt + 1), 1000 * 2 ** attempt);
        });
    };
    load(0);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const u = await api.login({ email, password });
    setUser(u);
    return u;
  }, []);

  const signup = useCallback(async (email: string, username: string, password: string) => {
    const u = await api.signup({ email, username, password });
    setUser(u);
    return u;
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      setUser(null);
    }
  }, []);

  const setAvatar = useCallback((avatar: string | null) => {
    setUser((current) => (current ? { ...current, avatar } : current));
  }, []);

  const value = useMemo(() => ({ user, login, signup, logout, setAvatar }), [user, login, signup, logout, setAvatar]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const v = useContext(AuthContext);
  if (!v) throw new Error('useAuth outside AuthProvider');
  return v;
}
