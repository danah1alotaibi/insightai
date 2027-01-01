import { translations, type Key } from "@/i18n/translations";
import { ApiError } from "./api";

/** Turns an HTTP status into a translated message. */
export function errorKey(error: unknown, overrides: Record<number, Key> = {}): Key {
  if (!(error instanceof ApiError)) return "errGeneric";
  const specific = `err_${error.code}`;
  if (specific in translations.en) return specific as Key;
  const defaults: Record<number, Key> = { 0: "errNetwork", 422: "errInvalid", 429: "errTooMany" };
  return overrides[error.status] ?? defaults[error.status] ?? "errGeneric";
}
