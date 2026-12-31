import { FormEvent, useState } from "react";
import { api } from "../api";
import { dishIcon } from "../food";
import { Category, Day, Recipe } from "../types";
import { Button, Card, Field, Status, Title, useAction, useFetch } from "../ui";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default function Schedule() {
  const schedule = useFetch<Day[]>("/schedule");
  const categories = useFetch<Category[]>("/categories");
  const recipes = useFetch<Recipe[]>("/recipes");
  const action = useAction();
  const [name, setName] = useState("");

  const edit = (id: number, patch: Partial<Day>) =>
    schedule.setData(schedule.data!.map((d) => (d.id === id ? { ...d, ...patch } : d)));
  const save = (d: Day) => action.run(() => api(`/schedule/${d.id}`, "PUT", d), `${DAYS[d.weekday]} saved`);
  const addCategory = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => { await api("/categories", "POST", { name }); setName(""); await categories.reload(); }, "Category added");
  };

  return (
    <>
      <Title sub="Decide what each day looks like. The assistant follows this plan.">Weekly menu</Title>
      <Status error={schedule.error || categories.error || recipes.error || action.error} notice={action.notice} loading={schedule.loading} />
      <div className="mb-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {schedule.data?.map((d) => (
          <article key={d.id} className="rounded-2xl border border-slate-200 bg-surface p-5 shadow-sm transition hover:border-brand-500">
            <div className="mb-4 flex items-center gap-3">
              <span className="grid h-14 w-14 place-items-center rounded-2xl bg-brand-50 text-3xl">
                {dishIcon(recipes.data?.find((r) => r.id === d.recipe_id)?.name ?? categories.data?.find((c) => c.id === d.category_id)?.name ?? "")}
              </span>
              <h2 className="text-xl font-semibold">{DAYS[d.weekday]}</h2>
            </div>
            <div className="flex flex-col gap-3">
              <Field label="Category">
                <select value={d.category_id} onChange={(e) => edit(d.id, { category_id: +e.target.value, recipe_id: null })}>
                  {categories.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </Field>
              <Field label="Dish">
                <select value={d.recipe_id ?? ""} onChange={(e) => edit(d.id, { recipe_id: e.target.value ? +e.target.value : null })}>
                  <option value="">Suggest automatically</option>
                  {recipes.data?.filter((r) => r.category_id === d.category_id && r.active)
                    .map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                </select>
              </Field>
              <Field label="Meal time"><input type="time" value={d.meal_time} onChange={(e) => edit(d.id, { meal_time: e.target.value })} /></Field>
              <label className="flex items-center gap-2 text-sm text-slate-600">
                <input type="checkbox" checked={d.auto_generate} onChange={(e) => edit(d.id, { auto_generate: e.target.checked })} />Generate automatically
              </label>
              <Button disabled={action.busy} onClick={() => save(d)}>Save</Button>
            </div>
          </article>
        ))}
      </div>
      <Card title="Meal categories">
        <ul className="mb-3 flex flex-wrap gap-2">
          {categories.data?.map((c) => (
            <li key={c.id} className="rounded-full bg-slate-100 px-3 py-1 text-sm">
              {c.name}
              <button className="ml-2 text-red-600" aria-label={`Delete ${c.name}`} onClick={() =>
                confirm(`Delete ${c.name}?`) && action.run(async () => { await api(`/categories/${c.id}`, "DELETE"); await categories.reload(); })}>×</button>
            </li>
          ))}
        </ul>
        <form onSubmit={addCategory} className="flex gap-2">
          <input required placeholder="New category" value={name} onChange={(e) => setName(e.target.value)} />
          <Button type="submit" disabled={action.busy}>Add</Button>
        </form>
      </Card>
    </>
  );
}
