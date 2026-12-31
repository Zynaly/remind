import { FormEvent, useState } from "react";
import { api } from "../api";
import { Button, Card, Field, Status, Title, useAction } from "../ui";

export default function Password() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const action = useAction();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => {
      await api("/auth/password", "PUT", { current_password: current, new_password: next });
      setCurrent(""); setNext("");
    }, "Password changed");
  };
  return (
    <>
      <Title sub="Choose your own password.">Password</Title>
      <Status error={action.error} notice={action.notice} />
      <Card title="Change password">
        <form onSubmit={submit} className="grid max-w-md gap-4">
          <Field label="Current password"><input type="password" required autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} /></Field>
          <Field label="New password (8 or more)"><input type="password" required minLength={8} autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} /></Field>
          <div><Button type="submit" disabled={action.busy}>Change password</Button></div>
        </form>
      </Card>
    </>
  );
}
