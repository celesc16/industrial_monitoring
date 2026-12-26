import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";

import {
  DEMO_CREDENTIALS,
  SESSION_EXPIRED_EVENT,
  clearSession,
  loadSession,
  login,
  saveSession,
} from "./auth";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => loadSession());
  const [sessionExpired, setSessionExpired] = useState(false);

  useEffect(() => {
    function handleExpired() {
      clearSession();
      setSession(null);
      setSessionExpired(true);
    }

    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired);

    return () =>
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired);
  }, []);

  const loginWith = useCallback(async (credentials) => {
    const nextSession = await login(credentials);

    saveSession(nextSession);
    setSession(nextSession);
    setSessionExpired(false);

    return nextSession;
  }, []);

  const loginAs = useCallback(async (role) => {
    const credentials = DEMO_CREDENTIALS[role];

    if (!credentials) {
      throw new Error(`Rol no soportado: ${role}`);
    }

    return loginWith(credentials);
  }, [loginWith]);

  const logout = useCallback(() => {
    clearSession();
    setSession(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{ session, sessionExpired, loginWith, loginAs, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);

  if (context === null) {
    throw new Error("useAuth debe usarse dentro de un AuthProvider");
  }

  return context;
}
