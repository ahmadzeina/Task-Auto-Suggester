export type FeedbackType = "relevant" | "irrelevant";

export interface Suggestion {
  rank: number;
  task: string;
  score: number;
  base_score: number;
  adjustment: number;
}

export interface SuggestionMeta {
  model: string;
  tasks_indexed: number;
  candidates_considered: number;
  matches_above_threshold: number;
  adjustments_applied: number;
  latency_ms: number;
}

export interface SuggestionResponse {
  run_id: number | null;
  query: string;
  top_k: number;
  threshold: number;
  suggestions: Suggestion[];
  meta: SuggestionMeta;
  message: string | null;
}

export interface EngineInfo {
  ready: boolean;
  model: string;
  tasks_indexed: number;
  embedding_dim: number;
  preprocessing: string;
  load_seconds: number;
  error: string | null;
}

export interface DatasetInfo {
  source: string;
  tasks: number;
  rows_read: number;
  duplicates_removed: number;
  empty_removed: number;
}

export interface LimitsInfo {
  default_top_k: number;
  max_top_k: number;
  min_task_length: number;
  max_task_length: number;
  default_threshold: number;
  feedback_step: number;
  max_adjustment: number;
}

export interface EndpointInfo {
  method: string;
  path: string;
  description: string;
}

export interface MetaResponse {
  name: string;
  version: string;
  description: string;
  engine: EngineInfo;
  dataset: DatasetInfo;
  limits: LimitsInfo;
  examples: string[];
  endpoints: EndpointInfo[];
}

export interface ActivityStats {
  runs: number;
  suggestions: number;
  feedback: number;
  relevant: number;
  irrelevant: number;
  avg_score: number | null;
  last_run_at: string | null;
}

export interface OverviewResponse {
  engine: EngineInfo;
  dataset: DatasetInfo;
  activity: ActivityStats;
}

export interface RunSummary {
  run_id: number;
  task: string;
  top_k: number;
  threshold: number;
  result_count: number;
  avg_score: number | null;
  latency_ms: number;
  created_at: string;
  preview: string[];
}

export interface HistoryPage {
  items: RunSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface RunDetail extends RunSummary {
  suggestions: Suggestion[];
}

export interface FeedbackEntry {
  id: number;
  original_task: string;
  suggested_task: string;
  feedback_type: FeedbackType;
  comment: string | null;
  run_id: number | null;
  rank: number | null;
  created_at: string;
  adjustment: number | null;
}

export interface PairFeedbackStat {
  tasks: string[];
  count: number;
  original_task: string | null;
  suggested_task: string | null;
}

export interface AdjustmentOut {
  tasks: string[];
  delta: number;
  updated_at: string;
  original_task: string | null;
  suggested_task: string | null;
}

export interface FeedbackStats {
  total_feedback: number;
  relevant_count: number;
  irrelevant_count: number;
  useful_rate: number;
  top_feedback_pairs: PairFeedbackStat[];
  adjustments: AdjustmentOut[];
}

export interface ApiErrorDetail {
  field: string;
  message: string;
}

// ------------------------------------------------------------------- auth
export interface UserCreate {
  email: string;
  password: string;
}

export interface UserOut {
  id: number;
  email: string;
  created_at: string;
}

export interface Token {
  access_token: string;
  token_type: string;
}

// ----------------------------------------------------------------- projects
export interface ProjectCreate {
  name: string;
  description: string | null;
}

export interface ProjectOut {
  id: number;
  user_id: number;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
  task_count: number;
}

// ------------------------------------------------------------------- tasks
export type TaskStatus = "todo" | "in_progress" | "done";
export type TaskPriority = "low" | "medium" | "high";

export interface TaskCreate {
  title: string;
  status?: TaskStatus;
  priority?: TaskPriority;
  due_date: string | null;
  parent_task_id: number | null;
}

export interface TaskUpdate {
  title?: string;
  status?: TaskStatus;
  priority?: TaskPriority;
  due_date: string | null;
  parent_task_id: number | null;
}

export interface TaskOut {
  id: number;
  project_id: number;
  parent_task_id: number | null;
  title: string;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  source: string;
  engine_score: number | null;
  created_at: string;
  updated_at: string;
  subtask_count: number;
}

// ---------------------------------------------------------------- subtasks
export type SubtaskSource = "manual" | "engine";

export interface SubtaskCreate {
  title: string;
  status?: TaskStatus;
  source?: SubtaskSource;
  engine_score: number | null;
}

export interface SubtaskOut {
  id: number;
  task_id: number;
  title: string;
  status: TaskStatus;
  source: SubtaskSource;
  engine_score: number | null;
  created_at: string;
  updated_at: string;
}
