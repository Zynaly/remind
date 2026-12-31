import { Trash2 } from "lucide-react";
import { useState } from "react";
import { api } from "../api";
import { itemPhoto } from "../food";
import { fmt, Item } from "../types";
import { Button, Card, Photo, Status, Title, useAction, useFetch } from "../ui";

interface Pack {
  item_id: number; name: string; unit: string; pack_size: number; packs: number; lasts_days: number;
  short: boolean; refilled_on: string | null; days_left: number | null;
}

// Most important first; anything not named here goes under "Other".
const GROUPS: [string, string[]][] = [
  ["Kitchen essentials", ["Cooking oil", "Wheat flour", "Basmati rice", "Salt"]],
  ["Vegetables that keep", ["Onion", "Potato", "Garlic", "Ginger"]],
  ["Spices", ["Red chilli powder", "Turmeric", "Cumin", "Garam masala", "Black pepper"]],
  ["Daals and beans", ["Chana daal", "Moong daal", "Lobia", "Kala chana"]],
];

export default function StockUp() {
  const { data, error, loading, reload } = useFetch<Pack[]>("/inventory/packs");
  const items = useFetch<Item[]>("/inventory");
  const action = useAction();
  const [adding, setAdding] = useState("");

  const save = (id: number, pack: Partial<Pack>, message: string) => action.run(async () => {
    await api(`/inventory/${id}/pack`, "PUT", pack);
    await reload();
  }, message);
  const add = () => {
    const item = items.data?.find((i) => i.id === +adding);
    if (item) save(item.id, { pack_size: item.base_unit === "pcs" ? 12 : 1000, packs: 1, lasts_days: 0 }, "Added")
      .then(() => setAdding(""));
  };
  const named = GROUPS.flatMap(([, names]) => names);
  const groups = [
    ...GROUPS.map(([title, names]) => [title, names.flatMap((n) => data?.filter((p) => p.name === n) ?? [])] as const),
    ["Other", data?.filter((p) => !named.includes(p.name)) ?? []] as const,
  ].filter(([, packs]) => packs.length);
  const finished = groups.flatMap(([, packs]) => packs).filter((p) => p.short);
  const others = items.data?.filter((i) => !data?.some((p) => p.item_id === i.id)) ?? [];

  return (
    <>
      <Title sub="Things that keep: oil, salt, flour, spices. They are listed only when you mark them finished.">Stock-up items</Title>
      <Status error={error || items.error || action.error} notice={action.notice} loading={loading} />
      {data && (
        <div className={`mb-5 rounded-2xl border p-4 ${finished.length ? "border-red-500/40 bg-red-500/10" : "border-green-500/30 bg-green-500/10"}`}>
          <p className={`text-sm font-bold ${finished.length ? "text-red-600" : "text-green-600"}`}>
            {finished.length ? `${finished.length} to buy, going in the next WhatsApp message` : "Everything is available"}
          </p>
          <p className="mt-1 text-sm text-slate-600">
            {finished.length
              ? finished.map((p) => `${p.name} ${fmt(p.pack_size * p.packs, p.unit)}`).join(" · ")
              : "When something runs out, press its “Mark finished” button. It resets by itself after the message is sent."}
          </p>
        </div>
      )}
      {groups.map(([title, packs]) => (
        <section key={title} className="mb-6">
          <h2 className="mb-3 text-lg font-bold">{title}</h2>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {packs.map((p) => <PackCard key={p.item_id} pack={p} busy={action.busy} onSave={save}
              onRemove={() => confirm(`Stop treating ${p.name} as a stock-up item? Recipes will count it by weight again.`) &&
                action.run(async () => { await api(`/inventory/${p.item_id}/pack`, "DELETE"); await reload(); }, "Removed")} />)}
          </div>
        </section>
      ))}
      <div className="mt-5">
        <Card title="Add another item">
          <div className="flex flex-wrap gap-2">
            <select aria-label="Item" value={adding} onChange={(e) => setAdding(e.target.value)}>
              <option value="">Choose from the pantry…</option>
              {others.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
            </select>
            <Button disabled={!adding || action.busy} onClick={add}>Add</Button>
          </div>
        </Card>
      </div>
    </>
  );
}

function PackCard({ pack, busy, onSave, onRemove }: {
  pack: Pack; busy: boolean; onSave: (id: number, pack: Partial<Pack>, message: string) => void; onRemove: () => void;
}) {
  // Grams and millilitres are edited as kg and litres.
  const factor = pack.unit === "pcs" ? 1 : 1000;
  const unit = pack.unit === "g" ? "kg" : pack.unit === "ml" ? "litre" : "pcs";
  const [size, setSize] = useState(String(pack.pack_size / factor));
  const [packs, setPacks] = useState(String(pack.packs));
  const [days, setDays] = useState(String(pack.lasts_days || ""));
  const typed = { pack_size: +size * factor, packs: +packs, lasts_days: +days || 0 };
  const changed = typed.pack_size !== pack.pack_size || typed.packs !== pack.packs || typed.lasts_days !== pack.lasts_days;
  const valid = typed.pack_size > 0 && Number.isInteger(typed.packs) && typed.packs >= 1 && Number.isInteger(typed.lasts_days);

  // One setting per row, so the boxes line up however long the labels are.
  const row = (label: string, value: string, change: (v: string) => void, suffix: string, min: number, max?: number) => (
    <label className="flex items-center justify-between gap-3 py-1.5 text-sm text-slate-600">
      {label}
      <span className="flex items-center gap-2">
        <input type="number" min={min} max={max} step="any" className="!w-20 !py-1.5 text-right" value={value} onChange={(e) => change(e.target.value)} />
        <span className="w-9 text-xs text-slate-400">{suffix}</span>
      </span>
    </label>
  );
  const low = !pack.short && pack.days_left !== null && pack.days_left <= 0;

  return (
    <div className={`flex flex-col rounded-2xl border bg-surface p-4 shadow-sm ${pack.short ? "border-red-500 ring-2 ring-red-500/20" : "border-slate-200"}`}>
      <div className="flex items-center gap-3">
        <Photo src={itemPhoto(pack.name)} className="h-14 w-14 rounded-full" />
        <div className="min-w-0 flex-1">
          <h3 className="font-bold leading-tight">{pack.name}</h3>
          <span className={`mt-0.5 inline-block rounded-full px-2 py-0.5 text-xs font-semibold ${pack.short
            ? "bg-red-500/10 text-red-600" : low ? "bg-amber-500/15 text-amber-600" : "bg-green-500/10 text-green-600"}`}>
            {pack.short ? "Finished" : low ? "Probably running out" : pack.days_left !== null ? `About ${pack.days_left} days left` : "Available"}
          </span>
        </div>
        <button type="button" aria-label={`Remove ${pack.name}`} title="Remove from stock-up" onClick={onRemove}
          className="self-start rounded-lg p-1.5 text-slate-300 hover:bg-red-500/10 hover:text-red-600"><Trash2 size={15} /></button>
      </div>
      <div className="my-3 border-y border-slate-100 py-1.5">
        {row("One pack is", size, setSize, unit, 0.01)}
        {row("Packs to buy", packs, setPacks, "", 1, 100)}
        {row("Lasts", days, setDays, "days", 0, 365)}
      </div>
      <div className="mt-auto flex gap-2">
        <Button variant={pack.short ? "plain" : "danger"} className="flex-1" disabled={busy || !valid}
          onClick={() => onSave(pack.item_id, { ...typed, short: !pack.short }, `${pack.name} marked ${pack.short ? "available" : "finished"}`)}>
          {pack.short ? "Undo, still available" : "Mark finished"}
        </Button>
        {changed && <Button disabled={busy || !valid} onClick={() => onSave(pack.item_id, { ...typed, short: pack.short }, "Saved")}>Save</Button>}
      </div>
    </div>
  );
}
