import { Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { LoadState } from "@/components/LoadState";
import { Button } from "@/components/ui/button";
import { Alert, Card, Field } from "@/components/ui/primitives";
import { usePreferences } from "@/i18n/preferences";
import type { Key } from "@/i18n/translations";
import { api, type ApiKey } from "@/lib/api";
import { errorKey } from "@/lib/errors";
import { formatDate } from "@/lib/format";
import { useLoad } from "@/lib/useLoad";

export function ApiKeysCard() {
  const { t, lang } = usePreferences();
  const state = useLoad("api-keys", () => api<ApiKey[]>("/api-keys"));
  const [name, setName] = useState("");
  const [created, setCreated] = useState<string | null>(null);
  const [error, setError] = useState<Key | null>(null);

  async function run(action: () => Promise<void>) {
    setError(null);
    try {
      await action();
      state.reload();
    } catch (e) {
      setError(errorKey(e));
    }
  }

  function create(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const { key } = await api<ApiKey & { key: string }>("/api-keys", "POST", { name });
      setCreated(key);
      setName("");
    });
  }

  return (
    <Card className="space-y-4">
      <div>
        <h2 className="font-semibold">{t("apiKeys")}</h2>
        <p className="text-sm text-muted">{t("apiKeysText")}</p>
      </div>
      {error && <Alert>{t(error)}</Alert>}
      {created && (
        <div role="status" className="rounded-md border border-primary p-3 text-sm">
          <p>{t("copyNow")}</p>
          <code dir="ltr" className="mt-2 block select-all break-all" data-testid="new-key">
            {created}
          </code>
        </div>
      )}
      <LoadState state={state}>
        {(keys) => (
          <ul className="space-y-2 text-sm">
            {keys.length === 0 && <li className="text-muted">{t("noKeys")}</li>}
            {keys.map((key) => (
              <li key={key.id} className="flex items-center justify-between gap-2">
                <span className="min-w-0">
                  <bdi className="font-medium">{key.name}</bdi>
                  <span className="block text-muted">
                    {t("lastUsed")}:{" "}
                    {key.last_used_at ? formatDate(key.last_used_at.slice(0, 10), lang) : t("never")}
                  </span>
                </span>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={`${t("delete")}: ${key.name}`}
                  onClick={() =>
                    confirm(t("confirmKey")) && run(() => api(`/api-keys/${key.id}`, "DELETE"))
                  }
                >
                  <Trash2 size={18} />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </LoadState>
      <form onSubmit={create} className="space-y-3">
        <Field
          label={t("keyName")}
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
          maxLength={100}
        />
        <Button type="submit" variant="outline">
          {t("createKey")}
        </Button>
      </form>
    </Card>
  );
}
