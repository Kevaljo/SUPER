import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { auth, setCsrfToken, setUnauthorizedHandler } from '../api/client.js';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [csrfToken, setToken] = useState('');
  const [loading, setLoading] = useState(true);

  const applySession = useCallback((data) => {
    setUser(data.user);
    setToken(data.csrf_token || '');
    setCsrfToken(data.csrf_token || '');
  }, []);

  const clearSession = useCallback(() => {
    setUser(null);
    setToken('');
    setCsrfToken('');
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const data = await auth.me();
      applySession(data);
      return data.user;
    } catch {
      clearSession();
      return null;
    }
  }, [applySession, clearSession]);

  useEffect(() => {
    let alive = true;
    auth
      .me()
      .then((data) => alive && applySession(data))
      .catch(() => alive && clearSession())
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [applySession, clearSession]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearSession();
    });
  }, [clearSession]);

  const login = useCallback(
    async (email, password) => {
      const data = await auth.login({ email, password });
      applySession(data);
      return data.user;
    },
    [applySession]
  );

  const register = useCallback(
    async (payload) => {
      const data = await auth.register(payload);
      applySession(data);
      return data.user;
    },
    [applySession]
  );

  const logout = useCallback(async () => {
    try {
      await auth.logout();
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const patchUser = useCallback((next) => setUser(next), []);

  const value = useMemo(
    () => ({ user, csrfToken, loading, login, register, logout, refreshUser, patchUser, clearSession }),
    [user, csrfToken, loading, login, register, logout, refreshUser, patchUser, clearSession]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
