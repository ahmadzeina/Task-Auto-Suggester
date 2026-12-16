import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, errorMessage } from "../api/client";
import type {
  MetaResponse,
  OverviewResponse,
  RunDetail,
  Suggestion,
  SuggestionMeta,
} from "../types";

export type Status = "idle" | "loading" | "success" | "error";

export interface WorkspaceForm {
  task: string;
  topK: number;
  threshold: number;
}

export interface WorkspaceResult {
  runId: number | null;
  query: string;
  topK: number;
  threshold: number;
  suggestions: Suggestion[];
  message: string | null;
  meta: SuggestionMeta | null;
}

interface WorkspaceContextValue {
  form: WorkspaceForm;
  updateForm: (update: Partial<WorkspaceForm> | ((current: WorkspaceForm) => WorkspaceForm)) => void;
  result: WorkspaceResult | null;
  status: Status;
  error: string | null;
  meta: MetaResponse | null;
  metaError: string | null;
  overview: OverviewResponse | null;
  submit: (overrides?: Partial<WorkspaceForm>) => Promise<void>;
  loadRun: (runId: number) => Promise<boolean>;
  refreshOverview: () => void;
}

const DEFAULT_FORM: WorkspaceForm = { task: "", topK: 5, threshold: 0.45 };

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [form, setForm] = useState<WorkspaceForm>(DEFAULT_FORM);
  const [formTouched, setFormTouched] = useState(false);
  const [result, setResult] = useState<WorkspaceResult | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [meta, setMeta] = useState<MetaResponse | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);

  const updateForm = useCallback(
    (update: Partial<WorkspaceForm> | ((current: WorkspaceForm) => WorkspaceForm)) => {
      setFormTouched(true);
      setForm((current) =>
        typeof update === "function" ? update(current) : { ...current, ...update },
      );
    },
    [],
  );

  const refreshOverview = useCallback(() => {
    api
      .overview()
      .then(setOverview)
      .catch(() => {
        /* Overview is supplementary; keep the last known values. */
      });
  }, []);

  useEffect(() => {
    api
      .meta()
      .then((response) => {
        setMeta(response);
        setMetaError(null);
      })
      .catch((cause: unknown) => setMetaError(errorMessage(cause)));
    refreshOverview();
  }, [refreshOverview]);

  useEffect(() => {
    if (!meta || formTouched) {
      return;
    }
    setForm((current) => ({
      ...current,
      topK: meta.limits.default_top_k,
      threshold: meta.limits.default_threshold,
    }));
  }, [meta, formTouched]);

  const submit = useCallback(
    async (overrides?: Partial<WorkspaceForm>) => {
      const next = { ...form, ...overrides };
      if (overrides) {
        updateForm(overrides);
      }
      const task = next.task.trim();
      if (task.length < 3) {
        setStatus("error");
        setError("Describe the task in at least 3 characters before generating suggestions.");
        return;
      }

      setStatus("loading");
      setError(null);
      try {
        const response = await api.suggest({
          task,
          top_k: next.topK,
          threshold: next.threshold,
        });
        setResult({
          runId: response.run_id,
          query: response.query,
          topK: response.top_k,
          threshold: response.threshold,
          suggestions: response.suggestions,
          message: response.message,
          meta: response.meta,
        });
        setStatus("success");
        refreshOverview();
      } catch (cause) {
        setStatus("error");
        setError(errorMessage(cause));
      }
    },
    [form, refreshOverview, updateForm],
  );

  const loadRun = useCallback(async (runId: number): Promise<boolean> => {
    setStatus("loading");
    setError(null);
    try {
      const run: RunDetail = await api.run(runId);
      setResult({
        runId: run.run_id,
        query: run.task,
        topK: run.top_k,
        threshold: run.threshold,
        suggestions: run.suggestions,
        message: null,
        meta: null,
      });
      setForm({ task: run.task, topK: run.top_k, threshold: run.threshold });
      setFormTouched(true);
      setStatus("success");
      return true;
    } catch (cause) {
      setStatus("error");
      setError(errorMessage(cause));
      return false;
    }
  }, []);

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      form,
      updateForm,
      result,
      status,
      error,
      meta,
      metaError,
      overview,
      submit,
      loadRun,
      refreshOverview,
    }),
    [
      form,
      updateForm,
      result,
      status,
      error,
      meta,
      metaError,
      overview,
      submit,
      loadRun,
      refreshOverview,
    ],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceContextValue {
  const context = useContext(WorkspaceContext);
  if (!context) {
    throw new Error("useWorkspace must be used inside WorkspaceProvider");
  }
  return context;
}
