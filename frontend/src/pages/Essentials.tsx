import { Plus, Trash2 } from "lucide-react";
import { api } from "../api";
import { itemIcon } from "../food";
import { Item } from "../types";
import { Button, Card, Status, Title, useAction, useFetch } from "../ui";

interface Row { item_id: number; quantity: number }

export default function Essentials() {
  const rows = useFetch<Row[]>("/essentials");
  const items = useFetch<Item[]>("/inventory");
  const action = useAction();
  const list = rows.data ?? [];
  const unit = (id: number) => items.data?.find((i) => i.id === id)?.base_unit;
  const set = (index: number, patch: Partial<Row>) => rows.setData(list.map((r, i) => (i === index ? { ...r, ...patch } : r)));
  const free = items.data?.find((i) => !list.some((r) => r.item_id === i.id));

  return (
    <>
      <Title sub="Things needed every day, whatever is cooking. They are added to each grocery list.">Daily essentials</Title>
      <Status error={rows.error || items.error || action.error} notice={action.notice} loading={rows.loading || items.loading} />
      <Card title="Quantity per day, for the whole household">
        {!list.length && <p className="mb-3 text-sm text-slate-500">Nothing yet. Add items such as yogurt, flour or onions.</p>}
        <div className="space-y-2">
          {list.map((r, index) => (
            <div key={r.item_id} className="flex flex-wrap items-center gap-2">
              <span className="text-2xl">{itemIcon(items.data?.find((i) => i.id === r.item_id)?.name ?? "")}</span>
              <select aria-label="Item" value={r.item_id} onChange={(e) => set(index, { item_id: +e.target.value })}>
                {items.data?.filter((i) => i.id === r.item_id || !list.some((o) => o.item_id === i.id))
                  .map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
              </select>
              <input aria-label="Quantity" className="w-32" type="number" min="0.01" step="any" value={r.quantity || ""} onChange={(e) => set(index, { quantity: +e.target.value })} />
              <span className="w-10 text-sm text-slate-500">{unit(r.item_id)}</span>
              <Button variant="danger" aria-label="Remove" onClick={() => rows.setData(list.filter((_, i) => i !== index))}><Trash2 size={15} /></Button>
            </div>
          ))}
        </div>
        <div className="mt-4 flex gap-2">
          <Button variant="plain" disabled={!free || !rows.data} onClick={() => rows.setData([...list, { item_id: free!.id, quantity: 100 }])}><Plus size={15} />Add item</Button>
          <Button disabled={action.busy || !rows.data || list.some((r) => r.quantity <= 0)}
            onClick={() => action.run(async () => rows.setData(await api<Row[]>("/essentials", "PUT", list)), "Saved")}>Save</Button>
        </div>
        <p className="mt-3 text-xs text-slate-500">New kind of item? Add it on the Inventory page first.</p>
      </Card>
    </>
  );
}
