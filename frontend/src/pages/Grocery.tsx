import { FormEvent, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { dishPhoto, itemPhoto } from "../food";
import { fmt, Item, Shopping } from "../types";
import { Button, Card, Photo, Status, Table, Title, useAction, useFetch } from "../ui";

export default function Grocery() {
  const [params, setParams] = useSearchParams();
  const day = params.get("day") ?? "";
  const list = useFetch<Shopping | null>(day ? `/grocery-list?day=${day}` : "/grocery-list");
  const items = useFetch<Item[]>("/inventory");
  const action = useAction();
  const [itemId, setItemId] = useState("");
  const [quantity, setQuantity] = useState("");
  const data = list.data;

  const post = (path: string, body: object, message: string) =>
    action.run(async () => list.setData(await api<Shopping>(`/grocery-list/${data!.menu_id}/${path}`, "POST", body)), message);
  const add = (e: FormEvent) => {
    e.preventDefault();
    post("add", { item_id: +itemId, quantity: +quantity }, "Added").then((ok) => ok && setQuantity(""));
  };

  return (
    <>
      <Title sub="Only what you are missing.">Grocery list</Title>
      <Status error={list.error || items.error || action.error} notice={action.notice} loading={list.loading} />
      <label className="mb-3 flex items-center gap-2 text-sm">Menu date
        <input type="date" value={day || data?.menu_date || ""} onChange={(e) => setParams(e.target.value ? { day: e.target.value } : {})} />
      </label>
      {data === null && <Card>No menu for this date yet. Generate one from the dashboard or history page.</Card>}
      {data && (
        <Card title={<span className="flex items-center gap-3"><Photo src={dishPhoto(data.dish)} className="h-14 w-14 rounded-2xl" />{data.dish} · {data.menu_date}</span>} actions={
          <Button disabled={action.busy || !data.lines.some((l) => l.to_buy > 0)}
            onClick={() => post("purchase", {}, "Inventory updated")}>Mark all purchased</Button>}>
          {data.cooked && <p className="mb-2 text-sm text-slate-500">This meal has been cooked; the list is closed.</p>}
          <Table head={["Item", "Required", "Available", "To buy", "Est. PKR", ""]}>
            {data.lines.map((l) => (
              <tr key={l.item_id} className={l.removed ? "text-slate-400 line-through" : ""}>
                <td className="font-semibold"><Photo src={itemPhoto(l.name)} className="mr-3 inline-block h-10 w-10 rounded-xl align-middle" />{l.name}</td>
                <td>{fmt(l.required, l.unit)}</td>
                <td>{fmt(l.available, l.unit)}</td>
                <td className="font-semibold">{l.to_buy > 0 ? fmt(l.to_buy, l.unit) : l.purchased ? "✓ bought" : "—"}</td>
                <td>{l.to_buy > 0 ? l.estimated_cost ?? "no price" : ""}</td>
                <td className="space-x-2 whitespace-nowrap text-right">
                  {l.to_buy > 0 && <Button variant="plain" disabled={action.busy} onClick={() => post("purchase", { item_ids: [l.item_id] }, `${l.name} purchased`)}>Bought</Button>}
                  {!data.cooked && <Button variant={l.removed ? "plain" : "danger"} disabled={action.busy}
                    onClick={() => post("remove", { item_id: l.item_id, removed: !l.removed }, "List updated")}>{l.removed ? "Restore" : "Remove"}</Button>}
                </td>
              </tr>
            ))}
          </Table>
          <p className="mt-3 font-semibold">Estimated total: PKR {data.estimated_total.toLocaleString()}</p>
          {data.unpriced.length > 0 && <p className="text-sm text-amber-700">Not priced: {data.unpriced.join(", ")}</p>}
          {!data.cooked && (
            <form onSubmit={add} className="mt-4 flex flex-wrap gap-2">
              <select required value={itemId} onChange={(e) => setItemId(e.target.value)}>
                <option value="">Add an item…</option>
                {items.data?.map((i) => <option key={i.id} value={i.id}>{i.name} ({i.base_unit})</option>)}
              </select>
              <input type="number" step="any" min="0.01" required placeholder="Quantity" value={quantity} onChange={(e) => setQuantity(e.target.value)} />
              <Button type="submit" disabled={action.busy}>Add</Button>
            </form>
          )}
        </Card>
      )}
    </>
  );
}
