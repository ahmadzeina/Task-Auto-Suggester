import { useEffect, useState } from "react";

import { api } from "../api/client";
import { Composer } from "../components/Composer";
import { CountUp } from "../components/CountUp";
import {
  ArrowRightIcon,
  CheckIcon,
  GaugeIcon,
  LayersIcon,
} from "../components/Icons";
import { ErrorBanner, SkeletonList } from "../components/States";
import { SuggestionList } from "../components/SuggestionList";
import { formatDate, formatNumber } from "../lib/format";
import { useWorkspace } from "../state/WorkspaceProvider";
import type { RunSummary } from "../types";

interface WorkspacePageProps {
  onOpenRun: (runId: number) => void;
  isBooting?: boolean;
}

export function WorkspacePage({ onOpenRun, isBooting = false }: WorkspacePageProps) {
  const { form, updateForm, submit, result, status, error, meta, overview, refreshOverview } =
    useWorkspace();
  const [recent, setRecent] = useState<RunSummary[]>([]);

  useEffect(() => {
    api
      .history(4, 0)
      .then((page) => setRecent(page.items))
      .catch(() => setRecent([]));
  }, [overview?.activity.runs]);

  const tasks = meta ? formatNumber(meta.dataset.tasks) : "the";
  const runId = (value: number) => `#${String(value).padStart(3, "0")}`;

  return (
    <div className="page">
      <header className="masthead">
        <div>
          <p className="eyebrow">Workspace</p>
          <h1>
            Find the subtasks you
            <br />
            <em>haven’t</em> written down.
          </h1>
          <p className="lede">
            Describe your task in plain language. The engine compares it against {tasks} indexed
            project tasks and returns the closest semantic matches, ranked and scored — nothing
            invented.
          </p>
        </div>
        <div className="masthead-aside">
          <dl className="spec">
            <div>
              <dt>Tasks indexed</dt>
              <dd>
                {meta ? (
                  <CountUp
                    value={meta.dataset.tasks}
                    animate={isBooting}
                    delay={1400}
                    duration={1100}
                  />
                ) : (
                  "—"
                )}
              </dd>
            </div>
            <div>
              <dt>Embedding</dt>
              <dd>
                {meta ? (
                  <>
                    <CountUp
                      value={meta.engine.embedding_dim}
                      animate={isBooting}
                      delay={1400}
                      duration={1100}
                    />{" "}
                    dimensions
                  </>
                ) : (
                  "—"
                )}
              </dd>
            </div>
            <div>
              <dt>Sets generated</dt>
              <dd>{overview ? formatNumber(overview.activity.runs) : "—"}</dd>
            </div>
          </dl>
        </div>
      </header>

      <div className="workspace-grid">
        <div className="workspace-main">
          <Composer
            form={form}
            onChange={updateForm}
            onSubmit={() => void submit()}
            loading={status === "loading"}
            examples={meta?.examples ?? []}
            maxTopK={meta?.limits.max_top_k ?? 25}
            animatePlaceholder={isBooting}
          />

          {status === "loading" ? (
            <section className="results" aria-busy="true">
              <div className="results-head">
                <div>
                  <p className="eyebrow on-violet">Working</p>
                  <h2 className="results-title">Ranking every task against yours</h2>
                  <p className="results-sub">
                    <span className="thinking">
                      <span className="thinking-dots" aria-hidden="true">
                        <i />
                        <i />
                        <i />
                      </span>
                      embedding · comparing · sorting
                    </span>
                  </p>
                </div>
              </div>
              <SkeletonList rows={4} />
            </section>
          ) : null}

          {status === "error" && error ? (
            <ErrorBanner message={error} onRetry={() => void submit()} />
          ) : null}

          {status === "success" && result ? (
            <SuggestionList
              result={result}
              onLowerThreshold={() =>
                void submit({
                  threshold: Math.max(0.1, Math.round((result.threshold - 0.1) * 100) / 100),
                })
              }
              onFeedbackSaved={refreshOverview}
            />
          ) : null}

          {status === "idle" ? (
            <section className="starter" aria-labelledby="starter-title">
              <div className="starter-inner">
                <p className="eyebrow on-violet">Nothing generated yet</p>
                <h2 id="starter-title">Write a task. Get the subtasks.</h2>
                <p>
                  Suggestions appear here as a ranked list with real match scores, the cosine
                  similarity behind each one, and a place to mark whether it helped.
                </p>
                <div className="starter-facts">
                  <div className="starter-fact">
                    <LayersIcon size={15} />
                    <span>Ranked by similarity</span>
                  </div>
                  <div className="starter-fact">
                    <GaugeIcon size={15} />
                    <span>Threshold you control</span>
                  </div>
                  <div className="starter-fact">
                    <CheckIcon size={15} />
                    <span>Feedback re-ranks pairs</span>
                  </div>
                </div>
              </div>
            </section>
          ) : null}
        </div>

        <aside className="rail" aria-label="Workspace context">
          <section className="rail-card">
            <div className="rail-head">
              <h2 className="rail-title">Recent sets</h2>
              <a className="link" href="#/history">
                All <ArrowRightIcon size={13} />
              </a>
            </div>
            {recent.length === 0 ? (
              <p className="rail-empty">
                Every set you generate is saved with its ranking and scores.
              </p>
            ) : (
              <ul className="rail-list">
                {recent.map((run) => (
                  <li className="rail-item" key={run.run_id}>
                    <button
                      type="button"
                      className="rail-run"
                      onClick={() => onOpenRun(run.run_id)}
                      title="Open this set in the workspace"
                    >
                      <span className="rail-run-index">{runId(run.run_id)}</span>
                      <span className="rail-run-body">
                        <span className="rail-run-task">{run.task}</span>
                        <span className="rail-run-meta">
                          {formatDate(run.created_at)} · {run.result_count} results
                        </span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rail-card">
            <div className="rail-head">
              <h2 className="rail-title">How ranking works</h2>
            </div>
            <ol className="steps">
              <li className="step">
                <span className="step-num">1</span>
                <p>
                  <strong>Describe</strong>
                  One task, in your own words.
                </p>
              </li>
              <li className="step">
                <span className="step-num">2</span>
                <p>
                  <strong>Compare</strong>
                  Cosine similarity across {meta ? formatNumber(meta.dataset.tasks) : "the"} tasks.
                </p>
              </li>
              <li className="step">
                <span className="step-num">3</span>
                <p>
                  <strong>Adjust</strong>
                  Threshold plus any saved pair feedback.
                </p>
              </li>
            </ol>
            <a className="rail-link" href="#/about">
              Full engine notes <ArrowRightIcon size={12} />
            </a>
          </section>

          <section className="rail-quote">
            <p>“Every score is a measured cosine similarity, adjusted only by feedback you saved.”</p>
            <span>Engine note</span>
          </section>
        </aside>
      </div>
    </div>
  );
}