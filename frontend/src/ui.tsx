import { ButtonHTMLAttributes, ReactNode, useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { iconFor } from "./food";

/** GET a resource with loading and error state. */
export function useFetch<T>(path: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const reload = useCallback(async () => {
    try {
      setData(await api<T>(path));
      setError("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [path]);
  useEffect(() => { setLoading(true); setData(undefined); reload(); }, [reload]);
  return { data, setData, error, loading, reload };
}

/** Run a mutation; tracks busy state and reports the outcome. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const run = async (action: () => Promise<unknown>, success = "") => {
    setBusy(true); setError(""); setNotice("");
    try {
      await action();
      setNotice(success);
      return true;
    } catch (e) {
      setError((e as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { busy, error, notice, run };
}

export function Status({ error, notice, loading }: { error?: string; notice?: string; loading?: boolean }) {
  return (
    <>
      {loading && <p className="mb-3 text-sm text-slate-500">Loading…</p>}
      {error && <p role="alert" className="mb-3 rounded border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-sm text-red-600">{error}</p>}
      {notice && <p role="status" className="mb-3 rounded border border-green-500/30 bg-green-500/10 px-4 py-2.5 text-sm text-green-600">{notice}</p>}
    </>
  );
}

const variants = {
  primary: "bg-brand-600 text-white shadow-sm shadow-brand-600/30 hover:brightness-110",
  plain: "border border-slate-200 bg-surface hover:border-brand-500 hover:text-brand-700",
  danger: "border border-slate-200 bg-surface text-red-600 hover:border-red-400",
};

export function Button({ variant = "primary", className = "", ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: keyof typeof variants }) {
  return <button type="button" className={`inline-flex items-center justify-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition active:scale-[.98] ${variants[variant]} ${className}`} {...props} />;
}

export function Card({ title, actions, children, className = "" }:
  { title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`mb-5 rounded-2xl border border-slate-200 bg-surface p-5 shadow-sm ${className}`}>
      {(title || actions) && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">{title}</h2>
          <div className="flex flex-wrap items-center gap-2">{actions}</div>
        </div>
      )}
      {children}
    </section>
  );
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead><tr>{head.map((h, i) => <th key={i}>{h}</th>)}</tr></thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="flex flex-col gap-1.5 text-sm font-semibold text-slate-600">{label}{children}</label>;
}

/** Decorative food photo, or an emoji if there is none; the name is always written beside it. */
export function Photo({ src, className = "h-10 w-10 rounded-xl" }: { src: string; className?: string }) {
  const [failed, setFailed] = useState("");
  const style = `shrink-0 bg-slate-100 object-cover ${className}`;
  if (failed === src)
    return (
      <svg viewBox="0 0 100 100" aria-hidden="true" className={style}>
        <text x="50" y="54" fontSize="58" textAnchor="middle" dominantBaseline="middle">{iconFor(src)}</text>
      </svg>
    );
  return <img src={src} alt="" loading="lazy" decoding="async" onError={() => setFailed(src)} className={style} />;
}

export const Chip = ({ children }: { children: ReactNode }) => (
  <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">{children}</span>
);

export const Title = ({ children, sub }: { children: ReactNode; sub?: string }) => (
  <header className="mb-6">
    <h1 className="text-3xl font-bold tracking-tight">{children}</h1>
    {sub && <p className="mt-1 text-sm text-slate-500">{sub}</p>}
  </header>
);
