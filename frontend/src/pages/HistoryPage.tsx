import { useCallback, useEffect, useState } from "react";

import { api, errorMessage } from "../api/client";
import { ChevronDownIcon, ClockIcon } from "../components/Icons";
import { EmptyState, ErrorBanner, SkeletonList } from "../components/States";
import { formatDate, formatNumber, formatPercent } from "../lib/format";
import type { RunDetail, RunSummary } from "../types";

const PAGE_SIZE = 10;

interface HistoryPageProps {
  onOpenRun: (runId: number) => void;
}

export function HistoryPage({ onOpenRun }: HistoryPageProps) {
  const [items, setItems] = useState<RunSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [details, setDetails] = useState<Record<number, RunDetail>>({});

  const load = useCallback(async (offset: number) => {
    if (offset === 0) {
      setLoading(true);
    } else {
      setLoadingMore(true);
    }
    setError(null);
    try {
      const page = await api.history(PAGE_SIZE, offset);
      setItems((current) => (offset === 0 ? page.items : [...current, ...page.items]));
      setTotal(page.total);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }, []);

  useEffect(() => {
    void load(0);
  }, [load]);

  const toggle = async (runId: number) => {
    if (expanded === runId) {
      setExpanded(null);
      return;
    }
    setExpanded(runId);
    if (!details[runId]) {
      try {
        const detail = await api.run(runId);
        setDetails((current) => ({ ...current, [runId]: detail }));
      } catch (cause) {
        setError(errorMessage(cause));
      }
    }
  };

  return (
    <div className="page">
      <header className="masthead simple">
        <div>
          <p className="eyebrow">History</p>
          <h1>
            Every set, <em>kept</em>.
          </h1>
          <p className="lede">
            Each run is stored with its exact ranking, threshold and scores, so a result you saw
            yesterday is still here today.
          </p>
        </div>
        <div className="masthead-aside">
          <dl className="spec">
            <div>
              <dt>Saved runs</dt>
              <dd>{formatNumber(total)}</dd>
            </div>
            <div>
              <dt>Order</dt>
              <dd>Newest first</dd>
            </div>
          </dl>
        </div>
      </header>

      {error ? <ErrorBanner message={error} onRetry={() => void load(0)} /> : null}

      {loading ? (
        <section className="panel">
          <SkeletonList rows={4} />
        </section>
      ) : items.length === 0 ? (
        <section className="panel">
          <EmptyState
            icon={<ClockIcon size={21} />}
            title="No recommendation history yet"
            description="Generate your first set of subtasks and it will be saved here automatically, with its full ranking."
          >
            <a className="btn btn-primary" href="#/workspace">
              Open the workspace
            </a>
          </EmptyState>
        </section>
      ) : (
        <section className="ledger" aria-label="Saved recommendation sets">
          <ul className="history-list">
            {items.map((run) => {
              const detail = details[run.run_id];
              const isOpen = expanded === run.run_id;
              return (
                <li key={run.run_id} className={`history-item${isOpen ? " is-open" : ""}`}>
                  <button
                    type="button"
                    className="history-toggle"
                    onClick={() => void toggle(run.run_id)}
                    aria-expanded={isOpen}
                  >
                    <span className="run-id">#{String(run.run_id).padStart(3, "0")}</span>
                    <span className="history-main">
                      <span className="history-task">{run.task}</span>
                      <span className="history-meta">
                        {formatDate(run.created_at)} · threshold {run.threshold.toFixed(2)}
                        {run.avg_score !== null ? ` · avg ${formatPercent(run.avg_score, 1)}` : ""}
                      </span>
                    </span>
                    <span className="history-side">
                      <span className={`result-pill${run.result_count === 0 ? " is-empty" : ""}`}>
                        {run.result_count} {run.result_count === 1 ? "result" : "results"}
                      </span>
                    </span>
                    <ChevronDownIcon
                      size={15}
                      className={`chevron${isOpen ? " is-open" : ""}`}
                    />
                  </button>

                  {isOpen ? (
                    <div className="history-detail">
                      {detail ? (
                        detail.suggestions.length > 0 ? (
                          <ol className="history-suggestions">
                            {detail.suggestions.map((suggestion) => (
                              <li key={suggestion.rank}>
                                <span className="history-rank">{suggestion.rank}</span>
                                <span className="history-suggestion">
                                  <span className="history-suggestion-task">{suggestion.task}</span>
                                  <span className="history-score-track" aria-hidden="true">
                                    <span
                                      className="history-score-fill"
                                      style={{ width: `${Math.round(suggestion.score * 100)}%` }}
                                    />
                                  </span>
                                </span>
                                <span className="history-score">
                                  {formatPercent(suggestion.score)}
                                </span>
                              </li>
                            ))}
                          </ol>
                        ) : (
                          <p className="history-empty">
                            This run returned no matches above its threshold.
                          </p>
                        )
                      ) : (
                        <SkeletonList rows={2} />
                      )}
                      <div className="history-actions">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => onOpenRun(run.run_id)}
                        >
                          Open in workspace
                        </button>
                      </div>
                    </div>
                  ) : null}
                </li>
              );
            })}
          </ul>

          {items.length < total ? (
            <div className="load-more">
              <button
                type="button"
                className="btn btn-quiet btn-sm"
                onClick={() => void load(items.length)}
                disabled={loadingMore}
              >
                {loadingMore ? "Loading…" : `Load ${Math.min(PAGE_SIZE, total - items.length)} more`}
              </button>
            </div>
          ) : null}
        </section>
      )}
    </div>
  );
}
