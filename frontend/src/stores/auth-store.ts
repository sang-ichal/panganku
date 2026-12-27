import { create } from "zustand";
import { apiRequest } from "@/lib/api";
import type { User } from "@/types";

interface AuthState {
  user: User | null;
  token: string | null;
  hydrated: boolean;
  setSession: (token: string, user: User) => void;
  clearSession: () => void;
  hydrate: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: null,
  hydrated: false,

  setSession: (token, user) => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem("agronova_token", token);
      window.localStorage.setItem("agronova_user", JSON.stringify(user));
    }
    set({ token, user, hydrated: true });
  },

  clearSession: () => {
    if (typeof window !== "undefined") {
      window.localStorage.removeItem("agronova_token");
      window.localStorage.removeItem("agronova_user");
    }
    set({ token: null, user: null, hydrated: true });
  },

  hydrate: async () => {
    if (typeof window === "undefined") return;
    const token = window.localStorage.getItem("agronova_token");
    const rawUser = window.localStorage.getItem("agronova_user");
    if (!token) {
      set({ token: null, user: null, hydrated: true });
      return;
    }
    if (rawUser) {
      try {
        set({ token, user: JSON.parse(rawUser), hydrated: true });
      } catch {
        set({ token, hydrated: true });
      }
    }
    try {
      const me = await apiRequest<User>("/auth/me");
      window.localStorage.setItem("agronova_user", JSON.stringify(me));
      set({ token, user: me, hydrated: true });
    } catch {
      window.localStorage.removeItem("agronova_token");
      window.localStorage.removeItem("agronova_user");
      set({ token: null, user: null, hydrated: true });
    }
  },

  refreshUser: async () => {
    try {
      const me = await apiRequest<User>("/auth/me");
      if (typeof window !== "undefined") {
        window.localStorage.setItem("agronova_user", JSON.stringify(me));
      }
      set({ user: me });
    } catch {
      // ignore
    }
  },
}));
