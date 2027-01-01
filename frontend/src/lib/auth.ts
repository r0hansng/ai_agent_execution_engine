"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "./api-client";
import type { AuthResponse, User } from "./types";

export function register(email: string, password: string): Promise<AuthResponse> {
  return api.post<AuthResponse>("/auth/register", { email, password });
}

export function login(email: string, password: string): Promise<AuthResponse> {
  return api.post<AuthResponse>("/auth/login", { email, password });
}

export async function logout(): Promise<void> {
  // The server clears the HttpOnly cookie; the caller performs the
  // client-side navigation via the router.
  await api.post<void>("/auth/logout");
}

export function fetchMe(): Promise<User> {
  return api.get<User>("/auth/me");
}

/** Client-side current-user hook used by the dashboard layout and nav. */
export function useCurrentUser() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const me = await fetchMe();
      setUser(me);
      return me;
    } catch {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { user, loading, refresh, setUser };
}
