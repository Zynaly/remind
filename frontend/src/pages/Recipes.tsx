import { FormEvent, useState } from "react";
import { api } from "../api";
import { dishPhoto, itemPhoto } from "../food";
import { Category, Item, Recipe } from "../types";
import { Button, Card, Chip, Field, Photo, Status, Title, useAction, useFetch } from "../ui";

const UNITS = { g: ["g", "kg"], ml: ["ml", "l", "tsp", "tbsp", "cup"], pcs: ["pcs", "dozen"] };
type Draft = Pick<Recipe, "name" | "category_id" | "servings" | "instructions" | "active" | "ingredients"> & { id?: number };

export default function Recipes() {
  const recipes = useFetch<Recipe[]>("/recipes");
  const categories = useFetch<Category[]>("/categories");
  const items = useFetch<Item[]>("/inventory");
  const action = useAction();
  const [draft, setDraft] = useState<Draft>();
  const [filter, setFilter] = useState(0);

  const item = (id: number) => items.data?.find((i) => i.id === id);
  const addRow = () => {
    const free = items.data?.find((i) => !draft!.ingredients.some((g) => g.item_id === i.id));
    if (free) setDraft({ ...draft!, ingredients: [...draft!.ingredients, { item_id: free.id, quantity: 100, unit: free.base_unit }] });
  };
  const setRow = (index: number, patch: object) =>
    setDraft({ ...draft!, ingredients: draft!.ingredients.map((g, i) => (i === index ? { ...g, ...patch } : g)) });
  const save = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => {
      await api(draft!.id ? `/recipes/${draft!.id}` : "/recipes", draft!.id ? "PUT" : "POST", draft);
      setDraft(undefined);
      await recipes.reload();
    }, "Recipe saved");
  };
  const remove = (r: Recipe) => confirm(`Delete ${r.name}?`) &&
    action.run(async () => { await api(`/recipes/${r.id}`, "DELETE"); await recipes.reload(); }, "Recipe deleted");

  return (
    <>
      <Title sub="Your dish book. Quantities are scaled to your household.">Recipes</Title>
      <Status error={recipes.error || categories.error || items.error || action.error} notice={action.notice} loading={recipes.loading} />
      {draft ? (
        <Card title={draft.id ? "Edit recipe" : "New recipe"}>
          <form onSubmit={save} className="space-y-3">
            <div className="grid gap-3 md:grid-cols-3">
              <Field label="Dish name"><input required value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></Field>
              <Field label="Category">
                <select value={draft.category_id} onChange={(e) => setDraft({ ...draft, category_id: +e.target.value })}>
                  {categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </Field>
              <Field label="Quantities below serve (people)">
                <input type="number" min={1} max={100} required value={draft.servings} onChange={(e) => setDraft({ ...draft, servings: +e.target.value })} />
              </Field>
            </div>
            {draft.ingredients.map((g, index) => (
              <div key={index} className="flex flex-wrap gap-2">
                <select aria-label="Ingredient" value={g.item_id} onChange={(e) => setRow(index, { item_id: +e.target.value, unit: item(+e.target.value)!.base_unit })}>
                  {items.data?.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                </select>
                <input aria-label="Quantity" className="w-28" type="number" step="any" min="0.01" required value={g.quantity || ""} onChange={(e) => setRow(index, { quantity: +e.target.value })} />
                <select aria-label="Unit" value={g.unit} onChange={(e) => setRow(index, { unit: e.target.value })}>
                  {UNITS[item(g.item_id)?.base_unit ?? "g"].map((u) => <option key={u}>{u}</option>)}
                </select>
                <Button variant="danger" onClick={() => setDraft({ ...draft, ingredients: draft.ingredients.filter((_, i) => i !== index) })}>Remove</Button>
              </div>
            ))}
            <Button variant="plain" onClick={addRow}>Add ingredient</Button>
            <Field label="Instructions (optional)"><textarea rows={3} value={draft.instructions} onChange={(e) => setDraft({ ...draft, instructions: e.target.value })} /></Field>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={draft.active} onChange={(e) => setDraft({ ...draft, active: e.target.checked })} />Can be suggested</label>
            <div className="flex gap-2">
              <Button type="submit" disabled={action.busy || !draft.ingredients.length}>Save</Button>
              <Button variant="plain" onClick={() => setDraft(undefined)}>Cancel</Button>
            </div>
          </form>
        </Card>
      ) : (
        <Button className="mb-4" disabled={!categories.data?.length} onClick={() => setDraft({
          name: "", category_id: categories.data![0].id, servings: 4, instructions: "", active: true, ingredients: [],
        })}>New recipe</Button>
      )}
      <div className="mb-4 flex flex-wrap gap-2">
        {[{ id: 0, name: "All" }, ...(categories.data ?? [])].map((c) => (
          <button key={c.id} type="button" aria-pressed={filter === c.id} onClick={() => setFilter(c.id)}
            className={`rounded-full border px-3.5 py-1.5 text-sm font-medium transition ${filter === c.id ? "border-brand-600 bg-brand-600 text-white" : "border-slate-200 bg-surface text-slate-600"}`}>{c.name}</button>
        ))}
      </div>
      <div className="grid gap-x-5 md:grid-cols-2">
        {recipes.data?.filter((r) => !filter || r.category_id === filter).map((r) => (
          <Card key={r.id} title={<span className="flex items-center gap-3"><Photo src={dishPhoto(r.name)} className="h-16 w-16 rounded-2xl" />{r.name}{!r.active && <span className="ml-2 text-xs text-slate-400">inactive</span>}</span>}
            actions={<>
              <Button variant="plain" onClick={() => { setDraft({ ...r }); scrollTo(0, 0); }}>Edit</Button>
              <Button variant="danger" disabled={action.busy} onClick={() => remove(r)}>Delete</Button>
            </>}>
            <p className="mb-2 text-sm text-slate-500">{r.category} · scaled for {r.household_size} people</p>
            <div className="flex flex-wrap gap-1.5">{r.ingredients.map((g) => <Chip key={g.item_id}><Photo src={itemPhoto(g.name!)} className="-ml-1.5 h-6 w-6 rounded-full" />{g.name} · {g.scaled}</Chip>)}</div>
          </Card>
        ))}
      </div>
    </>
  );
}
