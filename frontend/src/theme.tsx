import { useState } from "react";

const THEMES = [
  { id: "masala", label: "Masala", color: "#ee7326" },
  { id: "sabzi", label: "Sabzi", color: "#2fa35a" },
  { id: "karahi", label: "Karahi (dark)", color: "#252a36" },
];

export function applyTheme(id = localStorage.getItem("theme") ?? "masala") {
  document.documentElement.dataset.theme = id;
  localStorage.setItem("theme", id);
}

export function ThemePicker() {
  const [theme, setTheme] = useState(document.documentElement.dataset.theme);
  return (
    <div className="flex gap-2" role="group" aria-label="Colour theme">
      {THEMES.map((t) => (
        <button key={t.id} type="button" title={t.label} aria-label={t.label} aria-pressed={theme === t.id}
          onClick={() => { applyTheme(t.id); setTheme(t.id); }} style={{ background: t.color }}
          className={`h-6 w-6 rounded-full border-2 transition ${theme === t.id ? "scale-110 border-white" : "border-white/30"}`} />
      ))}
    </div>
  );
}
