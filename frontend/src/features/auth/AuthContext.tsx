import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import {
  api,
  refreshSession,
  setAccessToken,
  setSessionLostHandler,
  type Session,
  type User,
} from "@/lib/api";

interface Auth {
  user: User | null;
  loading: boolean;
  startSession: (session: Session) => void;
  setUser: (user: User) => void;
  logout: () => Promise<void>;
}

const Context = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setSessionLostHandler(() => setUser(null));
    // After a page reload, the httpOnly cookie restores the session.
    refreshSession()
      .then((session) => setUser(session?.user ?? null))
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  const value: Auth = {
    user,
    loading,
    setUser,
    startSession: (session) => {
      setAccessToken(session.access_token);
      setUser(session.user);
    },
    logout: async () => {
      // If the server is unreachable this throws and the user stays signed in,
      // which is honest: the cookie would still be valid.
      await api("/auth/logout", "POST");
      setAccessToken(null);
      setUser(null);
    },
  };
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useAuth() {
  const value = useContext(Context);
  if (!value) throw new Error("useAuth needs AuthProvider");
  return value;
}
