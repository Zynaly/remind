import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { dishPhoto } from "../food";
import { Menu, Recipe } from "../types";
import { Button, Card, Field, Photo, Status, Table, Title, useAction, useFetch } from "../ui";

export default function History() {
  const history = useFetch<Menu[]>("/menu/history");
  const recipes = useFetch<Recipe[]>("/recipes");
  const action = useAction();
  const [date, setDate] = useState("");
  const [recipeId, setRecipeId] = useState("");

  const change = (body: object, message: string) =>
    action.run(async () => { await api("/menu/generate", "POST", body); await history.reload(); }, message);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    change({ date, recipe_id: recipeId ? +recipeId : null, force: !recipeId }, "Menu saved");
  };
  const cooked = (m: Menu) => confirm(`Mark ${m.dish} as cooked and deduct its ingredients from inventory?`) &&
    action.run(async () => { await api(`/menu/${m.id}/cooked`, "POST"); await history.reload(); }, "Inventory updated");

  return (
    <>
      <Title sub="Everything that has been planned and cooked.">Menu history</Title>
      <Status error={history.error || recipes.error || action.error} notice={action.notice} loading={history.loading} />
      <Card title="Set or change a menu">
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <Field label="Date"><input type="date" required value={date} onChange={(e) => setDate(e.target.value)} /></Field>
          <Field label="Dish">
            <select value={recipeId} onChange={(e) => setRecipeId(e.target.value)}>
              <option value="">Suggest automatically</option>
              {recipes.data?.map((r) => <option key={r.id} value={r.id}>{r.name} ({r.category})</option>)}
            </select>
          </Field>
          <Button type="submit" disabled={action.busy}>Save</Button>
        </form>
      </Card>
      <Card>
        <Table head={["Date", "Dish", "Category", "Chosen by", ""]}>
          {history.data?.map((m) => (
            <tr key={m.id}>
              <td>{m.weekday} {m.date}</td><td className="font-semibold"><Photo src={dishPhoto(m.dish)} className="mr-3 inline-block h-10 w-10 rounded-xl align-middle" />{m.dish}</td><td>{m.category}</td><td>{m.source}</td>
              <td className="space-x-2 whitespace-nowrap text-right">
                <Link className="text-sm font-semibold text-brand-700" to={`/grocery?day=${m.date}`}>Grocery list</Link>
                {m.cooked ? <span className="text-sm text-slate-400">cooked</span> : <>
                  <Button variant="plain" disabled={action.busy} onClick={() => change({ date: m.date, force: true }, "Regenerated")}>Regenerate</Button>
                  <Button variant="plain" disabled={action.busy} onClick={() => cooked(m)}>Cooked</Button>
                </>}
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </>
  );
}
