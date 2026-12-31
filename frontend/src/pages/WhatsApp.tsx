import { Plus, Send, Trash2 } from "lucide-react";
import { FormEvent, useState } from "react";
import { api } from "../api";
import { AppSettings, SettingsData } from "../settings";
import { Button, Card, Field, Status, Table, Title, useAction, useFetch } from "../ui";

interface Message { id: number; direction: string; phone: string; body: string; status: string; error: string; at: string }

/** Meta returns JSON; show just its message. The full text stays in the tooltip. */
const readable = (error: string) => error.includes("131030")
  ? "This number is not on the test number's allowed list. Add it in Meta's API Setup."
  : error.match(/"message":"([^"]+)"/)?.[1] ?? error.slice(0, 160);

function Details({ message: m, onClose }: { message: Message; onClose: () => void }) {
  return (
    // A native modal dialog: Escape closes it and focus stays inside. Clicking the backdrop closes it too.
    <dialog ref={(d) => { if (d && !d.open) d.showModal(); }} onClose={onClose}
      onClick={(e) => e.target === e.currentTarget && onClose()} aria-label="Message details"
      className="m-auto w-[min(32rem,92vw)] rounded-2xl border border-slate-200 bg-surface p-0 text-slate-900 shadow-2xl backdrop:bg-black/50">
      <div className="p-5">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">{m.direction === "in" ? "Received from" : "Sent to"} +{m.phone}</h2>
            <p className="text-xs text-slate-500">{new Date(m.at).toLocaleString()} · {m.status}</p>
          </div>
          <Button variant="plain" onClick={onClose}>Close</Button>
        </div>
        <div className="max-h-[60vh] overflow-y-auto whitespace-pre-wrap rounded-xl bg-slate-100 p-4 text-sm">{m.body}</div>
        {m.error && (
          <div className="mt-3 text-sm text-red-600">
            <p>{readable(m.error)}</p>
            <details className="mt-1 text-xs"><summary className="cursor-pointer">Technical details</summary><p className="mt-1 break-all">{m.error}</p></details>
          </div>
        )}
      </div>
    </dialog>
  );
}

export default function WhatsApp() {
  const { data, setData, error, loading } = useFetch<SettingsData>("/settings");
  const log = useFetch<Message[]>("/whatsapp/messages");
  const action = useAction();
  const [open, setOpen] = useState<Message>();
  const s = data?.settings;
  const set = (patch: Partial<AppSettings>) => setData({ ...data!, settings: { ...s!, ...patch } });
  const persist = async () => {
    const saved = await api<AppSettings>("/settings", "PUT", { ...s!, recipients: s!.recipients.filter((p) => p.trim()) });
    setData({ ...data!, settings: saved });
  };
  const save = (e: FormEvent) => { e.preventDefault(); action.run(persist, "Saved"); };
  const sendNow = () => action.run(async () => {
    const r = await api("/whatsapp/send", "POST");
    await log.reload();
    if (r.failed) throw new Error(`${r.failed} message(s) failed. See the log below.`);
    if (!r.sent) throw new Error("Nothing sent: everyone already received tomorrow's message, or retries are used up.");
  }, "Sent");
  const state = (ok: boolean) => <span className={ok ? "text-green-600" : "text-amber-600"}>{ok ? "connected" : "not set up"}</span>;

  return (
    <>
      <Title sub="When the daily message goes out, and who receives it.">WhatsApp</Title>
      <Status error={error || action.error} notice={action.notice} loading={loading} />
      {s && (
        <form onSubmit={save}>
          <Card title="Schedule">
            <div className="grid gap-4 md:grid-cols-2">
              <label className="flex items-center gap-2 text-sm font-semibold"><input type="checkbox" checked={s.notifications_enabled} onChange={(e) => set({ notifications_enabled: e.target.checked })} />Send the daily message</label>
              <Field label={`Send at (${s.timezone})`}><input type="time" required value={s.notification_time} onChange={(e) => set({ notification_time: e.target.value })} /></Field>
            </div>
            <p className="mt-2 text-xs text-slate-500">Sent once per number per day, within a few minutes of this time (up to 15 on Vercel). Choosing a new, later time sends it again.</p>
          </Card>
          <Card title="Receiver numbers">
            <div className="space-y-2">
              {s.recipients.map((phone, index) => (
                <div key={index} className="flex gap-2">
                  <input aria-label="Phone number" className="w-64" inputMode="tel" placeholder="923001234567" value={phone}
                    onChange={(e) => set({ recipients: s.recipients.map((p, i) => (i === index ? e.target.value : p)) })} />
                  <Button variant="danger" aria-label="Remove number" onClick={() => set({ recipients: s.recipients.filter((_, i) => i !== index) })}><Trash2 size={15} /></Button>
                </div>
              ))}
            </div>
            <Button variant="plain" className="mt-3" onClick={() => set({ recipients: [...s.recipients, ""] })}><Plus size={15} />Add number</Button>
            <p className="mt-2 text-xs text-slate-500">Include the country code. With Meta's test number, also add each one in Meta's API Setup.</p>
          </Card>
          <Card title="Message template">
            <p className="mb-3 text-sm">Sending: {state(data!.integrations.whatsapp_send)} · Replies: {state(data!.integrations.whatsapp_webhook)}</p>
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="Approved template name (blank = plain text)"><input pattern="[a-z0-9_]*" placeholder="daily_mess_menu" title="The template's name in Meta: lowercase letters, numbers and underscores" value={s.template_name} onChange={(e) => set({ template_name: e.target.value })} /></Field>
              <Field label="Language code"><input required value={s.template_language} onChange={(e) => set({ template_language: e.target.value })} /></Field>
            </div>
          </Card>
          <div className="mb-5 flex gap-2">
            <Button type="submit" disabled={action.busy}>Save changes</Button>
            <Button variant="plain" disabled={action.busy} onClick={sendNow}><Send size={15} />Send tomorrow's menu now</Button>
          </div>
        </form>
      )}
      <Card title="Message log" actions={<Button variant="plain" onClick={log.reload}>Refresh</Button>}>
        <Status error={log.error} />
        <Table head={["Time", "Number", "Message", "Status"]}>
          {log.data?.map((m) => (
            <tr key={m.id} className="cursor-pointer" onClick={() => setOpen(m)}>
              <td>{new Date(m.at).toLocaleString()}</td><td>{m.direction === "in" ? "from" : "to"} {m.phone}</td>
              <td className="min-w-72 max-w-md"><button type="button" className="line-clamp-2 text-left hover:text-brand-700">{m.body}</button></td>
              <td>{m.status}{m.error && <div className="max-w-xs text-xs text-red-600" title={m.error}>{readable(m.error)}</div>}</td>
            </tr>
          ))}
        </Table>
      </Card>
      {open && <Details message={open} onClose={() => setOpen(undefined)} />}
    </>
  );
}
