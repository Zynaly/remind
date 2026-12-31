import { Bot, CheckCircle2, MessageCircle, SendHorizonal, Trash2, X } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { api } from "./api";
import { Button, Status, useAction } from "./ui";

interface Turn { role: "user" | "assistant"; text: string; actions?: string[] }

const SUGGESTIONS = [
  "What is planned for this week?",
  "Make Thursday vegetables every week",
  "Add a recipe for masoor daal",
  "I have 2 kg onions and 5 kg flour",
  "Kal aloo gobi bana do",
];
const load = (): Turn[] => JSON.parse(sessionStorage.getItem("chat") ?? "[]");

/** Floating chat button and panel. onChange runs after the assistant has changed data. */
export default function ChatWidget({ onChange }: { onChange: () => void }) {
  const [open, setOpen] = useState(false);
  const [turns, setTurns] = useState<Turn[]>(load);
  const [input, setInput] = useState("");
  const action = useAction();
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    sessionStorage.setItem("chat", JSON.stringify(turns.slice(-40)));
    end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [turns, action.busy, open]);

  const send = async (text: string) => {
    if (!text.trim() || action.busy) return;
    const next: Turn[] = [...turns, { role: "user", text: text.trim() }];
    setTurns(next);
    setInput("");
    const ok = await action.run(async () => {
      // Recent context only, including what was actually changed.
      const messages = next.slice(-12).map((t) => ({
        role: t.role,
        text: (t.actions?.length ? `${t.text}\n[Applied: ${t.actions.join("; ")}]` : t.text).slice(0, 4000),
      }));
      const r = await api<{ reply: string; actions: string[] }>("/menu/chat", "POST", { messages });
      setTurns([...next, { role: "assistant", text: r.reply, actions: r.actions }]);
      if (r.actions.length) onChange();
    });
    if (!ok) { setTurns(turns); setInput(text); }
  };
  const submit = (e: FormEvent) => { e.preventDefault(); send(input); };

  return (
    <>
      {open && (
        <section aria-label="Assistant chat" onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
          className="fixed bottom-24 right-3 z-30 flex h-[min(36rem,calc(100dvh-8rem))] w-[min(24rem,calc(100vw-1.5rem))] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-surface shadow-2xl sm:right-6">
          <header className="flex items-center gap-3 bg-linear-to-r from-side to-side-2 px-4 py-3 text-white">
            <Bot size={22} />
            <div className="leading-tight">
              <h2 className="font-semibold">Mess Assistant</h2>
              <p className="text-xs text-white/60">English or Roman Urdu</p>
            </div>
            <button type="button" aria-label="Close chat" className="ml-auto rounded-lg p-1 hover:bg-white/10" onClick={() => setOpen(false)}><X size={18} /></button>
          </header>
        <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
          {!turns.length && (
            <div className="grid h-full place-content-center gap-4 text-center">
              <Bot size={40} className="mx-auto text-brand-600" />
              <p className="text-sm text-slate-500">Ask me to plan menus, add dishes or update your pantry.</p>
              <div className="flex max-w-lg flex-wrap justify-center gap-2">
                {SUGGESTIONS.map((s) => <Button key={s} variant="plain" onClick={() => send(s)}>{s}</Button>)}
              </div>
            </div>
          )}
          {turns.map((t, i) => (
            <div key={i} className={`flex ${t.role === "user" ? "justify-end" : "justify-start"}`}>
              <div className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-sm ${t.role === "user" ? "bg-brand-600 text-white" : "bg-slate-100"}`}>
                {t.text}
                {!!t.actions?.length && (
                  <ul className="mt-2 space-y-1 border-t border-slate-200 pt-2">
                    {t.actions.map((a, n) => <li key={n} className="flex gap-1.5 text-xs font-semibold text-green-600"><CheckCircle2 size={14} className="shrink-0" />{a}</li>)}
                  </ul>
                )}
              </div>
            </div>
          ))}
          {action.busy && <p className="text-sm text-slate-500">Working on it…</p>}
          <div ref={end} />
        </div>
        <div className="border-t border-slate-200 p-3">
          <Status error={action.error} />
          <form onSubmit={submit} className="flex gap-2">
            <input aria-label="Message" autoFocus className="min-w-0 flex-1" placeholder="Type a message…" maxLength={2000} value={input} onChange={(e) => setInput(e.target.value)} />
            <Button type="submit" aria-label="Send" disabled={action.busy || !input.trim()}><SendHorizonal size={16} /></Button>
            <Button variant="plain" aria-label="Clear chat" disabled={action.busy || !turns.length} onClick={() => setTurns([])}><Trash2 size={16} /></Button>
          </form>
        </div>
        </section>
      )}
      <button type="button" aria-label={open ? "Close chat" : "Open chat assistant"} aria-expanded={open} onClick={() => setOpen(!open)}
        className="fixed bottom-5 right-4 z-30 grid h-14 w-14 place-items-center rounded-full bg-brand-600 text-white shadow-xl shadow-black/25 transition hover:scale-105 sm:right-6">
        {open ? <X size={24} /> : <MessageCircle size={26} />}
      </button>
    </>
  );
}
