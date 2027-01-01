"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "./api-client";

/**
 * Minimal GET hook. Pass `null` to skip. Changing `path` (including its query
 * string) refetches; `reload()` forces a refresh.
 */
export function useApi<T>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState<boolean>(path !== null);
  const [nonce, setNonce] = useState(0);

  const reload = useCallback(() => setNonce((n) => n + 1), []);

  useEffect(() => {
    if (path === null) {
      setLoading(false);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);

    api
      .get<T>(path)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof ApiError ? err : new ApiError("Failed to load data.", 0),
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [path, nonce]);

  return { data, error, loading, reload, setData };
}
