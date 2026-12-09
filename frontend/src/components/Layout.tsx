import {
  Activity,
  BarChart3,
  Bell,
  Boxes,
  ClipboardList,
  FilePlus2,
  LayoutDashboard,
  LogOut,
  Menu,
  PackageCheck,
  Search,
  Settings as SettingsIcon,
  ShieldCheck,
  User as UserIcon,
  X,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { DemoBanner } from "./ui";

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] font-medium transition-colors ${
    isActive
      ? "bg-subtle text-ink"
      : "text-ink-muted hover:bg-subtle/60 hover:text-ink"
  }`;

export default function Layout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileOpen]);

  const onLogout = () => {
    logout();
    navigate("/");
  };

  const navContent = (
    <>
      <NavLink to="/app" end className={linkClass} onClick={() => setMobileOpen(false)}>
        <LayoutDashboard size={15} /> Overview
      </NavLink>
      {user?.role === "owner" && (
        <>
          <NavLink to="/app/report/lost" className={linkClass} onClick={() => setMobileOpen(false)}>
            <FilePlus2 size={15} /> Report lost item
          </NavLink>
          <NavLink to="/app/reports" className={linkClass} onClick={() => setMobileOpen(false)}>
            <ClipboardList size={15} /> My reports
          </NavLink>
        </>
      )}
      {user?.role === "finder" && (
        <>
          <NavLink to="/app/report/found" className={linkClass} onClick={() => setMobileOpen(false)}>
            <FilePlus2 size={15} /> Report found item
          </NavLink>
          <NavLink to="/app/reports" className={linkClass} onClick={() => setMobileOpen(false)}>
            <ClipboardList size={15} /> My reports
          </NavLink>
        </>
      )}
      <NavLink to="/app/browse" className={linkClass} onClick={() => setMobileOpen(false)}>
        <Search size={15} /> Browse found items
      </NavLink>
      {user?.role !== "admin" && (
        <NavLink to="/app/claims" className={linkClass} onClick={() => setMobileOpen(false)}>
          <PackageCheck size={15} /> {user?.role === "finder" ? "Claims on my items" : "My claims"}
        </NavLink>
      )}
      <NavLink to="/app/notifications" className={linkClass} onClick={() => setMobileOpen(false)}>
        <Bell size={15} /> Notifications
      </NavLink>

      {user?.role === "admin" && (
        <>
          <p className="mt-5 mb-1 px-2.5 text-[11px] font-medium uppercase tracking-wider text-ink-subtle">
            Administration
          </p>
          <NavLink to="/app/admin" end className={linkClass} onClick={() => setMobileOpen(false)}>
            <ShieldCheck size={15} /> Review center
          </NavLink>
          <NavLink to="/app/admin/items" className={linkClass} onClick={() => setMobileOpen(false)}>
            <Boxes size={15} /> Items &amp; models
          </NavLink>
          <NavLink to="/app/admin/agents" className={linkClass} onClick={() => setMobileOpen(false)}>
            <Activity size={15} /> Agent log
          </NavLink>
          <NavLink to="/app/admin/evaluation" className={linkClass} onClick={() => setMobileOpen(false)}>
            <BarChart3 size={15} /> Evaluation
          </NavLink>
        </>
      )}

      <p className="mt-5 mb-1 px-2.5 text-[11px] font-medium uppercase tracking-wider text-ink-subtle">
        Account
      </p>
      <NavLink to="/app/profile" className={linkClass} onClick={() => setMobileOpen(false)}>
        <UserIcon size={15} /> Profile
      </NavLink>
      <NavLink to="/app/settings" className={linkClass} onClick={() => setMobileOpen(false)}>
        <SettingsIcon size={15} /> Settings
      </NavLink>
    </>
  );

  return (
    <div className="flex min-h-screen flex-col bg-canvas md:flex-row">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-ink focus:px-3 focus:py-2 focus:text-xs focus:font-medium focus:text-white"
      >
        Skip to main content
      </a>
      {/* Mobile top bar */}
      <header className="flex items-center justify-between border-b border-line bg-surface px-4 py-3 md:hidden">
        <Link to="/app" className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded bg-ink text-xs font-semibold text-white">A</span>
          <span className="text-sm font-semibold tracking-tight text-ink">ANVIS</span>
        </Link>
        <button
          type="button"
          aria-expanded={mobileOpen}
          aria-controls="mobile-nav"
          aria-label={mobileOpen ? "Close navigation" : "Open navigation"}
          className="rounded-md border border-line p-1.5 text-ink-muted hover:bg-subtle hover:text-ink"
          onClick={() => setMobileOpen(!mobileOpen)}
        >
          {mobileOpen ? <X size={18} /> : <Menu size={18} />}
        </button>
      </header>
      {mobileOpen && (
        <nav id="mobile-nav" aria-label="Mobile navigation" className="border-b border-line bg-surface p-3 md:hidden">
          <div className="flex flex-col gap-0.5">{navContent}</div>
          <div className="mt-3 flex items-center justify-between border-t border-line pt-3 text-xs text-ink-muted">
            <span className="truncate">{user?.full_name} · {user?.role}</span>
            <button onClick={onLogout} className="flex items-center gap-1.5 font-medium text-ink hover:underline">
              <LogOut size={13} /> Sign out
            </button>
          </div>
        </nav>
      )}

      <aside className="hidden w-60 shrink-0 flex-col border-r border-line bg-surface px-3 py-5 md:flex">
        <Link to="/app" className="mb-6 flex items-center gap-2.5 px-2.5">
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-ink text-xs font-semibold text-white">A</span>
          <div>
            <span className="block text-sm font-semibold leading-none tracking-tight text-ink">ANVIS</span>
            <span className="mt-1 block text-[11px] leading-none text-ink-subtle">Recovery Platform</span>
          </div>
        </Link>
        <nav aria-label="Main" className="flex flex-col gap-0.5">
          {navContent}
        </nav>
        <div className="mt-auto border-t border-line pt-4 px-2">
          <Link
            to="/app/profile"
            aria-label={user?.full_name ? `Profile for ${user.full_name}` : "Account profile"}
            className="block truncate text-xs font-medium text-ink hover:underline"
            title={user?.email || "Account profile"}
          >
            {user?.full_name || "Account profile"}
          </Link>
          <p className="mt-0.5 text-[11px] capitalize text-ink-subtle">{user?.role || "member"}</p>
          <button onClick={onLogout} className="mt-3 flex items-center gap-1.5 text-xs font-medium text-ink-muted hover:text-ink">
            <LogOut size={13} /> Sign out
          </button>
        </div>
      </aside>

      <main id="main-content" tabIndex={-1} className="flex-1 overflow-x-hidden focus:outline-none">
        <div className="mx-auto max-w-6xl px-4 py-6 sm:px-8 sm:py-8">
          <DemoBanner />
          {children}
        </div>
      </main>
    </div>
  );
}
