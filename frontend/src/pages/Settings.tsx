import { FormEvent, useState } from "react";
import { api, token } from "../api";
import { AppSettings, SettingsData } from "../settings";
import { Button, Card, Field, Status, Title, useAction, useFetch } from "../ui";

const split = (text: string) => text.split(",").map((s) => s.trimStart());
const clean = (list: string[]) => list.map((s) => s.trim()).filter(Boolean);

export default function Settings() {
  const { data, setData, error, loading, reload } = useFetch<SettingsData>("/settings");
  const action = useAction();
  const s = data?.settings;
  const set = (patch: Partial<AppSettings>) => setData({ ...data!, settings: { ...s!, ...patch } });
  const save = (e: FormEvent) => {
    e.preventDefault();
    action.run(() => api("/settings", "PUT", {
      ...s!, preferred_dishes: clean(s!.preferred_dishes), excluded_ingredients: clean(s!.excluded_ingredients),
    }), "Settings saved");
  };
  const list = (label: string, key: "preferred_dishes" | "excluded_ingredients") => (
    <Field label={label}><input value={s![key].join(",")} onChange={(e) => set({ [key]: split(e.target.value) })} /></Field>
  );

  return (
    <>
      <Title sub="Household rules, AI key and your sign-in.">Settings</Title>
      <Status error={error || action.error} notice={action.notice} loading={loading} />
      {s && (
        <form onSubmit={save}>
          <Card title="Household and menu rules">
            <div className="grid gap-4 md:grid-cols-2">
              <Field label="Household size"><input type="number" min={1} max={100} required value={s.household_size} onChange={(e) => set({ household_size: +e.target.value })} /></Field>
              <Field label="Daily budget in PKR (0 = none)"><input type="number" min={0} value={s.daily_budget_pkr} onChange={(e) => set({ daily_budget_pkr: +e.target.value })} /></Field>
              <Field label="Timezone"><input required value={s.timezone} onChange={(e) => set({ timezone: e.target.value })} /></Field>
              {list("Preferred dishes (comma separated)", "preferred_dishes")}
              {list("Excluded ingredients (comma separated, exact item names)", "excluded_ingredients")}
              <Field label="Menu instructions"><textarea rows={3} value={s.instructions} onChange={(e) => set({ instructions: e.target.value })} /></Field>
              <Field label="Gemini model (blank = default)"><input placeholder={data!.integrations.gemini_model} value={s.gemini_model} onChange={(e) => set({ gemini_model: e.target.value.trim() })} /></Field>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={s.gemini_enabled} onChange={(e) => set({ gemini_enabled: e.target.checked })} />Use Gemini to choose dishes</label>
            </div>
          </Card>
          <Button type="submit" disabled={action.busy} className="mb-5">Save settings</Button>
        </form>
      )}
      {data && <GeminiKey data={data} reload={reload} />}
      <Account />
    </>
  );
}

function GeminiKey({ data, reload }: { data: SettingsData; reload: () => Promise<void> }) {
  const [key, setKey] = useState("");
  const action = useAction();
  const i = data.integrations;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => { await api("/integrations/gemini", "PUT", { api_key: key.trim() }); setKey(""); await reload(); }, "Key checked and saved");
  };
  return (
    <Card title="Gemini API key">
      <Status error={action.error} notice={action.notice} />
      <p className="mb-3 text-sm text-slate-500">
        {i.gemini ? `Key ending ••••${i.gemini_key_hint} (${i.gemini_source === "dashboard" ? "saved here, encrypted" : "from the server environment"})` : "No key set"}
      </p>
      <form onSubmit={submit} className="flex flex-wrap gap-2">
        <input aria-label="New Gemini API key" type="password" autoComplete="off" required minLength={20} className="min-w-64 flex-1" placeholder="Paste a new key" value={key} onChange={(e) => setKey(e.target.value)} />
        <Button type="submit" disabled={action.busy}>Update key</Button>
        {i.gemini_source === "dashboard" && <Button variant="danger" disabled={action.busy}
          onClick={() => confirm("Remove the saved key?") && action.run(async () => { await api("/integrations/gemini", "DELETE"); await reload(); }, "Removed")}>Remove</Button>}
      </form>
    </Card>
  );
}

function Account() {
  const me = useFetch<{ email: string }>("/account");
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const action = useAction();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => {
      const r = await api("/account", "PUT", { current_password: current, email: me.data!.email, new_password: next });
      token.set(r.token); setCurrent(""); setNext("");
    }, "Account updated");
  };
  return (
    <Card title="Admin sign-in">
      <Status error={me.error || action.error} notice={action.notice} />
      {me.data && (
        <form onSubmit={submit} className="grid gap-4 md:grid-cols-3">
          <Field label="Email"><input type="email" required autoComplete="username" value={me.data.email} onChange={(e) => me.setData({ email: e.target.value })} /></Field>
          <Field label="Current password"><input type="password" required autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} /></Field>
          <Field label="New password (optional, 8+)"><input type="password" minLength={8} autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} /></Field>
          <div><Button type="submit" disabled={action.busy}>Update sign-in</Button></div>
        </form>
      )}
    </Card>
  );
}
