import { useEffect, useState } from "react";
import { load } from "../api";

export function useData<T>(path: string): [T | null, string | undefined] {
  const [d, setD] = useState<T | null>(null);
  const [e, setE] = useState<string | undefined>(undefined);
  useEffect(() => {
    let cancelled = false;
    setD(null);
    setE(undefined);
    load<T>(path)
      .then((res) => {
        if (!cancelled) setD(res);
      })
      .catch((err: Error) => {
        if (!cancelled) setE(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [path]);
  return [d, e];
}
