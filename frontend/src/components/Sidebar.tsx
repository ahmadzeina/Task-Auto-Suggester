import type { ReactNode } from "react";

import type { MetaResponse, UserOut } from "../types";
import { formatNumber } from "../lib/format";
import { BrandMark } from "./Marks";
import {
  ChartIcon,
  ClockIcon,
  ExternalIcon,
  GaugeIcon,
  InfoIcon,
  LayersIcon,
  LogoutIcon,
  SparklesIcon,
} from "./Icons";

export type Page =
  | "dashboard"
  | "workspace"
  | "history"
  | "insights"
  | "about"
  | "projects"
  | "login"
  | "register";

interface SidebarProps {
  page: Page;
  onNavigate: (page: string) => void;
  meta: MetaResponse | null;
  user: UserOut | null;
  onLogout: () => void;
}

const NAV: { id: Page; label: string; icon: ReactNode }[] = [
  { id: "dashboard", label: "Overview", icon: <ChartIcon size={16} /> },
  { id: "workspace", label: "Suggest subtasks", icon: <SparklesIcon size={16} /> },
  { id: "projects", label: "Projects", icon: <LayersIcon size={16} /> },
  { id: "history", label: "History", icon: <ClockIcon size={16} /> },
  { id: "insights", label: "Insights", icon: <GaugeIcon size={16} /> },
  { id: "about", label: "About the engine", icon: <InfoIcon size={16} /> },
];

export function Sidebar({ page, onNavigate, meta, user, onLogout }: SidebarProps) {
  const engine = meta?.engine;
  const statusClass = engine ? (engine.ready ? "ok" : "warn") : "idle";

  return (
    <aside className="sidebar">
      <a
        className="brand"
        href="#/workspace"
        onClick={(event) => {
          event.preventDefault();
          onNavigate("workspace");
        }}
      >
        <BrandMark />
        <span className="brand-text">
          <span className="brand-name">Task Auto-Suggester</span>
          <span className="brand-sub">Subtask intelligence</span>
        </span>
      </a>

      <nav className="nav" aria-label="Primary">
        <span className="nav-heading">Workspace</span>
        {NAV.map((item) => (
          <a
            key={item.id}
            href={`#/${item.id}`}
            className={`nav-item${page === item.id ? " is-active" : ""}`}
            aria-current={page === item.id ? "page" : undefined}
            onClick={(event) => {
              event.preventDefault();
              onNavigate(item.id);
            }}
          >
            <span className="nav-icon">{item.icon}</span>
            {item.label}
            <span className="nav-dot" aria-hidden="true" />
          </a>
        ))}
      </nav>

      <div className="sidebar-foot">
        <div className="engine-card">
          <div className="engine-top">
            <span className={`status-dot ${statusClass}`} aria-hidden="true" />
            <span className="engine-title">
              {engine ? (engine.ready ? "Engine ready" : "Engine unavailable") : "Connecting…"}
            </span>
          </div>
          <p className="engine-meta">
            {engine?.ready
              ? `${formatNumber(engine.tasks_indexed)} tasks · ${engine.model}`
              : (engine?.error ?? "Waiting for the backend on port 8000.")}
          </p>
        </div>
        <div className="user-card">
          <p className="user-email">{user?.email}</p>
          <button className="btn btn-quiet btn-sm" onClick={onLogout}>
            <LogoutIcon size={13} /> Sign out
          </button>
        </div>
        <div className="sidebar-links">
          <a className="docs-link" href="/docs" target="_blank" rel="noreferrer">
            API docs <ExternalIcon size={12} />
          </a>
          <span className="version">v{meta?.version ?? "2.0.0"}</span>
        </div>
      </div>
    </aside>
  );
}