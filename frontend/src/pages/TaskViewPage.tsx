import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import {
  ArrowLeftIcon,
  CheckIcon,
  ClockIcon,
  PlusIcon,
  SparklesIcon,
} from "../components/Icons";
import { EmptyState, ErrorBanner, SkeletonList, Spinner } from "../components/States";
import { formatDate } from "../lib/format";
import type {
  SubtaskCreate,
  SubtaskOut,
  SubtaskSource,
  TaskOut,
  TaskStatus,
} from "../types";

interface TaskViewPageProps {
  taskId: number;
  projectId: number;
  onNavigate: (page: string) => void;
}

const STATUS_LABEL: Record<TaskStatus, string> = {
  todo: "To do",
  in_progress: "In progress",
  done: "Done",
};

type DeleteTarget =
  | { kind: "task"; task: TaskOut }
  | { kind: "subtask"; subtask: SubtaskOut };

export function TaskViewPage({ taskId, projectId, onNavigate }: TaskViewPageProps) {
  const [task, setTask] = useState<TaskOut | null>(null);
  const [subtasks, setSubtasks] = useState<SubtaskOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [title, setTitle] = useState("");
  const [source, setSource] = useState<SubtaskSource>("manual");
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<DeleteTarget | null>(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [t, s] = await Promise.all([
        api.getTask(taskId),
        api.listSubtasks(taskId),
      ]);
      setTask(t);
      setSubtasks(s);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }, [taskId]);

  useEffect(() => {
    void load();
  }, [load]);

  const createSubtask = async (event: React.FormEvent) => {
    event.preventDefault();
    if (title.trim().length === 0) return;
    setSubmitting(true);
    setFormError(null);
    try {
      const payload: SubtaskCreate = {
        title: title.trim(),
        status: "todo",
        source,
        engine_score: null,
      };
      const sub = await api.createSubtask(taskId, payload);
      setSubtasks((current) => [...current, sub]);
      setCreating(false);
      setTitle("");
      setSource("manual");
    } catch (cause) {
      setFormError(errorMessage(cause));
    } finally {
      setSubmitting(false);
    }
  };

  const toggleDone = async (sub: SubtaskOut) => {
    const nextStatus: TaskStatus = sub.status === "done" ? "todo" : "done";
    setSubtasks((current) =>
      current.map((item) =>
        item.id === sub.id ? { ...item, status: nextStatus } : item,
      ),
    );
    try {
      const updated = await api.updateSubtask(sub.id, { status: nextStatus });
      if (updated && typeof updated === "object" && "id" in updated && "status" in updated) {
        setSubtasks((current) =>
          current.map((item) => (item.id === updated.id ? updated : item)),
        );
      }
    } catch (cause) {
      setSubtasks((current) =>
        current.map((item) => (item.id === sub.id ? sub : item)),
      );
      setError(errorMessage(cause));
    }
  };

  const confirmDelete = async () => {
    if (!pendingDelete) return;
    setDeleting(true);
    try {
      if (pendingDelete.kind === "task") {
        await api.deleteTask(pendingDelete.task.id);
        setPendingDelete(null);
        onNavigate(`/projects/${projectId}`);
        return;
      }
      await api.deleteSubtask(pendingDelete.subtask.id);
      setSubtasks((current) => current.filter((s) => s.id !== pendingDelete.subtask.id));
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
          <SkeletonList rows={3} />
        </section>
      </div>
    );
  }

  if (!task) {
    return (
      <div className="page">
        <ErrorBanner message={error ?? "Task not found."} onRetry={() => void load()} />
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => onNavigate(`/projects/${projectId}`)}
        >
          <ArrowLeftIcon size={14} /> Back to project
        </button>
      </div>
    );
  }

  return (
    <div className="page">
      <div className="page-toolbar">
        <button
          type="button"
          className="back-link"
          onClick={() => onNavigate(`/projects/${projectId}`)}
        >
          <ArrowLeftIcon size={14} /> Back to project
        </button>
      </div>

      <header className="masthead simple">
        <div>
          <p className="eyebrow">Task</p>
          <h1>{task.title}</h1>
          <p className="lede">
            {STATUS_LABEL[task.status]} · {task.priority} priority
            {task.due_date ? ` · due ${formatDate(task.due_date)}` : ""}
          </p>
        </div>
        <div className="masthead-aside">
          <dl className="spec">
            <div>
              <dt>Subtasks</dt>
              <dd>{subtasks.length}</dd>
            </div>
            <div>
              <dt>Updated</dt>
              <dd>{formatDate(task.updated_at)}</dd>
            </div>
          </dl>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setCreating(true)}
              disabled={creating}
            >
              <PlusIcon size={14} /> New subtask
            </button>
            <button
              type="button"
              className="btn btn-danger-ghost"
              onClick={() => setPendingDelete({ kind: "task", task })}
            >
              Delete task
            </button>
          </div>
        </div>
      </header>

      {error ? <ErrorBanner message={error} onRetry={() => void load()} /> : null}

      {creating ? (
        <form className="panel" onSubmit={createSubtask}>
          <div className="panel-head">
            <div>
              <h2 className="panel-title">New subtask</h2>
              <p className="panel-sub">Break “{task.title}” into a smaller step.</p>
            </div>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => {
                setCreating(false);
                setTitle("");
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
                placeholder="Collect screenshots from QA"
                required
                autoFocus
              />
            </label>
            <label className="form-field">
              <span className="form-label">Source</span>
              <select
                className="form-select"
                value={source}
                onChange={(event) => setSource(event.target.value as SubtaskSource)}
              >
                <option value="manual">Manual</option>
                <option value="engine">Engine</option>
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
              {submitting ? "Adding…" : "Add subtask"}
            </button>
          </div>
        </form>
      ) : null}

      {subtasks.length === 0 ? (
        <section className="panel">
          <EmptyState
            icon={<ClockIcon size={20} />}
            title="No subtasks yet"
            description="Add a subtask below, or generate suggestions in the workspace and save one as a subtask."
          >
            <button className="btn btn-primary" type="button" onClick={() => setCreating(true)}>
              <PlusIcon size={14} /> Create first subtask
            </button>
          </EmptyState>
        </section>
      ) : (
        <ul className="subtask-list" aria-label="Subtasks">
          {subtasks.map((sub) => (
            <li
              key={sub.id}
              className={`subtask-card${sub.status === "done" ? " is-done" : ""}`}
            >
              <button
                type="button"
                className="subtask-check"
                aria-label={sub.status === "done" ? "Mark as not done" : "Mark as done"}
                aria-pressed={sub.status === "done"}
                onClick={() => void toggleDone(sub)}
              >
                {sub.status === "done" ? <CheckIcon size={13} /> : null}
              </button>
              <div className="subtask-body">
                <h3 className="subtask-title">{sub.title}</h3>
                <div className="subtask-meta">
                  <span className={`source-badge source-${sub.source}`}>
                    {sub.source === "engine" ? <SparklesIcon size={10} /> : null}
                    {sub.source === "engine" ? "Engine" : "Manual"}
                  </span>
                  <span className="meta-dot" />
                  <span>{STATUS_LABEL[sub.status]}</span>
                  <span className="meta-dot" />
                  <span>{formatDate(sub.created_at)}</span>
                </div>
              </div>
              <button
                type="button"
                className="card-delete"
                aria-label={`Delete subtask ${sub.title}`}
                title="Delete subtask"
                onClick={() => setPendingDelete({ kind: "subtask", subtask: sub })}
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
          pendingDelete?.kind === "task"
            ? `Delete “${pendingDelete.task.title}”?`
            : `Delete “${pendingDelete?.kind === "subtask" ? pendingDelete.subtask.title : ""}”?`
        }
        description={
          pendingDelete?.kind === "task"
            ? "This task and all of its subtasks will be permanently deleted. This cannot be undone."
            : "This subtask will be permanently deleted. This cannot be undone."
        }
        confirmLabel={pendingDelete?.kind === "task" ? "Delete task" : "Delete subtask"}
        busy={deleting}
        onConfirm={() => void confirmDelete()}
        onCancel={() => {
          if (!deleting) setPendingDelete(null);
        }}
      />
    </div>
  );
}