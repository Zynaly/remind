import { FormEvent, useState } from "react";
import { api } from "../api";
import { itemIcon } from "../food";
import { fmt, Item } from "../types";
import { Button, Card, Field, Status, Table, Title, useAction, useFetch } from "../ui";

type Draft = Omit<Item, "id" | "low"> & { id?: number };
const EMPTY: Draft = { name: "", base_unit: "g", quantity: 0, low_stock_threshold: 0, purchased_on: null, price_pkr: null, price_quantity: 1000 };

export default function Inventory() {
  const { data, error, loading, reload } = useFetch<Item[]>("/inventory");
  const action = useAction();
  const [draft, setDraft] = useState<Draft>();
  const [search, setSearch] = useState("");

  const num = (key: "quantity" | "low_stock_threshold" | "price_pkr" | "price_quantity", label: string) => (
    <Field label={label}>
      <input type="number" step="any" min="0" value={draft![key] ?? ""} onChange={(e) =>
        setDraft({ ...draft!, [key]: e.target.value === "" ? (key.startsWith("price") ? null : 0) : +e.target.value })} />
    </Field>
  );
  const save = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => {
      await api(draft!.id ? `/inventory/${draft!.id}` : "/inventory", draft!.id ? "PUT" : "POST", draft);
      setDraft(undefined);
      await reload();
    }, "Item saved");
  };
  const remove = (i: Item) => confirm(`Delete ${i.name}?`) &&
    action.run(async () => { await api(`/inventory/${i.id}`, "DELETE"); await reload(); }, "Item deleted");

  return (
    <>
      <Title sub="What is in your kitchen, and roughly what it costs.">Pantry</Title>
      <Status error={error || action.error} notice={action.notice} loading={loading} />
      {draft && (
        <Card title={draft.id ? `Edit ${draft.name}` : "New item"}>
          <form onSubmit={save} className="grid gap-3 md:grid-cols-4">
            <Field label="Name"><input required value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></Field>
            <Field label="Measured in">
              <select value={draft.base_unit} onChange={(e) => setDraft({ ...draft, base_unit: e.target.value as Draft["base_unit"] })}>
                <option value="g">grams</option><option value="ml">millilitres</option><option value="pcs">pieces</option>
              </select>
            </Field>
            {num("quantity", `Available (${draft.base_unit})`)}
            {num("low_stock_threshold", `Low-stock level (${draft.base_unit})`)}
            <Field label="Purchased on"><input type="date" value={draft.purchased_on ?? ""} onChange={(e) => setDraft({ ...draft, purchased_on: e.target.value || null })} /></Field>
            {num("price_pkr", "Estimated price (PKR)")}
            {num("price_quantity", `…per how many ${draft.base_unit}`)}
            <div className="flex items-end gap-2">
              <Button type="submit" disabled={action.busy}>Save</Button>
              <Button variant="plain" onClick={() => setDraft(undefined)}>Cancel</Button>
            </div>
          </form>
        </Card>
      )}
      <Card actions={<>
        <input placeholder="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
        <Button onClick={() => setDraft({ ...EMPTY })}>Add item</Button>
      </>} title="Stock">
        <p className="mb-2 text-xs text-slate-500">Prices are manual estimates, not live market rates.</p>
        <Table head={["Item", "Available", "Estimated price", "Purchased", ""]}>
          {data?.filter((i) => i.name.toLowerCase().includes(search.toLowerCase())).map((i) => (
            <tr key={i.id}>
              <td className="font-semibold"><span className="mr-3 inline-grid h-9 w-9 place-items-center rounded-xl bg-slate-100 text-lg">{itemIcon(i.name)}</span>{i.name}{i.low && <span className="ml-2 rounded bg-amber-500/15 px-2 py-0.5 text-xs text-amber-600">low</span>}</td>
              <td>{fmt(i.quantity, i.base_unit)}</td>
              <td>{i.price_pkr != null && i.price_quantity ? `PKR ${i.price_pkr} / ${fmt(i.price_quantity, i.base_unit)}` : "—"}</td>
              <td>{i.purchased_on ?? "—"}</td>
              <td className="space-x-2 whitespace-nowrap text-right">
                <Button variant="plain" onClick={() => { setDraft({ ...i }); scrollTo(0, 0); }}>Edit</Button>
                <Button variant="danger" disabled={action.busy} onClick={() => remove(i)}>Delete</Button>
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </>
  );
}
