import React, { createContext, useContext, useEffect, useState } from "react";
import { fetchCurrentDoctor, loginDoctor, registerDoctor } from "../api/auth";
import { getStoredToken, setStoredToken } from "../api/client";
import type { DoctorProfile } from "../types/clinical";

interface AuthContextValue {
  doctor: DoctorProfile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    specialty?: string;
    hospital_name?: string;
  }) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [doctor, setDoctor] = useState<DoctorProfile | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setLoading(false);
      return;
    }
    fetchCurrentDoctor()
      .then((profile) => setDoctor(profile))
      .catch(() => setStoredToken(null))
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await loginDoctor({ email, password });
    setDoctor(res.doctor);
  };

  const register = async (payload: {
    email: string;
    password: string;
    full_name: string;
    specialty?: string;
    hospital_name?: string;
  }) => {
    const res = await registerDoctor(payload);
    setDoctor(res.doctor);
  };

  const logout = () => {
    setStoredToken(null);
    setDoctor(null);
  };

  return (
    <AuthContext.Provider value={{ doctor, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
