import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../api/client";
import {
  ChartIcon,
  CheckIcon,
  GaugeIcon,
  RefreshIcon,
  ThumbsDownIcon,
  ThumbsUpIcon,
} from "../components/Icons";
import { EmptyState, ErrorBanner, SkeletonList } from "../components/States";
import { formatDate, formatDelta, formatNumber, formatPercent } from "../lib/format";
import { useWorkspace } from "../state/WorkspaceProvider";
import type { FeedbackEntry, FeedbackStats, OverviewResponse } from "../types";

export function InsightsPage() {
  const { meta } = useWorkspace();
  const [stats, setStats] = useState<FeedbackStats | null>(null);
  const [recent, setRecent] = useState<FeedbackEntry[]>([]);
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statsResponse, recentResponse, overviewResponse] = await Promise.all([
        api.feedbackStats(),
        api.recentFeedback(8),
        api.overview(),
      ]);
      setStats(statsResponse);
      setRecent(recentResponse);
      setOverview(overviewResponse);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const adjustmentCap = meta?.limits.max_adjustment ?? 0.2;

  return (
    <div className="page">
      <header className="masthead simple">
        <div>
          <p className="eyebrow">Insights</p>
          <h1>
            What the feedback <em>changes</em>.
          </h1>
          <p className="lede">
            Ratings are stored permanently and nudge the score of the exact task/subtask pair they
            were given for. There is no model training loop.
          </p>
        </div>
        <div className="masthead-aside">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => void load()}
            disabled={loading}
          >
            <RefreshIcon size={14} />
            {loading && stats ? "Refreshing…" : "Refresh"}
          </button>
        </div>
      </header>

      {error ? <ErrorBanner message={error} onRetry={() => void load()} /> : null}

      {loading && !stats ? (
        <section className="panel">
          <SkeletonList rows={3} />
        </section>
      ) : stats ? (
        <>
          <section className="stat-band" aria-label="Feedback summary">
            <article className="stat">
              <div className="stat-head">
                <ChartIcon size={14} />
                <span className="stat-label">Feedback collected</span>
              </div>
              <strong className="stat-value">{formatNumber(stats.total_feedback)}</strong>
              <span className="stat-foot">
                {stats.relevant_count} useful · {stats.irrelevant_count} not useful
              </span>
            </article>
            <article className="stat">
              <div className="stat-head">
                <CheckIcon size={14} />
                <span className="stat-label">Useful rate</span>
              </div>
              <strong className="stat-value">
                {stats.total_feedback ? formatPercent(stats.useful_rate) : "—"}
              </strong>
              <span className="stat-foot">Share of ratings marked useful</span>
            </article>
            <article className="stat">
              <div className="stat-head">
                <GaugeIcon size={14} />
                <span className="stat-label">Active adjustments</span>
              </div>
              <strong className="stat-value">{formatNumber(stats.adjustments.length)}</strong>
              <span className="stat-foot">Pairs currently influencing scores</span>
            </article>
            <article className="stat">
              <div className="stat-head">
                <ThumbsUpIcon size={14} />
                <span className="stat-label">Suggestions generated</span>
              </div>
              <strong className="stat-value">
                {overview ? formatNumber(overview.activity.suggestions) : "—"}
              </strong>
              <span className="stat-foot">
                Across {overview ? formatNumber(overview.activity.runs) : "0"} saved runs
              </span>
            </article>
          </section>

          <div className="two-column">
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">Most rated pairs</h2>
                  <p className="panel-sub">Task/subtask pairs with the most feedback</p>
                </div>
              </div>
              {stats.top_feedback_pairs.length === 0 ? (
                <p className="muted-body">
                  No feedback yet. Rate a suggestion in the workspace to see pairs here.
                </p>
              ) : (
                <ul className="pair-list">
                  {stats.top_feedback_pairs.map((pair) => (
                    <li key={pair.tasks.join("||")}>
                      <div>
                        <p>{pair.suggested_task ?? pair.tasks[1] ?? pair.tasks[0]}</p>
                        <span>for “{pair.original_task ?? pair.tasks[0]}”</span>
                      </div>
                      <span className="count-pill">{pair.count}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">Score adjustments</h2>
                  <p className="panel-sub">
                    Added to cosine similarity · bars scale to the ±{adjustmentCap.toFixed(2)} cap
                  </p>
                </div>
              </div>
              {stats.adjustments.length === 0 ? (
                <p className="muted-body">Adjustments appear once feedback is submitted.</p>
              ) : (
                <ul className="adjustment-list">
                  {stats.adjustments.map((item) => (
                    <li key={item.tasks.join("||")}>
                      <div className="adjustment-head">
                        <span className="adjustment-task">
                          {item.suggested_task ?? item.tasks[1] ?? item.tasks[0]}
                        </span>
                        <span
                          className={`delta-pill ${item.delta >= 0 ? "positive" : "negative"}`}
                        >
                          {formatDelta(item.delta)}
                        </span>
                      </div>
                      <div className="adjustment-track" aria-hidden="true">
                        <span
                          className={`adjustment-fill ${item.delta >= 0 ? "positive" : "negative"}`}
                          style={{
                            width: `${Math.min(50, (Math.abs(item.delta) / adjustmentCap) * 50)}%`,
                          }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>

          <section className="panel">
            <div className="panel-head">
              <div>
                <h2 className="panel-title">Recent feedback</h2>
                <p className="panel-sub">The latest ratings and notes</p>
              </div>
            </div>
            {recent.length === 0 ? (
              <EmptyState
                icon={<ThumbsDownIcon size={20} />}
                title="No feedback yet"
                description="Use the thumbs on any suggestion to record whether it was useful. Notes are optional."
              />
            ) : (
              <ul className="feedback-list">
                {recent.map((entry) => (
                  <li key={entry.id}>
                    <span className={`feedback-badge ${entry.feedback_type}`}>
                      {entry.feedback_type === "relevant" ? (
                        <ThumbsUpIcon size={12} />
                      ) : (
                        <ThumbsDownIcon size={12} />
                      )}
                      {entry.feedback_type === "relevant" ? "Useful" : "Not useful"}
                    </span>
                    <div className="feedback-list-body">
                      <p>{entry.suggested_task}</p>
                      <span>
                        for “{entry.original_task}” · {formatDate(entry.created_at)}
                      </span>
                      {entry.comment ? <blockquote>{entry.comment}</blockquote> : null}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      ) : null}
    </div>
  );
}
