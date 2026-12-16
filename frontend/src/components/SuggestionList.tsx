import type { CSSProperties } from "react";

import { useSuggestionFeedback } from "../hooks/useSuggestionFeedback";
import { formatDelta, formatNumber, formatPercent } from "../lib/format";
import type { WorkspaceResult } from "../state/WorkspaceProvider";
import type { Suggestion } from "../types";
import { CheckIcon, SearchIcon, ThumbsDownIcon, ThumbsUpIcon } from "./Icons";
import { Spinner } from "./States";

const GAUGE_RADIUS = 19;
const GAUGE_CIRCUMFERENCE = 2 * Math.PI * GAUGE_RADIUS;

function matchLabel(score: number): { label: string; low: boolean } {
  if (score >= 0.8) return { label: "Excellent", low: false };
  if (score >= 0.65) return { label: "Strong", low: false };
  if (score >= 0.5) return { label: "Fair", low: true };
  return { label: "Loose", low: true };
}

function ScoreGauge({ percent }: { percent: number }) {
  const clamped = Math.max(0, Math.min(100, percent));
  const dash = (clamped / 100) * GAUGE_CIRCUMFERENCE;

  return (
    <span className="gauge" role="img" aria-label={`Match score ${percent} percent`}>
      <svg viewBox="0 0 46 46">
        <circle className="gauge-track" cx="23" cy="23" r={GAUGE_RADIUS} />
        <circle
          className="gauge-arc"
          cx="23"
          cy="23"
          r={GAUGE_RADIUS}
          strokeDasharray={`${dash} ${GAUGE_CIRCUMFERENCE - dash}`}
        />
      </svg>
      <span className="gauge-value">
        {percent}
        <span>%</span>
      </span>
    </span>
  );
}

interface RowProps {
  suggestion: Suggestion;
  total: number;
  index: number;
  query: string;
  runId: number | null;
  onFeedbackSaved: () => void;
}

function SuggestionRow({ suggestion, total, index, query, runId, onFeedbackSaved }: RowProps) {
  const feedback = useSuggestionFeedback({
    query,
    runId,
    suggestion,
    onSaved: onFeedbackSaved,
  });
  const percent = Math.round(suggestion.score * 100);
  const isTop = suggestion.rank === 1;
  const match = matchLabel(suggestion.score);
  const delay = `${Math.min(index, 8) * 40}ms`;

  return (
    <li
      className={`suggestion${isTop ? " is-top" : ""}`}
      style={{ "--delay": delay } as CSSProperties}
    >
      <span className="rank-index" aria-hidden="true">
        <span className="rank-hash">#</span>
        {String(suggestion.rank).padStart(2, "0")}
      </span>

      <div className="suggestion-body">
        <div className="suggestion-title-row">
          <p className="suggestion-task">{suggestion.task}</p>
          {isTop ? (
            <span className="match-tag">Top match</span>
          ) : (
            <span className={`match-tag${match.low ? " tone-low" : ""}`}>
              {match.label}
            </span>
          )}
        </div>

        <div className="score-track" aria-hidden="true">
          <span
            className="score-fill"
            style={{ width: `${Math.max(percent, 2)}%`, "--delay": delay } as CSSProperties}
          />
        </div>

        <div className="suggestion-meta">
          <span className="mono">cosine {suggestion.base_score.toFixed(3)}</span>
          <span className="meta-dot" />
          <span>
            rank {suggestion.rank} of {total}
          </span>
          {suggestion.adjustment !== 0 ? (
            <>
              <span className="meta-dot" />
              <span
                className={`delta-pill ${suggestion.adjustment > 0 ? "positive" : "negative"}`}
              >
                feedback {formatDelta(suggestion.adjustment)}
              </span>
            </>
          ) : null}
        </div>
      </div>

      <div className="suggestion-side">
        <ScoreGauge percent={percent} />
        {feedback.saved ? (
          <span
            className={`feedback-saved ${feedback.saved.type}`}
            aria-label={`Saved as ${feedback.saved.type === "relevant" ? "useful" : "not useful"}`}
          >
            <CheckIcon size={12} />
            {feedback.saved.type === "relevant" ? "Useful" : "Not useful"}
            {feedback.saved.adjustment !== null ? (
              <span className="feedback-saved-delta">{formatDelta(feedback.saved.adjustment)}</span>
            ) : null}
            <button type="button" className="link-button" onClick={feedback.reopen}>
              Change
            </button>
          </span>
        ) : (
          <div className="feedback-actions">
            <button
              type="button"
              className={`icon-btn${feedback.open && feedback.choice === "relevant" ? " is-selected-positive" : ""}`}
              aria-label="Mark this suggestion as useful"
              aria-pressed={feedback.open && feedback.choice === "relevant"}
              title="Useful suggestion"
              onClick={() => feedback.start("relevant")}
            >
              <ThumbsUpIcon size={15} />
            </button>
            <button
              type="button"
              className={`icon-btn${feedback.open && feedback.choice === "irrelevant" ? " is-selected-negative" : ""}`}
              aria-label="Mark this suggestion as not useful"
              aria-pressed={feedback.open && feedback.choice === "irrelevant"}
              title="Not a useful suggestion"
              onClick={() => feedback.start("irrelevant")}
            >
              <ThumbsDownIcon size={15} />
            </button>
          </div>
        )}
      </div>

      {feedback.open ? (
        <div className="feedback-panel">
          <label htmlFor={`feedback-note-${suggestion.rank}`}>
            {feedback.choice === "relevant"
              ? "What makes this subtask useful?"
              : "Why is this subtask off target?"}
          </label>
          <textarea
            id={`feedback-note-${suggestion.rank}`}
            rows={2}
            maxLength={500}
            value={feedback.comment}
            placeholder="Add a note for future reference (optional)"
            onChange={(event) => feedback.setComment(event.target.value)}
          />
          {feedback.error ? <p className="field-error">{feedback.error}</p> : null}
          <div className="feedback-panel-actions">
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={feedback.cancel}
              disabled={feedback.saving}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => void feedback.save()}
              disabled={feedback.saving}
            >
              {feedback.saving ? <Spinner size={13} /> : null}
              {feedback.saving ? "Saving…" : "Save feedback"}
            </button>
          </div>
        </div>
      ) : null}
    </li>
  );
}

interface SuggestionListProps {
  result: WorkspaceResult;
  onLowerThreshold: () => void;
  onFeedbackSaved: () => void;
}

export function SuggestionList({
  result,
  onLowerThreshold,
  onFeedbackSaved,
}: SuggestionListProps) {
  const { suggestions, query, threshold, meta, runId, message } = result;
  const average = suggestions.length
    ? suggestions.reduce((total, suggestion) => total + suggestion.score, 0) / suggestions.length
    : 0;
  const lowerThreshold = Math.max(0.1, Math.round((threshold - 0.1) * 100) / 100);
  const count = suggestions.length;

  return (
    <section className="results" aria-live="polite" aria-labelledby="results-title">
      <div className="results-head">
        <div>
          <p className="eyebrow">{count === 0 ? "No match" : "Ranked by similarity"}</p>
          <h2 className="results-title" id="results-title">
            {count === 0
              ? "Nothing cleared the threshold"
              : count === 1
                ? "1 subtask worth considering"
                : `${count} subtasks worth considering`}
          </h2>
          <p className="results-sub">
            <span className="results-query mono">“{query}”</span>
            <span className="sep" />
            <span>threshold {threshold.toFixed(2)}</span>
            {meta ? (
              <>
                <span className="sep" />
                <span>{formatNumber(meta.candidates_considered)} candidates</span>
                <span className="sep" />
                <span>{Math.round(meta.latency_ms)} ms</span>
              </>
            ) : (
              <>
                <span className="sep" />
                <span>saved run</span>
              </>
            )}
          </p>
        </div>
        {count > 0 ? (
          <div className="results-metric">
            <span>Average match</span>
            <strong>{formatPercent(average, 1)}</strong>
          </div>
        ) : null}
      </div>

      {count === 0 ? (
        <div className="no-results">
          <span className="no-results-mark">
            <SearchIcon size={18} />
          </span>
          <div>
            <h3>No subtasks at this precision</h3>
            <p>{message ?? "Nothing in the corpus cleared this threshold."}</p>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={onLowerThreshold}
              disabled={threshold <= 0.1}
            >
              Lower threshold to {lowerThreshold.toFixed(2)}
            </button>
          </div>
        </div>
      ) : (
        <ol className="suggestion-list">
          {suggestions.map((suggestion, index) => (
            <SuggestionRow
              key={`${suggestion.rank}-${suggestion.task}`}
              suggestion={suggestion}
              total={count}
              index={index}
              query={query}
              runId={runId}
              onFeedbackSaved={onFeedbackSaved}
            />
          ))}
        </ol>
      )}
    </section>
  );
}
