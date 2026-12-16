"""Pydantic request and response schemas.

These models are the single source of truth for the HTTP contract and are what
FastAPI renders in the interactive documentation at ``/docs``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .config import (
    MAX_COMMENT_LENGTH,
    MAX_TASK_LENGTH,
    MAX_TOP_K,
    MIN_TASK_LENGTH,
    MIN_TOP_K,
)


def _clean_task(value: str) -> str:
    value = value.strip()
    if len(value) < MIN_TASK_LENGTH:
        raise ValueError(f"Task description must be at least {MIN_TASK_LENGTH} characters")
    if not any(character.isalnum() for character in value):
        raise ValueError("Task description must contain at least one letter or digit")
    return value


# --------------------------------------------------------------------- errors
class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


# ---------------------------------------------------------------- suggestions
class SuggestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: str = Field(
        min_length=MIN_TASK_LENGTH,
        max_length=MAX_TASK_LENGTH,
        description="Task description to find subtasks for.",
        examples=["Prepare the quarterly release"],
    )
    top_k: int = Field(
        default=5,
        ge=MIN_TOP_K,
        le=MAX_TOP_K,
        description="Maximum number of subtasks to return.",
    )
    threshold: float = Field(
        default=0.45,
        ge=0.0,
        le=1.0,
        description="Minimum similarity score (0-1) a subtask must reach.",
    )

    @field_validator("task")
    @classmethod
    def validate_task(cls, value: str) -> str:
        return _clean_task(value)


class SuggestionOut(BaseModel):
    rank: int
    task: str
    score: float = Field(description="Final score after feedback adjustment (0-1).")
    base_score: float = Field(description="Cosine similarity before feedback adjustment.")
    adjustment: float = Field(description="Feedback adjustment applied to this pair.")


class SuggestionMeta(BaseModel):
    model: str
    tasks_indexed: int
    candidates_considered: int
    matches_above_threshold: int
    adjustments_applied: int
    latency_ms: float


class SuggestionResponse(BaseModel):
    run_id: int | None = Field(
        default=None,
        description="Identifier of the saved history entry, if persistence succeeded.",
    )
    query: str
    top_k: int
    threshold: float
    suggestions: list[SuggestionOut]
    meta: SuggestionMeta
    message: str | None = None


# -------------------------------------------------------------------- feedback
class FeedbackCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_task: str = Field(min_length=1, max_length=MAX_TASK_LENGTH)
    suggested_task: str = Field(min_length=1, max_length=MAX_TASK_LENGTH)
    feedback_type: Literal["relevant", "irrelevant"]
    comment: str | None = Field(default=None, max_length=MAX_COMMENT_LENGTH)
    run_id: int | None = Field(default=None, ge=1)
    rank: int | None = Field(default=None, ge=1)

    @field_validator("original_task", "suggested_task")
    @classmethod
    def clean_task(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Task text must not be empty")
        return value

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class FeedbackOut(BaseModel):
    id: int
    original_task: str
    suggested_task: str
    feedback_type: Literal["relevant", "irrelevant"]
    comment: str | None
    run_id: int | None
    rank: int | None
    created_at: str
    adjustment: float | None = None


class PairFeedbackStat(BaseModel):
    tasks: list[str]
    count: int
    original_task: str | None = None
    suggested_task: str | None = None


class AdjustmentOut(BaseModel):
    tasks: list[str]
    delta: float
    updated_at: str
    original_task: str | None = None
    suggested_task: str | None = None


class FeedbackStats(BaseModel):
    total_feedback: int
    relevant_count: int
    irrelevant_count: int
    useful_rate: float
    top_feedback_pairs: list[PairFeedbackStat]
    adjustments: list[AdjustmentOut]


# --------------------------------------------------------------------- history
class RunSummary(BaseModel):
    run_id: int
    task: str
    top_k: int
    threshold: float
    result_count: int
    avg_score: float | None
    latency_ms: float
    created_at: str
    preview: list[str]


class HistoryPage(BaseModel):
    items: list[RunSummary]
    total: int
    limit: int
    offset: int


class RunDetail(RunSummary):
    suggestions: list[SuggestionOut]


# ------------------------------------------------------------- meta / health
class EngineInfo(BaseModel):
    ready: bool
    model: str
    tasks_indexed: int
    embedding_dim: int
    preprocessing: str
    load_seconds: float
    error: str | None = None


class DatasetInfo(BaseModel):
    source: str
    tasks: int
    rows_read: int
    duplicates_removed: int
    empty_removed: int


class LimitsInfo(BaseModel):
    default_top_k: int
    max_top_k: int
    min_task_length: int
    max_task_length: int
    default_threshold: float
    feedback_step: float
    max_adjustment: float


class EndpointInfo(BaseModel):
    method: str
    path: str
    description: str


class MetaResponse(BaseModel):
    name: str
    version: str
    description: str
    engine: EngineInfo
    dataset: DatasetInfo
    limits: LimitsInfo
    examples: list[str]
    endpoints: list[EndpointInfo]


class ActivityStats(BaseModel):
    runs: int
    suggestions: int
    feedback: int
    relevant: int
    irrelevant: int
    avg_score: float | None
    last_run_at: str | None


class OverviewResponse(BaseModel):
    engine: EngineInfo
    dataset: DatasetInfo
    activity: ActivityStats


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: bool
    engine: EngineInfo


# -------------------------------------------------------------------- legacy
class LegacySuggestionRequest(BaseModel):
    task: str
    top_k: int = 3
    threshold: float = 0.4


class LegacySuggestionResponse(BaseModel):
    suggestions: list[str]
    message: str | None = None


class LegacyFeedbackRequest(BaseModel):
    original_task: str
    suggested_task: str
    feedback_type: str


class LegacyPairStat(BaseModel):
    task_pair: str
    count: int


class LegacyFeedbackStats(BaseModel):
    total_feedback: int
    relevant_count: int
    irrelevant_count: int
    top_feedback_pairs: list[LegacyPairStat]


# -------------------------------------------------------------------- auth
class UserCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserOut(BaseModel):
    id: int
    email: str
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: int | None = None


# ----------------------------------------------------------------- projects
class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=1000)


class ProjectOut(BaseModel):
    id: int
    user_id: int
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
    task_count: int = 0


# ------------------------------------------------------------------- tasks
class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=300)
    status: Literal["todo", "in_progress", "done"] = "todo"
    priority: Literal["low", "medium", "high"] = "medium"
    due_date: str | None = None
    parent_task_id: int | None = None


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=300)
    status: Literal["todo", "in_progress", "done"] | None = None
    priority: Literal["low", "medium", "high"] | None = None
    due_date: str | None = None
    parent_task_id: int | None = None


class TaskOut(BaseModel):
    id: int
    project_id: int
    parent_task_id: int | None
    title: str
    status: str
    priority: str
    due_date: str | None
    source: str
    engine_score: float | None
    created_at: datetime
    updated_at: datetime
    subtask_count: int = 0


# ---------------------------------------------------------------- subtasks
class SubtaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=300)
    status: Literal["todo", "in_progress", "done"] = "todo"
    source: Literal["manual", "engine"] = "manual"
    engine_score: float | None = None


class SubtaskOut(BaseModel):
    id: int
    task_id: int
    title: str
    status: str
    source: str
    engine_score: float | None
    created_at: datetime
    updated_at: datetime


# ------------------------------------------------------- engine-to-task
class EngineSuggestionToTask(BaseModel):
    """Convert an engine suggestion into a task/subtask."""

    suggestion_task: str = Field(min_length=1, max_length=300)
    score: float
    as_subtask_of: int | None = None  # task id to attach as subtask

    
class SubtaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=300)
    status: Literal["todo", "in_progress", "done"] | None = None
    source: Literal["manual", "engine"] | None = None
    engine_score: float | None = None