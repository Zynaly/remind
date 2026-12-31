import { CheckCircle2, ChevronRight, MessageCircle, SendHorizonal, Trash2, X } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { api } from "./api";
import { dishPhoto, itemPhoto } from "./food";
import { Photo, Status, useAction } from "./ui";

interface FoodCard { kind: "dish" | "item"; name: string; caption: string }
interface Turn { role: "user" | "assistant"; text: string; actions?: string[]; cards?: FoodCard[] }

const SUGGESTIONS = [
  { title: "This week's menu", text: "What is planned for this week?", photo: "thali" },
  { title: "Change a day", text: "Make Thursday vegetables every week", photo: "aloo-gobi" },
  { title: "Add a recipe", text: "Add a recipe for masoor daal", photo: "masoor-daal" },
  { title: "Update the pantry", text: "I have 2 kg onions", photo: "onion" },
];
const load = (): Turn[] => JSON.parse(sessionStorage.getItem("chat") ?? "[]");
const Avatar = () => <Photo src="/photos/thali.webp" className="h-8 w-8 rounded-full" />;

/** Floating chat button and panel. onChange runs after the assistant has changed data. */
export default function ChatWidget({ onChange }: { onChange: () => void }) {
  const [open, setOpen] = useState(false);
  const [turns, setTurns] = useState<Turn[]>(load);
  const [input, setInput] = useState("");
  const action = useAction();
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    sessionStorage.setItem("chat", JSON.stringify(turns.slice(-40)));
    end.current?.scrollIntoView({ block: "nearest" });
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
      const r = await api<{ reply: string; actions: string[]; cards?: FoodCard[] }>("/menu/chat", "POST", { messages });
      setTurns([...next, { role: "assistant", text: r.reply, actions: r.actions, cards: r.cards }]);
      if (r.actions.length) onChange();
    });
    if (!ok) { setTurns(turns); setInput(text); }
  };
  const submit = (e: FormEvent) => { e.preventDefault(); send(input); };

  if (!open) {
    return (
      <button type="button" aria-label="Open chat assistant" onClick={() => setOpen(true)}
        className="fixed bottom-5 right-4 z-30 grid h-14 w-14 place-items-center rounded-full bg-brand-600 text-white shadow-xl shadow-black/25 transition hover:scale-105 sm:right-6">
        <MessageCircle size={26} />
      </button>
    );
  }
  return (
    <section aria-label="Assistant chat" onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
      className="fixed bottom-3 right-3 z-30 flex h-[min(40rem,calc(100dvh-1.5rem))] w-[min(30rem,calc(100vw-1.5rem))] flex-col overflow-hidden rounded-3xl border border-slate-200 bg-surface shadow-2xl sm:bottom-5 sm:right-6">
      <header className="flex items-center gap-3 bg-linear-to-r from-side to-side-2 px-4 py-3 text-white">
        <Photo src="/photos/thali.webp" className="h-10 w-10 rounded-full ring-2 ring-white/30" />
        <div className="leading-tight">
          <h2 className="font-semibold">Mess Assistant</h2>
          <p className="flex items-center gap-1.5 text-xs text-white/60"><span className="h-1.5 w-1.5 rounded-full bg-green-400" />English or Roman Urdu</p>
        </div>
        <button type="button" aria-label="Clear chat" title="Clear chat" disabled={action.busy || !turns.length}
          className="ml-auto rounded-lg p-2 hover:bg-white/10" onClick={() => setTurns([])}><Trash2 size={17} /></button>
        <button type="button" aria-label="Close chat" title="Close" className="rounded-lg p-2 hover:bg-white/10" onClick={() => setOpen(false)}><X size={19} /></button>
      </header>

      <div className="chat-bg flex-1 space-y-4 overflow-y-auto bg-page p-4" aria-live="polite">
        {!turns.length && (
          <div className="space-y-3">
            <div className="flex items-end gap-2">
              <Avatar />
              <p className="rounded-2xl rounded-bl-md bg-surface px-4 py-2.5 text-sm shadow-sm">Assalam o Alaikum! Tell me what to change: menus, dishes or your pantry.</p>
            </div>
            <p className="pl-10 pt-1 text-[11px] font-bold uppercase tracking-widest text-slate-400">Try asking</p>
            <div className="space-y-2 pl-10">
              {SUGGESTIONS.map((q) => (
                <button key={q.text} type="button" onClick={() => send(q.text)}
                  className="group flex w-full items-center gap-3 rounded-2xl border border-slate-200 bg-surface p-2 pr-3 text-left shadow-sm transition hover:border-brand-500 hover:bg-brand-50">
                  <Photo src={`/photos/${q.photo}.webp`} className="h-11 w-11 rounded-xl" />
                  <span className="min-w-0 flex-1 leading-snug">
                    <span className="block text-sm font-semibold">{q.title}</span>
                    <span className="block truncate text-xs text-slate-500">{q.text}</span>
                  </span>
                  <ChevronRight size={16} className="shrink-0 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-brand-600" />
                </button>
              ))}
            </div>
          </div>
        )}
        {turns.map((t, i) => t.role === "user" ? (
          <div key={i} className="flex justify-end">
            <p className="max-w-[80%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-brand-600 px-4 py-2.5 text-sm text-white shadow-sm">{t.text}</p>
          </div>
        ) : (
          <div key={i} className="flex items-end gap-2">
            <Avatar />
            <div className="min-w-0 flex-1 space-y-2">
              {/* Model output: no raw HTML, and no links or images that could point elsewhere. */}
              <div className="chat-md rounded-2xl rounded-bl-md bg-surface px-4 py-2.5 text-sm shadow-sm">
                <Markdown remarkPlugins={[remarkGfm]} disallowedElements={["a", "img"]} unwrapDisallowed
                  components={{ table: ({ node: _, ...props }) => <div className="chat-table"><table {...props} /></div> }}>{t.text}</Markdown>
              </div>
              {!!t.cards?.length && (
                <ul className="flex gap-2 overflow-x-auto pb-1">
                  {t.cards.map((c) => (
                    <li key={c.kind + c.name} className="w-28 shrink-0 overflow-hidden rounded-2xl border border-slate-200 bg-surface shadow-sm">
                      <Photo src={c.kind === "dish" ? dishPhoto(c.name) : itemPhoto(c.name)} className="h-20 w-full" />
                      <p className="truncate px-2 pt-1.5 text-xs font-semibold" title={c.name}>{c.name}</p>
                      <p className="truncate px-2 pb-2 text-[11px] text-slate-500">{c.caption}</p>
                    </li>
                  ))}
                </ul>
              )}
              {!!t.actions?.length && (
                <ul className="space-y-1 rounded-2xl border border-green-500/30 bg-green-500/10 px-3 py-2">
                  {t.actions.map((a, n) => <li key={n} className="flex gap-1.5 text-xs font-medium text-green-600"><CheckCircle2 size={14} className="shrink-0" />{a}</li>)}
                </ul>
              )}
            </div>
          </div>
        ))}
        {action.busy && (
          <div className="flex items-end gap-2" role="status" aria-label="Working on it">
            <Avatar />
            <div className="flex gap-1 rounded-2xl rounded-bl-md bg-surface px-4 py-3.5 shadow-sm">
              {[0, 150, 300].map((delay) => <span key={delay} style={{ animationDelay: `${delay}ms` }} className="h-2 w-2 animate-bounce rounded-full bg-brand-500" />)}
            </div>
          </div>
        )}
        <div ref={end} />
      </div>

      <div className="border-t border-slate-200 p-3">
        <Status error={action.error} />
        <form onSubmit={submit} className="flex gap-2">
          <input autoFocus aria-label="Message" className="min-w-0 flex-1 !rounded-full !px-4" placeholder="Type a message…" maxLength={2000} value={input} onChange={(e) => setInput(e.target.value)} />
          <button type="submit" aria-label="Send" disabled={action.busy || !input.trim()}
            className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand-600 text-white transition hover:brightness-110"><SendHorizonal size={17} /></button>
        </form>
      </div>
    </section>
  );
}
