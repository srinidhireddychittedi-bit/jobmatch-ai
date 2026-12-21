"use client";

// Loads one backend resource for a page: the data, a friendly error, and reload(). State is
// set only when the answer arrives, and an answer for a page that was left is ignored.

import { useCallback, useEffect, useState } from "react";

import { api, ApiError } from "./api";

type Result<T> = { key: string; data?: T; error?: string; status?: number };

export function useApi<T>(path: string | null) {
  const [version, setVersion] = useState(0);
  const [result, setResult] = useState<Result<T> | null>(null);
  const key = `${path}#${version}`;

  useEffect(() => {
    if (path === null) return;
    let current = true;
    api<T>(path)
      .then((data) => current && setResult({ key, data }))
      .catch((caught) => {
        if (!current) return;
        const error = caught instanceof ApiError ? caught : new ApiError(0, "Could not load this.");
        setResult({ key, error: error.message, status: error.status });
      });
    return () => {
      current = false;
    };
  }, [path, key]);

  const fresh = result?.key === key ? result : null;
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const setData = useCallback(
    (update: (data: T) => T) =>
      setResult((r) => (r && r.data !== undefined ? { ...r, data: update(r.data) } : r)),
    [],
  );
  return {
    data: fresh?.data,
    error: fresh?.error,
    status: fresh?.status,
    loading: path !== null && fresh === null,
    reload,
    setData,
  };
}
