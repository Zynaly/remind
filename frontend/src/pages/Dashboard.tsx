import { Package, RefreshCw, Send, ShoppingBasket, Users, Wallet } from "lucide-react";
import { ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { dishPhoto, itemPhoto } from "../food";
import { fmt, Line, Menu } from "../types";
import { Button, Card, Chip, Photo, Status, Title, useAction, useFetch } from "../ui";

interface Data {
  today: string; household_size: number; tomorrow_menu: Menu | null;
  week: { date: string; dish: string | null; category: string }[];
  inventory: { total: number; in_stock: number; low: string[] };
  pending: Line[]; estimated_cost: number; activity: { id: number; message: string; at: string }[];
}

const Stat = ({ icon, label, value, to }: { icon: ReactNode; label: string; value: string | number; to: string }) => (
  <Link to={to} className="flex items-center gap-4 rounded-2xl border border-slate-200 bg-surface p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-brand-500">
    <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-700">{icon}</span>
    <span><span className="block text-xl font-bold">{value}</span><span className="text-xs text-slate-500">{label}</span></span>
  </Link>
);

export default function Dashboard() {
  const { data, error, loading, reload } = useFetch<Data>("/dashboard");
  const action = useAction();
  const generate = (force: boolean) =>
    action.run(async () => { await api("/menu/generate", "POST", { force }); await reload(); }, "Menu updated");
  const send = () => action.run(async () => {
    const r = await api("/whatsapp/send", "POST");
    await reload();
    if (r.failed) throw new Error(`${r.failed} message(s) failed. See the log on the WhatsApp page.`);
  }, "Sent to WhatsApp");

  const next = data?.tomorrow_menu;
  const format = (date: string, options: Intl.DateTimeFormatOptions) =>
    new Date(`${date}T00:00:00Z`).toLocaleDateString("en-GB", { ...options, timeZone: "UTC" });

  const tomorrow = data && new Date(Date.parse(`${data.today}T00:00:00Z`) + 86_400_000).toISOString().slice(0, 10);

  return (
    <>
      <Title sub={data && new Date(`${data.today}T00:00:00Z`).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" })}>Dashboard</Title>
      <Status error={error || action.error} notice={action.notice} loading={loading} />
      {data && (
        <>
          <section className="relative mb-5 overflow-hidden rounded-2xl bg-linear-to-br from-side to-side-2 p-5 text-white shadow-lg">
            <Photo src={dishPhoto(next?.dish ?? "")} className="absolute -right-8 -top-8 h-32 w-32 rounded-full opacity-30 md:right-6 md:top-1/2 md:h-36 md:w-36 md:-translate-y-1/2 md:opacity-100 md:shadow-xl md:ring-4 md:ring-white/10" />
            <div className="relative max-w-xl">
              <p className="text-xs font-bold uppercase tracking-widest text-white/50">Tomorrow's meal{data.tomorrow_menu && ` · ${new Date(`${data.tomorrow_menu.date}T00:00:00Z`).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "short", timeZone: "UTC" })}`}</p>
              <h2 className="mt-1 text-2xl font-bold md:text-3xl">{next?.dish ?? "Not planned yet"}</h2>
              <p className="mt-1 text-sm text-white/65">{next ? `${next.category} · ${next.reason}` : "Generate a suggestion from your recipes."}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button disabled={action.busy} onClick={() => generate(!!next)}>
                  <RefreshCw size={15} className={action.busy ? "animate-spin" : ""} />{next ? "Suggest another" : "Generate"}
                </Button>
                <Button variant="plain" className="text-slate-900" disabled={action.busy || !next} onClick={send}><Send size={15} />Send to WhatsApp</Button>
              </div>
            </div>
          </section>

          <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat icon={<Users size={20} />} label="People in the mess" value={data.household_size} to="/settings" />
            <Stat icon={<Package size={20} />} label="Items in stock" value={`${data.inventory.in_stock}/${data.inventory.total}`} to="/inventory" />
            <Stat icon={<ShoppingBasket size={20} />} label="Items to buy" value={data.pending.length} to="/grocery" />
            <Stat icon={<Wallet size={20} />} label="Estimated PKR" value={data.estimated_cost.toLocaleString()} to="/grocery" />
          </div>

          <Card title={`This week · ${format(data.week[0].date, { day: "numeric", month: "short" })} to ${format(data.week[6].date, { day: "numeric", month: "short" })}`}
            actions={<Link className="text-sm font-semibold text-brand-700" to="/schedule">Edit weekly menu</Link>}>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
              {data.week.map((d) => {
                const past = d.date < data.today;
                const isToday = d.date === data.today;
                const isNext = d.date === tomorrow;
                return (
                  <div key={d.date} className={`overflow-hidden rounded-2xl border pb-3 text-center ${isNext ? "border-brand-500 bg-brand-50" : "border-slate-200"} ${past ? "opacity-60" : ""}`}>
                    <Photo src={dishPhoto(d.dish ?? d.category)} className="mb-2 h-20 w-full" />
                    <p className={`text-xs font-bold uppercase ${isNext || isToday ? "text-brand-700" : "text-slate-400"}`}>
                      {format(d.date, { weekday: "short", day: "numeric" })}
                    </p>
                    {(isNext || isToday) && <p className="text-[10px] font-bold uppercase tracking-wide text-brand-700">{isNext ? "Tomorrow" : "Today"}</p>}
                    <p className="px-2 text-xs font-semibold">{d.dish ?? d.category}</p>
                    {(d.dish || !past) && <p className="px-2 text-[11px] text-slate-500">{d.dish ? d.category : "Dish picked a day before"}</p>}
                  </div>
                );
              })}
            </div>
          </Card>

          <div className="grid gap-x-5 lg:grid-cols-2">
            <Card title="Shopping for tomorrow" actions={<Link className="text-sm font-semibold text-brand-700" to="/grocery">Open list</Link>}>
              <div className="flex flex-wrap gap-2">
                {data.pending.map((l) => <Chip key={l.item_id}><Photo src={itemPhoto(l.name)} className="-ml-1.5 h-6 w-6 rounded-full" />{l.name} · {fmt(l.to_buy, l.unit)}</Chip>)}
                {!data.pending.length && <p className="text-sm text-slate-500">Nothing to buy 🎉</p>}
              </div>
              {data.inventory.low.length > 0 && <p className="mt-4 text-sm text-amber-600">⚠️ Low stock: {data.inventory.low.join(", ")}</p>}
            </Card>
            <Card title="Recent activity">
              {data.activity.length === 0 && <p className="text-sm text-slate-500">No activity yet</p>}
              <ul className="space-y-3 border-l-2 border-slate-200 pl-4">
                {data.activity.slice(0, 6).map((a) => (
                  <li key={a.id} className="text-sm">{a.message}<span className="block text-xs text-slate-400">{new Date(a.at).toLocaleString()}</span></li>
                ))}
              </ul>
            </Card>
          </div>
        </>
      )}
    </>
  );
}
