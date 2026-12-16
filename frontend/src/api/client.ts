import type {
  ApiErrorDetail,
  FeedbackEntry,
  FeedbackStats,
  FeedbackType,
  HistoryPage,
  MetaResponse,
  OverviewResponse,
  ProjectCreate,
  ProjectOut,
  RunDetail,
  SubtaskCreate,
  SubtaskOut,
  SuggestionResponse,
  TaskCreate,
  TaskOut,
  TaskUpdate,
  Token,
  UserCreate,
  UserOut,
} from "../types";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/+$/, "");

interface ErrorBody {
  error?: {
    code?: string;
    message?: string;
    details?: ApiErrorDetail[];
  };
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ApiErrorDetail[];

  constructor(message: string, status: number, code: string, details: ApiErrorDetail[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let authToken: string | null = null;

/** Set the JWT token used for authenticated requests. */
export function setAuthToken(token: string | null) {
  authToken = token;
}

/** Get the current auth token. */
export function getAuthToken(): string | null {
  return authToken;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(
      "Could not reach the API. Make sure the backend is running on port 8000.",
      0,
      "network_error",
    );
  }

  if (!response.ok) {
    let body: ErrorBody = {};
    try {
      body = (await response.json()) as ErrorBody;
    } catch {
      // Non-JSON error responses fall back to the status text.
    }
    throw new ApiError(
      body.error?.message ?? `Request failed with status ${response.status}.`,
      response.status,
      body.error?.code ?? "http_error",
      body.error?.details ?? [],
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export interface SuggestPayload {
  task: string;
  top_k: number;
  threshold: number;
}

export interface FeedbackPayload {
  original_task: string;
  suggested_task: string;
  feedback_type: FeedbackType;
  comment?: string | null;
  run_id?: number | null;
  rank?: number | null;
}

export const api = {
  meta: () => request<MetaResponse>("/api/v1/meta"),
  overview: () => request<OverviewResponse>("/api/v1/overview"),
  suggest: (payload: SuggestPayload) =>
    request<SuggestionResponse>("/api/v1/suggestions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  submitFeedback: (payload: FeedbackPayload) =>
    request<FeedbackEntry>("/api/v1/feedback", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  feedbackStats: () => request<FeedbackStats>("/api/v1/feedback/stats"),
  recentFeedback: (limit = 8) => request<FeedbackEntry[]>(`/api/v1/feedback?limit=${limit}`),
  history: (limit = 10, offset = 0) =>
    request<HistoryPage>(`/api/v1/history?limit=${limit}&offset=${offset}`),
  run: (runId: number) => request<RunDetail>(`/api/v1/history/${runId}`),

  // --------------------------------------------------------------- auth
  register: (payload: UserCreate) =>
    request<UserOut>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload: UserCreate) =>
    request<Token>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  me: () => request<UserOut>("/api/v1/auth/me"),

  // ---------------------------------------------------------- projects
  createProject: (payload: ProjectCreate) =>
    request<ProjectOut>("/api/v1/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listProjects: () => request<ProjectOut[]>("/api/v1/projects"),
  getProject: (projectId: number) => request<ProjectOut>(`/api/v1/projects/${projectId}`),
  updateProject: (
    projectId: number,
    updates: { name?: string; description?: string | null },
  ) =>
    request<ProjectOut>(`/api/v1/projects/${projectId}`, {
      method: "PATCH",
      body: JSON.stringify(updates),
    }),
  deleteProject: (projectId: number) =>
    request<void>(`/api/v1/projects/${projectId}`, {
      method: "DELETE",
    }),

  // --------------------------------------------------------------- tasks
  createTask: (projectId: number, payload: TaskCreate) =>
    request<TaskOut>(`/api/v1/projects/${projectId}/tasks`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listTasks: (projectId: number, status?: string) => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return request<TaskOut[]>(`/api/v1/projects/${projectId}/tasks${qs}`);
  },
  getTask: (taskId: number) => request<TaskOut>(`/api/v1/tasks/${taskId}`),
  updateTask: (taskId: number, payload: TaskUpdate) =>
    request<TaskOut>(`/api/v1/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteTask: (taskId: number) =>
    request<void>(`/api/v1/tasks/${taskId}`, {
      method: "DELETE",
    }),

  // ------------------------------------------------------------- subtasks
  createSubtask: (taskId: number, payload: SubtaskCreate) =>
    request<SubtaskOut>(`/api/v1/tasks/${taskId}/subtasks`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listSubtasks: (taskId: number) => request<SubtaskOut[]>(`/api/v1/tasks/${taskId}/subtasks`),
  getSubtask: (subtaskId: number) => request<SubtaskOut>(`/api/v1/subtasks/${subtaskId}`),
  updateSubtask: (
    subtaskId: number,
    updates: { title?: string; status?: string; source?: string; engine_score?: number | null },
  ) =>
    request<SubtaskOut>(`/api/v1/subtasks/${subtaskId}`, {
      method: "PATCH",
      body: JSON.stringify(updates),
    }),
  deleteSubtask: (subtaskId: number) =>
    request<void>(`/api/v1/subtasks/${subtaskId}`, {
      method: "DELETE",
    }),
};

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.details.length > 0) {
      const detail = error.details.map((item) => `${item.field}: ${item.message}`).join(" · ");
      return `${error.message} ${detail}`;
    }
    return error.message;
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "Something went wrong. Please try again.";
}
