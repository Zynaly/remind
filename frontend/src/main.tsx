import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { BookOpen, CalendarDays, KeyRound, CircleDot, MessageCircle, History as HistoryIcon, LayoutDashboard, LogOut, Package, PackagePlus, Users, Vote as VoteIcon, Settings as SettingsIcon, ShoppingBasket } from "lucide-react";
import "@fontsource-variable/fraunces";
import "@fontsource-variable/plus-jakarta-sans";
import { token } from "./api";
import { Photo } from "./ui";
import ChatWidget from "./ChatWidget";
import { applyTheme, ThemePicker } from "./theme";
import "./index.css";
import Dashboard from "./pages/Dashboard";
import Essentials from "./pages/Essentials";
import WhatsApp from "./pages/WhatsApp";
import Grocery from "./pages/Grocery";
import History from "./pages/History";
import Inventory from "./pages/Inventory";
import Login from "./pages/Login";
import Recipes from "./pages/Recipes";
import Schedule from "./pages/Schedule";
import Settings from "./pages/Settings";
import StockUp from "./pages/StockUp";
import Roommates from "./pages/Roommates";
import Vote from "./pages/Vote";
import Reset from "./pages/Reset";
import Password from "./pages/Password";

const pages = [
  ["/", "Dashboard", Dashboard, LayoutDashboard], ["/vote", "Vote", Vote, VoteIcon],
  ["/roommates", "Roommates", Roommates, Users], ["/schedule", "Weekly menu", Schedule, CalendarDays],
  ["/essentials", "Daily essentials", Essentials, CircleDot],
  ["/recipes", "Recipes", Recipes, BookOpen], ["/inventory", "Inventory", Inventory, Package],
  ["/stock-up", "Stock-up items", StockUp, PackagePlus],
  ["/grocery", "Grocery", Grocery, ShoppingBasket], ["/history", "History", History, HistoryIcon],
  ["/whatsapp", "WhatsApp", WhatsApp, MessageCircle], ["/settings", "Settings", Settings, SettingsIcon],
] as const;
// Roommates see only these; the admin changes their password in Settings.
const memberPages = ["/vote", "/password"];

applyTheme();

/** Shown to everyone who signs in on 1 and 2 January, Pakistan time. */
function NewYear() {
  const today = new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Karachi" }); // YYYY-MM-DD
  if (!/-01-0[12]$/.test(today)) return null;
  return (
    <div className="mb-5 rounded-2xl bg-linear-to-r from-brand-600 to-brand-500 p-4 text-center text-white shadow-lg">
      <p className="font-display text-2xl font-bold">🎉 Happy New Year {today.slice(0, 4)}! 🎉</p>
      <p className="text-sm text-white/90">Naya saal mubarak! May it be full of good food and good company.</p>
    </div>
  );
}

function Layout() {
  const navigate = useNavigate();
  const [version, setVersion] = useState(0); // bumping it reloads the current page's data
  const { pathname } = useLocation();
  if (!token.get()) return <Navigate to="/login" replace />;
  const member = token.isMember();
  if (member && !memberPages.includes(pathname)) return <Navigate to="/vote" replace />;
  return (
    <div className="min-h-screen md:flex">
      <aside className="sticky top-0 z-10 bg-linear-to-b from-side to-side-2 p-3 md:flex md:h-screen md:w-64 md:shrink-0 md:flex-col md:p-4">
        <div className="mb-3 flex items-center justify-between gap-3 px-2 md:mb-4 md:justify-start">
          <div className="flex items-center gap-3">
            <Photo src="/photos/thali.webp" className="h-11 w-11 rounded-full ring-2 ring-white/20" />
            <span className="leading-tight text-white">
              <span className="block font-display text-lg font-bold">Mess Assistant</span>
              <span className="text-xs text-white/50">Ghar ka khana</span>
            </span>
          </div>
          <div className="flex items-center gap-3 md:hidden"><ThemePicker />
            <button aria-label="Sign out" className="text-white/70" onClick={() => { token.clear(); navigate("/login"); }}><LogOut size={18} /></button>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto md:min-h-0 md:flex-1 md:flex-col md:overflow-y-auto [scrollbar-width:none]">
          {[...pages.filter(([path]) => !member || path === "/vote"),
            ...(member ? [["/password", "Password", Password, KeyRound] as const] : [])].map(([path, label, , Icon]) => (
            <NavLink key={path} to={path} end={path === "/"} className={({ isActive }) =>
              `flex items-center gap-3 whitespace-nowrap rounded-xl px-3 py-2.5 text-sm font-medium transition md:[@media(max-height:760px)]:py-1.5 ${isActive
                ? "bg-brand-600 text-white shadow-lg shadow-black/20" : "text-white/65 hover:bg-white/10 hover:text-white"}`}>
              <Icon size={18} />{label}
            </NavLink>
          ))}
        </nav>
        <div className="hidden space-y-4 px-2 pt-4 md:block">
          <div className="flex items-center justify-between gap-2">
            <ThemePicker />
            <button className="flex items-center gap-1.5 text-sm text-white/60 hover:text-white"
              onClick={() => { token.clear(); navigate("/login"); }}><LogOut size={16} />Sign out</button>
          </div>
        </div>
      </aside>
      <main className="mx-auto w-full min-w-0 max-w-6xl p-4 pb-24 md:p-8 md:pb-24"><NewYear /><div key={version}><Outlet /></div></main>
      {!member && <ChatWidget onChange={() => setVersion((v) => v + 1)} />}
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/reset" element={<Reset />} />
        <Route element={<Layout />}>
          {pages.map(([path, , Page]) => <Route key={path} path={path} element={<Page />} />)}
          <Route path="/password" element={<Password />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
