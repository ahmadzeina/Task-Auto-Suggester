import { useEffect, useState } from "react";

import { api, errorMessage } from "../api/client";
import { ChartIcon, ClockIcon, GaugeIcon, SparklesIcon } from "../components/Icons";
import { ErrorBanner, SkeletonList } from "../components/States";
import { formatDate, formatNumber, formatPercent } from "../lib/format";
import type { HistoryPage, OverviewResponse } from "../types";

interface DashboardPageProps {
  onNavigate: (page: string) => void;
}

export function DashboardPage({ onNavigate }: DashboardPageProps) {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [recent, setRecent] = useState<HistoryPage | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      setLoading(true);
      setError(null);
      try {
        const [o, h] = await Promise.all([api.overview(), api.history(5, 0)]);
        if (cancelled) return;
        setOverview(o);
        setRecent(h);
      } catch (cause) {
        if (!cancelled) setError(errorMessage(cause));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const activity = overview?.activity;

  return (
    <div className="page">
      <header className="masthead simple">
        <div>
          <p className="eyebrow">Overview</p>
          <h1>
            Everything at a <em>glance</em>.
          </h1>
          <p className="lede">
            Engine health, activity totals and the latest saved runs — all in one place.
          </p>
        </div>
        <div className="masthead-aside">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onNavigate("/workspace")}
          >
            <SparklesIcon size={14} /> Generate subtasks
          </button>
        </div>
      </header>

      {error ? <ErrorBanner message={error} /> : null}

      {loading && !overview ? (
        <section className="panel">
          <SkeletonList rows={3} />
        </section>
      ) : overview ? (
        <>
          <section className="stat-band" aria-label="Activity">
            <article className="stat">
              <div className="stat-head">
                <SparklesIcon size={14} />
                <span className="stat-label">Saved runs</span>
              </div>
              <strong className="stat-value">{formatNumber(activity?.runs ?? 0)}</strong>
              <span className="stat-foot">
                {activity?.last_run_at ? `Last ${formatDate(activity.last_run_at)}` : "No runs yet"}
              </span>
            </article>
            <article className="stat">
              <div className="stat-head">
                <ChartIcon size={14} />
                <span className="stat-label">Suggestions</span>
              </div>
              <strong className="stat-value">{formatNumber(activity?.suggestions ?? 0)}</strong>
              <span className="stat-foot">Total returned to you</span>
            </article>
            <article className="stat">
              <div className="stat-head">
                <GaugeIcon size={14} />
                <span className="stat-label">Average score</span>
              </div>
              <strong className="stat-value">
                {activity?.avg_score != null ? formatPercent(activity.avg_score, 1) : "—"}
              </strong>
              <span className="stat-foot">Across all saved runs</span>
            </article>
            <article className="stat">
              <div className="stat-head">
                <ClockIcon size={14} />
                <span className="stat-label">Feedback</span>
              </div>
              <strong className="stat-value">{formatNumber(activity?.feedback ?? 0)}</strong>
              <span className="stat-foot">
                {activity ? `${activity.relevant} useful · ${activity.irrelevant} not` : "—"}
              </span>
            </article>
          </section>

          <div className="two-column">
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">Engine</h2>
                  <p className="panel-sub">Live status from the backend</p>
                </div>
              </div>
              <dl className="definition-list">
                <div>
                  <dt>Status</dt>
                  <dd>
                    <span
                      className={`badge ${overview.engine.ready ? "badge-positive" : "badge-warning"}`}
                    >
                      <span
                        className={`status-dot ${overview.engine.ready ? "ok" : "warn"}`}
                        aria-hidden="true"
                      />
                      {overview.engine.ready ? "Ready" : "Unavailable"}
                    </span>
                  </dd>
                </div>
                <div>
                  <dt>Model</dt>
                  <dd>{overview.engine.model}</dd>
                </div>
                <div>
                  <dt>Indexed tasks</dt>
                  <dd>{formatNumber(overview.engine.tasks_indexed)}</dd>
                </div>
                <div>
                  <dt>Embedding dim</dt>
                  <dd>{formatNumber(overview.engine.embedding_dim)}</dd>
                </div>
              </dl>
            </section>

            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">Recent runs</h2>
                  <p className="panel-sub">Last five saved sets</p>
                </div>
                <button
                  type="button"
                  className="link"
                  onClick={() => onNavigate("/history")}
                >
                  Open history
                </button>
              </div>
              {recent && recent.items.length > 0 ? (
                <ul className="pair-list">
                  {recent.items.map((run) => (
                    <li key={run.run_id}>
                      <div>
                        <p>{run.task}</p>
                        <span>
                          {formatDate(run.created_at)} · {run.result_count} results
                        </span>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted-body">No runs yet. Generate subtasks in the workspace.</p>
              )}
            </section>
          </div>

          <section className="panel">
            <div className="panel-head">
              <div>
                <h2 className="panel-title">Dataset</h2>
                <p className="panel-sub">The corpus powering suggestions</p>
              </div>
            </div>
            <dl className="definition-list">
              <div>
                <dt>Indexed tasks</dt>
                <dd>{formatNumber(overview.dataset.tasks)}</dd>
              </div>
              <div>
                <dt>Rows read</dt>
                <dd>{formatNumber(overview.dataset.rows_read)}</dd>
              </div>
              <div>
                <dt>Duplicates removed</dt>
                <dd>{formatNumber(overview.dataset.duplicates_removed)}</dd>
              </div>
              <div>
                <dt>Blank rows removed</dt>
                <dd>{formatNumber(overview.dataset.empty_removed)}</dd>
              </div>
            </dl>
          </section>
        </>
      ) : null}
    </div>
  );
}