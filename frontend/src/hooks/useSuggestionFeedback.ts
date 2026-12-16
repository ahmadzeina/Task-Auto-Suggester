import { useState } from "react";

import { api, errorMessage } from "../api/client";
import type { FeedbackType, Suggestion } from "../types";

interface Options {
  query: string;
  runId: number | null;
  suggestion: Suggestion;
  onSaved?: () => void;
}

export interface SavedFeedback {
  type: FeedbackType;
  adjustment: number | null;
}

export function useSuggestionFeedback({ query, runId, suggestion, onSaved }: Options) {
  const [open, setOpen] = useState(false);
  const [choice, setChoice] = useState<FeedbackType | null>(null);
  const [comment, setComment] = useState("");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState<SavedFeedback | null>(null);
  const [error, setError] = useState<string | null>(null);

  const start = (type: FeedbackType) => {
    setChoice(type);
    setOpen(true);
    setError(null);
  };

  const cancel = () => {
    setOpen(false);
    setChoice(null);
    setComment("");
    setError(null);
  };

  const save = async () => {
    if (!choice) {
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const entry = await api.submitFeedback({
        original_task: query,
        suggested_task: suggestion.task,
        feedback_type: choice,
        comment: comment.trim() ? comment.trim() : null,
        run_id: runId,
        rank: suggestion.rank,
      });
      setSaved({ type: choice, adjustment: entry.adjustment });
      setOpen(false);
      setChoice(null);
      setComment("");
      onSaved?.();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setSaving(false);
    }
  };

  const reopen = () => {
    if (saved) {
      start(saved.type);
      setSaved(null);
    }
  };

  return {
    open,
    choice,
    comment,
    setComment,
    saving,
    saved,
    error,
    start,
    cancel,
    save,
    reopen,
  };
}
