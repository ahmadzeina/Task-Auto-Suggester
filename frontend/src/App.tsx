import { useEffect, useState } from "react";
import { Analytics } from "@vercel/analytics/react";

import { Sidebar, type Page } from "./components/Sidebar";
import { useBootSequence } from "./hooks/useBootSequence";
import { AboutPage } from "./pages/AboutPage";
import { DashboardPage } from "./pages/DashboardPage";
import { HistoryPage } from "./pages/HistoryPage";
import { InsightsPage } from "./pages/InsightsPage";
import { LoginPage } from "./pages/LoginPage";
import { ProjectListPage } from "./pages/ProjectListPage";
import { ProjectViewPage } from "./pages/ProjectViewPage";
import { RegisterPage } from "./pages/RegisterPage";
import { TaskViewPage } from "./pages/TaskViewPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { useAuth } from "./state/AuthProvider";
import { useWorkspace } from "./state/WorkspaceProvider";

type AuthPage = "login" | "register";
type TopPage = "dashboard" | "workspace" | "history" | "insights" | "about" | "projects";

type Route =
  | { page: TopPage | AuthPage }
  | { page: "project"; id: number }
  | { page: "task"; taskId: number; projectId: number };

const TOP_PAGES: TopPage[] = ["dashboard", "workspace", "history", "insights", "about", "projects"];
const AUTH_PAGES: AuthPage[] = ["login", "register"];

function parseHash(): Route {
  const raw = window.location.hash.replace(/^#\/?/, "");
  const parts = raw.split("/").filter(Boolean);
  const [first, second, third, fourth] = parts;

  if (first === "projects" && second) {
    const id = Number(second);
    if (Number.isFinite(id) && id > 0) return { page: "project", id };
  }

  if (first === "tasks" && second && third === "project" && fourth) {
    const taskId = Number(second);
    const projectId = Number(fourth);
    if (Number.isFinite(taskId) && Number.isFinite(projectId) && taskId > 0 && projectId > 0) {
      return { page: "task", taskId, projectId };
    }
  }

  if (first && AUTH_PAGES.includes(first as AuthPage)) {
    return { page: first as AuthPage };
  }
  if (first && TOP_PAGES.includes(first as TopPage)) {
    return { page: first as TopPage };
  }
  return { page: "workspace" };
}

function sidebarPage(route: Route): Page {
  if (route.page === "project" || route.page === "task") return "projects";
  if (AUTH_PAGES.includes(route.page as AuthPage)) return "workspace";
  return route.page as Page;
}

export default function App() {
  const { user, isLoading, logout } = useAuth();
  const { meta, loadRun } = useWorkspace();
  const { isBooting } = useBootSequence(!!user);
  const [route, setRoute] = useState<Route>(parseHash());

  useEffect(() => {
    const onHashChange = () => setRoute(parseHash());
    window.addEventListener("hashchange", onHashChange);
    return () => window.removeEventListener("hashchange", onHashChange);
  }, []);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [route]);

  const navigate = (next: string) => {
    const target = next.startsWith("#") ? next.slice(1) : next;
    const normalized = target.startsWith("/") ? target : `/${target}`;
    const newHash = `#${normalized}`;
    if (window.location.hash !== newHash) {
      window.location.hash = newHash;
    }
    setRoute(parseHash());
  };

  const openRun = async (runId: number) => {
    const loaded = await loadRun(runId);
    if (loaded) navigate("/workspace");
  };

  if (isLoading) return null;

  if (!user) {
    const authPage: AuthPage = route.page === "register" ? "register" : "login";
    return (
      <div className="app">
        <main className="main" id="main">
          {authPage === "register" ? (
            <RegisterPage onNavigate={navigate} />
          ) : (
            <LoginPage onNavigate={navigate} />
          )}
        </main>
        <Analytics />
      </div>
    );
  }

  return (
    <div className="app" data-booting={isBooting ? "true" : undefined}>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <Sidebar
        page={sidebarPage(route)}
        onNavigate={navigate}
        meta={meta}
        user={user}
        onLogout={logout}
      />
      <main className="main" id="main">
        {route.page === "dashboard" && <DashboardPage onNavigate={navigate} />}
        {route.page === "workspace" && (
          <WorkspacePage onOpenRun={openRun} isBooting={isBooting} />
        )}
        {route.page === "history" && <HistoryPage onOpenRun={openRun} />}
        {route.page === "insights" && <InsightsPage />}
        {route.page === "about" && <AboutPage />}
        {route.page === "projects" && <ProjectListPage onNavigate={navigate} />}
        {route.page === "project" && (
          <ProjectViewPage projectId={route.id} onNavigate={navigate} />
        )}
        {route.page === "task" && (
          <TaskViewPage
            taskId={route.taskId}
            projectId={route.projectId}
            onNavigate={navigate}
          />
        )}
      </main>
      <Analytics />
    </div>
  );
}