import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ChevronDownIcon, PlusIcon, SparklesIcon } from "../components/Icons";
import { EmptyState, ErrorBanner, SkeletonList, Spinner } from "../components/States";
import { formatDate, formatNumber } from "../lib/format";
import type { ProjectOut } from "../types";

interface ProjectListPageProps {
  onNavigate: (page: string) => void;
}

export function ProjectListPage({ onNavigate }: ProjectListPageProps) {
  const [projects, setProjects] = useState<ProjectOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<ProjectOut | null>(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listProjects();
      setProjects(list);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const reset = () => {
    setName("");
    setDescription("");
    setFormError(null);
  };

  const create = async (event: React.FormEvent) => {
    event.preventDefault();
    if (name.trim().length === 0) return;
    setSubmitting(true);
    setFormError(null);
    try {
      const project = await api.createProject({
        name: name.trim(),
        description: description.trim() || null,
      });
      setProjects((current) => [project, ...current]);
      setCreating(false);
      reset();
      onNavigate(`/projects/${project.id}`);
    } catch (cause) {
      setFormError(errorMessage(cause));
    } finally {
      setSubmitting(false);
    }
  };

  const confirmDelete = async () => {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      await api.deleteProject(pendingDelete.id);
      setProjects((current) => current.filter((p) => p.id !== pendingDelete.id));
      setPendingDelete(null);
    } catch (cause) {
      setError(errorMessage(cause));
      setPendingDelete(null);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="page">
      <header className="masthead">
        <div>
          <p className="eyebrow">Projects</p>
          <h1>
            Organize work, <em>one project</em> at a time.
          </h1>
          <p className="lede">
            Group tasks and subtasks under a project. Each project keeps its own board and can
            receive engine suggestions from the workspace.
          </p>
        </div>
        <div className="masthead-aside">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              reset();
              setCreating(true);
            }}
            disabled={creating}
          >
            <PlusIcon size={14} /> New project
          </button>
        </div>
      </header>

      {error ? <ErrorBanner message={error} onRetry={() => void load()} /> : null}

      {creating ? (
        <form className="panel" onSubmit={create}>
          <div className="panel-head">
            <div>
              <h2 className="panel-title">New project</h2>
              <p className="panel-sub">Give it a name and an optional description.</p>
            </div>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => {
                setCreating(false);
                reset();
              }}
            >
              Cancel
            </button>
          </div>
          <div className="form-grid">
            <label className="form-field">
              <span className="form-label">Name</span>
              <input
                className="form-input"
                value={name}
                onChange={(event) => setName(event.target.value)}
                maxLength={200}
                placeholder="Q1 mobile release"
                required
                autoFocus
              />
            </label>
            <label className="form-field">
              <span className="form-label">Description</span>
              <textarea
                className="form-textarea"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                maxLength={1000}
                rows={2}
                placeholder="Optional context for this project"
              />
            </label>
          </div>
          {formError ? <p className="field-error">{formError}</p> : null}
          <div className="form-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting || name.trim().length === 0}
            >
              {submitting ? <Spinner size={13} /> : <PlusIcon size={13} />}
              {submitting ? "Creating…" : "Create project"}
            </button>
          </div>
        </form>
      ) : null}

      {loading ? (
        <section className="panel">
          <SkeletonList rows={4} />
        </section>
      ) : projects.length === 0 ? (
        <section className="panel">
          <EmptyState
            icon={<SparklesIcon size={20} />}
            title="No projects yet"
            description="Create your first project to organize tasks and generate subtasks."
          >
            <button className="btn btn-primary" onClick={() => setCreating(true)} type="button">
              <PlusIcon size={14} /> Create your first project
            </button>
          </EmptyState>
        </section>
      ) : (
        <section className="project-grid" aria-label="Your projects">
          {projects.map((project) => (
            <article
              key={project.id}
              className="project-card"
              role="button"
              tabIndex={0}
              onClick={() => onNavigate(`/projects/${project.id}`)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  onNavigate(`/projects/${project.id}`);
                }
              }}
            >
              <div className="project-card-head">
                <span className="project-card-id">#{String(project.id).padStart(2, "0")}</span>
                <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
                  <button
                    type="button"
                    className="card-delete"
                    aria-label={`Delete project ${project.name}`}
                    title="Delete project"
                    onClick={(event) => {
                      event.stopPropagation();
                      setPendingDelete(project);
                    }}
                  >
                    <ChevronDownIcon size={14} />
                  </button>
                </div>
              </div>
              <h3 className="project-card-title">{project.name}</h3>
              {project.description ? (
                <p className="project-card-desc">{project.description}</p>
              ) : (
                <p className="project-card-desc is-muted">No description</p>
              )}
              <div className="project-card-foot">
                <span className="count-pill">{formatNumber(project.task_count)} tasks</span>
                <span className="project-card-date">{formatDate(project.created_at)}</span>
              </div>
            </article>
          ))}
        </section>
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        title={`Delete “${pendingDelete?.name ?? ""}”?`}
        description="This will permanently delete the project, its tasks, and all subtasks. This cannot be undone."
        confirmLabel="Delete project"
        busy={deleting}
        onConfirm={() => void confirmDelete()}
        onCancel={() => {
          if (!deleting) setPendingDelete(null);
        }}
      />
    </div>
  );
}