import { FormEvent, useState } from "react";
import { api, token } from "../api";
import { itemPhoto } from "../food";
import { AppSettings, SettingsData } from "../settings";
import { Item } from "../types";
import { Button, Card, Field, Photo, Status, Title, useAction, useFetch } from "../ui";

const split = (text: string) => text.split(",").map((s) => s.trimStart());
const clean = (list: string[]) => list.map((s) => s.trim()).filter(Boolean);
const VEGETABLES = ["Onion", "Tomato", "Potato", "Cauliflower", "Okra", "Peas", "Carrot", "Green beans", "Green chilli", "Ginger", "Garlic", "Coriander leaves"];
/** Same matching as the server: "Tomatoes" and "tomato" are one food. */
const foodKey = (name: string) => name.trim().toLowerCase().replace(/oes$/, "o").replace(/s$/, "");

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
  const list = (label: string, key: "preferred_dishes") => (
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
              <Field label="Menu instructions"><textarea rows={3} value={s.instructions} onChange={(e) => set({ instructions: e.target.value })} /></Field>
              <Field label="Gemini model (blank = default)"><input placeholder={data!.integrations.gemini_model} value={s.gemini_model} onChange={(e) => set({ gemini_model: e.target.value.trim() })} /></Field>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={s.gemini_enabled} onChange={(e) => set({ gemini_enabled: e.target.checked })} />Use Gemini to choose dishes</label>
            </div>
          </Card>
          <Dislikes value={s.excluded_ingredients} onChange={(excluded_ingredients) => set({ excluded_ingredients })} />
          <Button type="submit" disabled={action.busy} className="mb-5">Save settings</Button>
        </form>
      )}
      {data && <GeminiKey data={data} reload={reload} />}
      {data && <EmailSetup sender={data.integrations.email_sender} reload={reload} />}
      <Account />
    </>
  );
}

function Dislikes({ value, onChange }: { value: string[]; onChange: (foods: string[]) => void }) {
  const items = useFetch<Item[]>("/inventory");
  const [others, setOthers] = useState(false);
  const [custom, setCustom] = useState("");
  const chosen = new Set(value.map(foodKey));
  const names = (items.data ?? []).map((i) => i.name);
  const shown = [...names.filter((n) => others || VEGETABLES.includes(n) || chosen.has(foodKey(n))),
    ...value.filter((v) => !names.some((n) => foodKey(n) === foodKey(v)))];
  const toggle = (name: string) =>
    onChange(chosen.has(foodKey(name)) ? value.filter((v) => foodKey(v) !== foodKey(name)) : [...value, name]);
  const add = () => {
    const typed = custom.trim();
    if (!typed) return;
    // Use the pantry's spelling when it is already there, so recipes match.
    const name = names.find((n) => foodKey(n) === foodKey(typed)) ?? typed[0].toUpperCase() + typed.slice(1);
    if (!chosen.has(foodKey(name))) onChange([...value, name]);
    setCustom("");
  };
  return (
    <Card title="Vegetables we don't like">
      <p className="mb-3 text-sm text-slate-500">Tap the ones you don't eat, then press <b>Save settings</b>. Dishes with them are no longer suggested.</p>
      <Status error={items.error} />
      <div className="mb-3 flex gap-2">
        {/* Enter adds the vegetable; it must not submit the settings form around it. */}
        <input aria-label="Add another vegetable" className="min-w-0 flex-1 sm:max-w-xs" placeholder="Add another, e.g. Brinjal" maxLength={100}
          value={custom} onChange={(e) => setCustom(e.target.value.replace(/,/g, ""))}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }} />
        <Button type="button" disabled={!custom.trim()} onClick={add}>Add</Button>
      </div>
      <div className="grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-6">
        {shown.map((name) => {
          const off = chosen.has(foodKey(name));
          return (
            <button key={name} type="button" aria-pressed={off} onClick={() => toggle(name)}
              className={`overflow-hidden rounded-2xl border-2 text-center transition ${off ? "border-red-500 bg-red-500/10" : "border-slate-200 hover:border-brand-500"}`}>
              <Photo src={itemPhoto(name)} className={`h-20 w-full ${off ? "opacity-50 grayscale" : ""}`} />
              <span className="block truncate px-2 pt-1.5 text-xs font-semibold">{name}</span>
              <span className={`block pb-1.5 text-[11px] font-bold ${off ? "text-red-600" : "text-slate-400"}`}>{off ? "✕ Don't like" : "Fine"}</span>
            </button>
          );
        })}
      </div>
      <button type="button" className="mt-3 text-sm font-semibold text-brand-700" onClick={() => setOthers(!others)}>
        {others ? "Show vegetables only" : "Show other ingredients too"}
      </button>
    </Card>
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

function EmailSetup({ sender, reload }: { sender: string; reload: () => Promise<void> }) {
  const [address, setAddress] = useState("");
  const [password, setPassword] = useState("");
  const action = useAction();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => {
      await api("/integrations/email", "PUT", { sender: address.trim(), app_password: password.trim(), app_url: location.origin });
      setPassword(""); await reload();
    }, "Saved. A test email was sent to that address.");
  };
  return (
    <Card title="Email for login details and password resets">
      <Status error={action.error} notice={action.notice} />
      <p className="mb-3 text-sm text-slate-500">
        {sender ? `Sending from ${sender}. ` : "Not set up. "}
        Use a Gmail address and a Google <a className="font-semibold text-brand-700 underline" href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer">app password</a> (needs 2-Step Verification), not your normal password. Save this on your live site, because emailed links open the site you save it from.
      </p>
      <form onSubmit={submit} className="flex flex-wrap gap-2">
        <input aria-label="Gmail address" type="email" required className="min-w-56 flex-1" placeholder="Gmail address" value={address} onChange={(e) => setAddress(e.target.value)} />
        <input aria-label="Gmail app password" type="password" autoComplete="off" required minLength={16} className="min-w-56 flex-1" placeholder="16-letter app password" value={password} onChange={(e) => setPassword(e.target.value)} />
        <Button type="submit" disabled={action.busy}>{action.busy ? "Checking…" : "Save and test"}</Button>
        {sender && <Button variant="danger" disabled={action.busy}
          onClick={() => confirm("Stop sending emails?") && action.run(async () => { await api("/integrations/email", "DELETE"); await reload(); }, "Removed")}>Remove</Button>}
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
