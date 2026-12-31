import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, token } from "../api";
import { ThemePicker } from "../theme";
import { Button, Field, Photo, Status, useAction } from "../ui";

export default function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, run } = useAction();
  const navigate = useNavigate();
  const submit = (e: FormEvent) => {
    e.preventDefault();
    run(async () => {
      const r = await api("/auth/login", "POST", { email, password });
      token.set(r.token);
      token.setRole(r.role);
      navigate(r.role === "member" ? "/vote" : "/");
    });
  };
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-linear-to-br from-side to-side-2 p-12 text-white lg:flex">
        <span className="flex items-center gap-3 font-display text-xl font-bold"><Photo src="/photos/thali.webp" className="h-11 w-11 rounded-full" />Mess Assistant</span>
        <div>
          <div className="mb-8 flex -space-x-5">{["chicken-karahi", "vegetable-pulao", "chana-daal", "bhindi-masala"].map((k) => <Photo key={k} src={`/photos/${k}.webp`} className="h-28 w-28 rounded-full ring-4 ring-white/20" />)}</div>
          <h1 className="max-w-md text-5xl font-bold leading-tight">Aaj kya pakay ga? Already sorted.</h1>
          <p className="mt-4 max-w-md text-white/65">Weekly menu, groceries and inventory for your household, delivered to WhatsApp.</p>
        </div>
        <ThemePicker />
      </div>
      <div className="grid place-items-center p-6">
        <form onSubmit={submit} className="flex w-full max-w-sm flex-col gap-4">
          <div>
            <Photo src="/photos/thali.webp" className="mb-3 h-16 w-16 rounded-full lg:hidden" />
            <h2 className="text-3xl font-bold">Welcome back</h2>
            <p className="mt-1 text-sm text-slate-500">Sign in to manage your mess.</p>
          </div>
          <Status error={error} />
          <Field label="Email"><input type="email" required autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
          <Field label="Password"><input type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
          <Button type="submit" disabled={busy} className="py-3">{busy ? "Signing in…" : "Sign in"}</Button>
        </form>
      </div>
    </div>
  );
}
