import { FormEvent, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { api, token } from "../api";
import { Button, Field, Status, useAction } from "../ui";

/** Opened from the emailed link: /reset#<token>. */
export default function Reset() {
  const key = useLocation().hash.slice(1);
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [done, setDone] = useState(false);
  const action = useAction();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    action.run(async () => {
      if (password !== again) throw new Error("The two passwords do not match");
      await api("/auth/reset", "POST", { token: key, password });
      token.clear();
      setDone(true);
    });
  };
  return (
    <div className="grid min-h-screen place-items-center p-6">
      <form onSubmit={submit} className="flex w-full max-w-sm flex-col gap-4">
        <h2 className="text-3xl font-bold">Choose a new password</h2>
        <Status error={action.error} />
        {done ? <p className="text-sm">Your password is changed.</p> : <>
          <Field label="New password (8 or more)"><input type="password" required minLength={8} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          <Field label="Type it again"><input type="password" required minLength={8} autoComplete="new-password" value={again} onChange={(e) => setAgain(e.target.value)} /></Field>
          <Button type="submit" disabled={action.busy || !key} className="py-3">Save password</Button>
        </>}
        <Link to="/login" className="text-center text-sm font-semibold text-brand-700">Go to sign in</Link>
      </form>
    </div>
  );
}
