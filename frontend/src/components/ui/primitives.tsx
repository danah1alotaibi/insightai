import { useId, type ComponentProps, type ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Card({ className, ...props }: ComponentProps<"section">) {
  return <section className={cn("rounded-xl border border-border bg-card p-6", className)} {...props} />;
}

/** Input with a linked label and optional hint, so screen readers announce both. */
export function Field({
  label,
  hint,
  className,
  ...props
}: ComponentProps<"input"> & { label: string; hint?: string }) {
  const id = useId();
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium">
        {label}
      </label>
      <input
        id={id}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className={cn("h-10 w-full rounded-md border border-border bg-background px-3 text-sm", className)}
        {...props}
      />
      {hint && (
        <p id={`${id}-hint`} className="text-xs text-muted">
          {hint}
        </p>
      )}
    </div>
  );
}

export function Select({
  label,
  className,
  children,
  ...props
}: ComponentProps<"select"> & { label: string }) {
  const id = useId();
  return (
    <div className="min-w-0 space-y-1.5">
      <label htmlFor={id} className="block text-sm font-medium">
        {label}
      </label>
      <select
        id={id}
        className={cn("h-10 w-full rounded-md border border-border bg-background px-3 text-sm", className)}
        {...props}
      >
        {children}
      </select>
    </div>
  );
}

/** Neutral information the reader should know, such as missing values. */
export function Note({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-md border border-border bg-card px-3 py-2 text-sm text-muted">{children}</p>
  );
}

export function Alert({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="rounded-md border border-danger px-3 py-2 text-sm text-danger">
      {children}
    </p>
  );
}

export function PageTitle({ children }: { children: ReactNode }) {
  return <h1 className="mb-6 text-2xl font-semibold">{children}</h1>;
}

/** Severity or priority. The word is always shown, so colour is never the only cue. */
export function LevelBadge({ level, children }: { level: "high" | "medium" | "low"; children: ReactNode }) {
  const dot = { high: "bg-danger", medium: "bg-amber-500", low: "bg-slate-400" }[level];
  return (
    <span className="inline-flex shrink-0 items-center gap-1.5 rounded border border-border px-2 py-0.5 text-xs font-medium">
      <span className={cn("size-2 rounded-full", dot)} aria-hidden />
      {children}
    </span>
  );
}

export function LabelledText({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <p className="text-xs font-semibold text-primary">{label}</p>
      <div className="text-sm">{children}</div>
    </div>
  );
}

export function Bullets({ items }: { items: string[] }) {
  return (
    <ul className="list-disc space-y-0.5 ps-5">
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}
