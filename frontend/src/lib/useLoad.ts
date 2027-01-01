import { useCallback, useEffect, useState } from "react";
import type { Key } from "@/i18n/translations";
import { errorKey } from "./errors";

/** Loads data when `key` changes. Late answers to an old key are ignored. */
export function useLoad<T>(key: string, load: () => Promise<T>) {
  const [state, setState] = useState<{ data: T | null; error: Key | null; busy: boolean }>({
    data: null,
    error: null,
    busy: true,
  });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    setState((s) => ({ ...s, error: null, busy: true }));
    load()
      .then((data) => current && setState({ data, error: null, busy: false }))
      .catch((e) => current && setState({ data: null, error: errorKey(e), busy: false }));
    return () => {
      current = false;
    };
    // `key` describes everything `load` depends on.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, attempt]);

  return { ...state, reload: useCallback(() => setAttempt((n) => n + 1), []) };
}
