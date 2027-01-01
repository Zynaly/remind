import { Check } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import { api } from "../api";
import { dishPhoto } from "../food";
import { Menu } from "../types";
import { Button, Card, Photo, Status, Title, useAction, useFetch } from "../ui";

interface Option { id: number; name: string; category: string; scheduled: boolean; disliked: string[]; suggested_by: string | null }
interface Result { recipe_id: number; votes: number; voters: string[] }
interface Data {
  name: string; date: string; today: string; closed: boolean; is_admin: boolean; not_voted: string[]; people: number;
  my_vote: number | null; set_dish: number | null; menu: Menu | null; options: Option[]; results: Result[];
  week: { date: string; dish: string | null; category: string }[];
}

const format = (date: string, options: Intl.DateTimeFormatOptions) =>
  new Date(`${date}T00:00:00Z`).toLocaleDateString("en-GB", { ...options, timeZone: "UTC" });

export default function Vote() {
  const { data, setData, error, loading, reload } = useFetch<Data>("/vote");
  const action = useAction();
  useEffect(() => {
    const timer = setInterval(reload, 30_000); // others may be voting
    return () => clearInterval(timer);
  }, [reload]);

  const choose = (id: number) => action.run(async () => {
    setData(await api<Data>("/vote", data!.my_vote === id ? "DELETE" : "PUT", data!.my_vote === id ? undefined : { recipe_id: id }));
  });
  const [custom, setCustom] = useState("");
  const suggest = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => { setData(await api<Data>("/vote/custom", "PUT", { name: custom.trim() })); setCustom(""); }, "Your vote is in");
  };
  const set = data?.options.find((o) => o.id === data.set_dish);
  const voted = data?.results.reduce((n, r) => n + r.votes, 0) ?? 0;

  return (
    <>
      <Title sub="Pick what you want to eat. Not voting is fine too.">Vote for tomorrow</Title>
      <Status error={error || action.error} notice={action.notice} loading={loading && !data} />
      {data && (
        <>
          <section className="mb-5 flex items-center gap-4 rounded-2xl bg-linear-to-br from-side to-side-2 p-5 text-white shadow-lg">
            <Photo src={dishPhoto(data.menu?.dish ?? "")} className="h-24 w-24 rounded-full ring-4 ring-white/10" />
            <div className="min-w-0">
              <p className="text-xs font-bold uppercase tracking-widest text-white/50">{format(data.date, { weekday: "long", day: "numeric", month: "short" })}</p>
              <h2 className="text-2xl font-bold">{data.menu?.dish ?? "Not planned yet"}</h2>
              <p className="text-sm text-white/65">
                {set && data.menu && set.name !== data.menu.dish ? `Votes changed it from ${set.name}` : "The planned dish"} · {voted} of {data.people} voted
              </p>
              <p className="text-sm text-white/65">{data.closed ? "Voting closed at 4 pm. It opens again at 12 am." : "Voting is open from 12 am to 4 pm."}</p>
            </div>
          </section>
          {data.is_admin && (
            <Card title="Votes so far">
              {data.results.length === 0 && <p className="text-sm text-slate-500">Nobody has voted yet.</p>}
              <ul className="space-y-2">
                {data.results.map((r) => {
                  const name = data.options.find((o) => o.id === r.recipe_id)?.name ?? "";
                  return (
                    <li key={r.recipe_id} className="flex flex-wrap items-center gap-2 text-sm">
                      <Photo src={dishPhoto(name)} />
                      <span className="font-semibold">{name}</span>
                      <span className="text-slate-500">{r.votes} vote{r.votes > 1 ? "s" : ""}: {r.voters.join(", ")}</span>
                      {data.menu?.dish === name && <span className="rounded-full bg-green-500/10 px-2 py-0.5 text-xs font-bold text-green-600">On the menu</span>}
                    </li>
                  );
                })}
              </ul>
              {data.not_voted.length > 0 && <p className="mt-3 text-sm text-slate-500">Not voted yet: {data.not_voted.join(", ")}</p>}
              <p className="mt-1 text-xs text-slate-400">The result applies by itself; you do not need to approve it.</p>
            </Card>
          )}
          <p className="mb-3 text-sm text-slate-500">The planned dish stays unless another one gets <b>more</b> votes. A new dish also needs at least 2 votes. Tap your choice again to take it back.</p>
          {!data.closed && (
            <form onSubmit={suggest} className="mb-4 flex flex-wrap gap-2">
              <input aria-label="Vote for another dish" className="min-w-0 flex-1 sm:max-w-sm" required minLength={3} maxLength={80}
                placeholder="Something else? Type a dish, e.g. Biryani" value={custom} onChange={(e) => setCustom(e.target.value)} />
              <Button type="submit" disabled={action.busy || custom.trim().length < 3}>{action.busy ? "Adding…" : "Vote for it"}</Button>
            </form>
          )}
          <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
            {data.options.map((o) => {
              const result = data.results.find((r) => r.recipe_id === o.id);
              const mine = data.my_vote === o.id;
              return (
                <button key={o.id} type="button" aria-pressed={mine} disabled={data.closed || action.busy} onClick={() => choose(o.id)}
                  className={`relative flex flex-col overflow-hidden rounded-2xl border-2 bg-surface pb-3 text-left shadow-sm transition ${mine ? "border-brand-600 ring-2 ring-brand-600/30" : "border-slate-200 enabled:hover:border-brand-500"}`}>
                  <Photo src={dishPhoto(o.name)} className="h-28 w-full" />
                  {mine && <span className="absolute right-2 top-2 flex items-center gap-1 rounded-full bg-brand-600 px-2 py-1 text-xs font-bold text-white"><Check size={13} />Your vote</span>}
                  {o.id === data.set_dish && <span className="absolute left-2 top-2 rounded-full bg-black/70 px-2 py-1 text-xs font-bold text-white">Planned</span>}
                  <span className="mt-2 block px-3 font-bold leading-tight">{o.name}</span>
                  <span className="block px-3 text-xs text-slate-500">{o.category}</span>
                  {o.suggested_by && <span className="block px-3 text-xs font-semibold text-green-600">New, suggested by {o.suggested_by}</span>}
                  {o.disliked.length > 0 && <span className="block px-3 text-xs text-amber-600">Has {o.disliked.join(", ")}</span>}
                  {result && <span className="mt-1 block px-3 text-xs font-semibold text-brand-700">{result.votes} vote{result.votes > 1 ? "s" : ""}: {result.voters.join(", ")}</span>}
                </button>
              );
            })}
          </div>
          <Card title="This week's menu">
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
              {data.week.map((d) => (
                <div key={d.date} className={`rounded-xl border p-2 text-center ${d.date === data.date ? "border-brand-500 bg-brand-50" : "border-slate-200"} ${d.date < data.today ? "opacity-60" : ""}`}>
                  <p className="text-xs font-bold uppercase text-slate-400">{format(d.date, { weekday: "short", day: "numeric" })}</p>
                  <p className="text-xs font-semibold">{d.dish ?? d.category}</p>
                </div>
              ))}
            </div>
          </Card>
        </>
      )}
    </>
  );
}
