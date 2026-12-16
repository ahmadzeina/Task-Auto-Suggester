import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { ArrowLeftIcon, PlusIcon, SparklesIcon } from "../components/Icons";
import { EmptyState, ErrorBanner, SkeletonList, Spinner } from "../components/States";
import { formatDate, formatNumber } from "../lib/format";
import type { ProjectOut, TaskCreate, TaskOut, TaskPriority, TaskStatus } from "../types";

interface ProjectViewPageProps {
  projectId: number;
  onNavigate: (page: string) => void;
}

const STATUS_LABEL: Record<TaskStatus, string> = {
  todo: "To do",
  in_progress: "In progress",
  done: "Done",
};

const PRIORITY_LABEL: Record<TaskPriority, string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
};

type DeleteTarget =
  | { kind: "project"; project: ProjectOut }
  | { kind: "task"; task: TaskOut };

export function ProjectViewPage({ projectId, onNavigate }: ProjectViewPageProps) {
  const [project, setProject] = useState<ProjectOut | null>(null);
  const [tasks, setTasks] = useState<TaskOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [title, setTitle] = useState("");
  const [status, setStatus] = useState<TaskStatus>("todo");
  const [priority, setPriority] = useState<TaskPriority>("medium");
  const [dueDate, setDueDate] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<DeleteTarget | null>(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [p, t] = await Promise.all([
        api.getProject(projectId),
        api.listTasks(projectId),
      ]);
      setProject(p);
      setTasks(t);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  const reset = () => {
    setTitle("");
    setStatus("todo");
    setPriority("medium");
    setDueDate("");
    setFormError(null);
  };

  const createTask = async (event: React.FormEvent) => {
    event.preventDefault();
    if (title.trim().length === 0) return;
    setSubmitting(true);
    setFormError(null);
    try {
      const payload: TaskCreate = {
        title: title.trim(),
        status,
        priority,
        due_date: dueDate || null,
        parent_task_id: null,
      };
      const task = await api.createTask(projectId, payload);
      setTasks((current) => [...current, task]);
      setCreating(false);
      reset();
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
      if (pendingDelete.kind === "project") {
        await api.deleteProject(pendingDelete.project.id);
        setPendingDelete(null);
        onNavigate("/projects");
        return;
      }
      await api.deleteTask(pendingDelete.task.id);
      setTasks((current) => current.filter((t) => t.id !== pendingDelete.task.id));
      setPendingDelete(null);
    } catch (cause) {
      setError(errorMessage(cause));
      setPendingDelete(null);
    } finally {
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="page">
        <section className="panel">
          <SkeletonList rows={4} />
        </section>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="page">
        <ErrorBanner message={error ?? "Project not found."} onRetry={() => void load()} />
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => onNavigate("/projects")}
        >
          <ArrowLeftIcon size={14} /> Back to projects
        </button>
      </div>
    );
  }

  return (
    <div className="page">
      <div className="page-toolbar">
        <button type="button" className="back-link" onClick={() => onNavigate("/projects")}>
          <ArrowLeftIcon size={14} /> All projects
        </button>
      </div>

      <header className="masthead simple">
        <div>
          <p className="eyebrow">Project</p>
          <h1>{project.name}</h1>
          <p className="lede">
            {project.description || "No description added for this project yet."}
          </p>
        </div>
        <div className="masthead-aside">
          <dl className="spec">
            <div>
              <dt>Tasks</dt>
              <dd>{formatNumber(project.task_count)}</dd>
            </div>
            <div>
              <dt>Created</dt>
              <dd>{formatDate(project.created_at)}</dd>
            </div>
          </dl>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                reset();
                setCreating(true);
              }}
              disabled={creating}
            >
              <PlusIcon size={14} /> New task
            </button>
            <button
              type="button"
              className="btn btn-danger-ghost"
              onClick={() => setPendingDelete({ kind: "project", project })}
            >
              Delete project
            </button>
          </div>
        </div>
      </header>

      {error ? <ErrorBanner message={error} onRetry={() => void load()} /> : null}

      {creating ? (
        <form className="panel" onSubmit={createTask}>
          <div className="panel-head">
            <div>
              <h2 className="panel-title">New task</h2>
              <p className="panel-sub">Add a task to {project.name}.</p>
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
          <div className="form-grid form-grid-2">
            <label className="form-field">
              <span className="form-label">Title</span>
              <input
                className="form-input"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                maxLength={300}
                placeholder="Draft release notes"
                required
                autoFocus
              />
            </label>
            <label className="form-field">
              <span className="form-label">Due date</span>
              <input
                type="date"
                className="form-input"
                value={dueDate}
                onChange={(event) => setDueDate(event.target.value)}
              />
            </label>
            <label className="form-field">
              <span className="form-label">Status</span>
              <select
                className="form-select"
                value={status}
                onChange={(event) => setStatus(event.target.value as TaskStatus)}
              >
                <option value="todo">To do</option>
                <option value="in_progress">In progress</option>
                <option value="done">Done</option>
              </select>
            </label>
            <label className="form-field">
              <span className="form-label">Priority</span>
              <select
                className="form-select"
                value={priority}
                onChange={(event) => setPriority(event.target.value as TaskPriority)}
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </label>
          </div>
          {formError ? <p className="field-error">{formError}</p> : null}
          <div className="form-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting || title.trim().length === 0}
            >
              {submitting ? <Spinner size={13} /> : <PlusIcon size={13} />}
              {submitting ? "Adding…" : "Add task"}
            </button>
          </div>
        </form>
      ) : null}

      {tasks.length === 0 ? (
        <section className="panel">
          <EmptyState
            icon={<SparklesIcon size={20} />}
            title="No tasks yet"
            description="Add your first task to this project. Then generate subtasks from the workspace."
          >
            <button className="btn btn-primary" type="button" onClick={() => setCreating(true)}>
              <PlusIcon size={14} /> Create first task
            </button>
          </EmptyState>
        </section>
      ) : (
        <ul className="task-list" aria-label="Tasks">
          {tasks.map((task) => (
            <li
              key={task.id}
              className="task-card"
              role="button"
              tabIndex={0}
              onClick={() => onNavigate(`/tasks/${task.id}/project/${projectId}`)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  onNavigate(`/tasks/${task.id}/project/${projectId}`);
                }
              }}
            >
              <div className="task-card-main">
                <div className="task-card-title-row">
                  <h3 className="task-card-title">{task.title}</h3>
                  <span className={`status-pill status-${task.status}`}>
                    {STATUS_LABEL[task.status]}
                  </span>
                </div>
                <div className="task-card-meta">
                  <span className={`priority-pill priority-${task.priority}`}>
                    {PRIORITY_LABEL[task.priority]}
                  </span>
                  <span className="meta-dot" />
                  <span>{task.due_date ? `Due ${formatDate(task.due_date)}` : "No due date"}</span>
                  {task.subtask_count > 0 ? (
                    <>
                      <span className="meta-dot" />
                      <span>
                        {task.subtask_count} subtask{task.subtask_count === 1 ? "" : "s"}
                      </span>
                    </>
                  ) : null}
                </div>
              </div>
              <button
                type="button"
                className="card-delete"
                aria-label={`Delete task ${task.title}`}
                title="Delete task"
                onClick={(event) => {
                  event.stopPropagation();
                  setPendingDelete({ kind: "task", task });
                }}
              >
                {/* Replace with TrashIcon once added in step 6 */}
                <span aria-hidden="true" style={{ fontSize: 16, lineHeight: 1 }}>×</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      <ConfirmDialog
        open={pendingDelete !== null}
        title={
          pendingDelete?.kind === "project"
            ? `Delete “${pendingDelete.project.name}”?`
            : `Delete “${pendingDelete?.kind === "task" ? pendingDelete.task.title : ""}”?`
        }
        description={
          pendingDelete?.kind === "project"
            ? "This will permanently delete the project, all of its tasks, and every subtask under them. This cannot be undone."
            : "This task and its subtasks will be permanently deleted. This cannot be undone."
        }
        confirmLabel={pendingDelete?.kind === "project" ? "Delete project" : "Delete task"}
        busy={deleting}
        onConfirm={() => void confirmDelete()}
        onCancel={() => {
          if (!deleting) setPendingDelete(null);
        }}
      />
    </div>
  );
}