import { FormEvent, useState } from "react";
import { api } from "../api";
import { Button, Card, Field, Status, Table, Title, useAction, useFetch } from "../ui";

interface Member { id: number; name: string; email: string }
const EMPTY = { id: 0, name: "", email: "", password: "" };

export default function Roommates() {
  const { data, error, loading, reload } = useFetch<Member[]>("/members");
  const action = useAction();
  const [draft, setDraft] = useState(EMPTY);
  const [mail, setMail] = useState("");

  const save = (e: FormEvent) => {
    e.preventDefault();
    const { id, ...body } = draft;
    setMail("");
    action.run(async () => {
      const r = await api(id ? `/members/${id}` : "/members", id ? "PUT" : "POST", body);
      setMail(r.emailed ? `Login details emailed to ${r.email}.` : r.email_error);
      setDraft(EMPTY);
      await reload();
    }, "Saved");
  };
  const remove = (m: Member) => confirm(`Remove ${m.name}? Their sign-in stops working.`) &&
    action.run(async () => { await api(`/members/${m.id}`, "DELETE"); setDraft(EMPTY); await reload(); }, "Removed");

  return (
    <>
      <Title sub="Who can sign in and vote. Their login details are emailed to them once email is set up in Settings.">Roommates</Title>
      <Status error={error || action.error} notice={action.notice && `${action.notice}. ${mail}`} loading={loading} />
      <Card title={draft.id ? `Edit ${draft.name}` : "Add a roommate"}>
        <form onSubmit={save} className="grid gap-3 md:grid-cols-4">
          <Field label="Name"><input required maxLength={60} value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} /></Field>
          <Field label="Email"><input type="email" required autoComplete="off" value={draft.email} onChange={(e) => setDraft({ ...draft, email: e.target.value })} /></Field>
          <Field label={draft.id ? "New password (blank = keep)" : "Password (blank = make one)"}>
            <input type="password" autoComplete="new-password" minLength={8} value={draft.password} onChange={(e) => setDraft({ ...draft, password: e.target.value })} />
          </Field>
          <div className="flex items-end gap-2">
            <Button type="submit" disabled={action.busy}>{draft.id ? "Save" : "Add"}</Button>
            {!!draft.id && <Button variant="plain" onClick={() => setDraft(EMPTY)}>Cancel</Button>}
          </div>
        </form>
      </Card>
      <Card title="Accounts">
        {data?.length === 0 && <p className="text-sm text-slate-500">No roommates yet. Add one above.</p>}
        {!!data?.length && (
          <Table head={["Name", "Email", ""]}>
            {data.map((m) => (
              <tr key={m.id}>
                <td className="font-semibold">{m.name}</td>
                <td>{m.email}</td>
                <td className="space-x-2 whitespace-nowrap text-right">
                  <Button variant="plain" onClick={() => setDraft({ ...m, password: "" })}>Edit</Button>
                  <Button variant="danger" disabled={action.busy} onClick={() => remove(m)}>Remove</Button>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}
