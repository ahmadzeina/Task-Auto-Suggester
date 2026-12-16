import { ExternalIcon, InfoIcon, LayersIcon, SparklesIcon } from "../components/Icons";
import { ErrorBanner, SkeletonList } from "../components/States";
import { formatNumber } from "../lib/format";
import { useWorkspace } from "../state/WorkspaceProvider";

const PIPELINE = [
  {
    step: "01",
    title: "Preprocess",
    body: "spaCy lemmatises the task, removes stop words and punctuation, and falls back to the normalised text when nothing remains.",
  },
  {
    step: "02",
    title: "Embed",
    body: "A Sentence-Transformer (all-MiniLM-L6-v2, 384 dimensions) turns every corpus task and the query into a vector.",
  },
  {
    step: "03",
    title: "Compare",
    body: "Cosine similarity is computed between the query and each indexed task. Vectors are normalised, so the dot product is the cosine.",
  },
  {
    step: "04",
    title: "Adjust & rank",
    body: "Feedback deltas are added per task/subtask pair, the threshold is applied, and results are sorted by score with deterministic tie-breaking.",
  },
];

export function AboutPage() {
  const { meta, metaError } = useWorkspace();

  return (
    <div className="page">
      <header className="masthead simple">
        <div>
          <p className="eyebrow">About the engine</p>
          <h1>
            A retrieval engine, <em>explained</em>.
          </h1>
          <p className="lede">
            This describes the implementation in this repository, including its limits. Nothing here
            is projected or planned functionality.
          </p>
        </div>
        <div className="masthead-aside">
          {meta ? (
            <span className={`badge ${meta.engine.ready ? "badge-positive" : "badge-warning"}`}>
              <span className={`status-dot ${meta.engine.ready ? "ok" : "warn"}`} aria-hidden="true" />
              {meta.engine.ready ? "Engine ready" : "Engine unavailable"}
            </span>
          ) : (
            <span className="badge">Connecting…</span>
          )}
        </div>
      </header>

      {metaError ? <ErrorBanner message={metaError} /> : null}

      {!meta && !metaError ? (
        <section className="panel">
          <SkeletonList rows={3} />
        </section>
      ) : null}

      {meta ? (
        <>
          <section className="panel">
            <div className="panel-head">
              <div>
                <h2 className="panel-title">Recommendation pipeline</h2>
                <p className="panel-sub">Semantic retrieval over the task corpus</p>
              </div>
              <span className="badge">
                <LayersIcon size={12} /> cosine similarity
              </span>
            </div>
            <ol className="pipeline">
              {PIPELINE.map((item) => (
                <li key={item.step}>
                  <span className="pipeline-step">{item.step}</span>
                  <h3>{item.title}</h3>
                  <p>{item.body}</p>
                </li>
              ))}
            </ol>
            <p className="note" style={{ marginTop: 18 }}>
              Scores are clamped to 0–1 after adjustments. A pair whose exact task matches the query
              is not returned as its own subtask. Feedback changes the score of that pair only; it
              never retrains the model.
            </p>
          </section>

          <div className="two-column">
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">Engine</h2>
                  <p className="panel-sub">Loaded at API startup</p>
                </div>
              </div>
              <dl className="definition-list">
                <div>
                  <dt>Model</dt>
                  <dd>{meta.engine.model}</dd>
                </div>
                <div>
                  <dt>Embedding dimensions</dt>
                  <dd>{formatNumber(meta.engine.embedding_dim)}</dd>
                </div>
                <div>
                  <dt>Preprocessing</dt>
                  <dd>{meta.engine.preprocessing || "—"}</dd>
                </div>
                <div>
                  <dt>Load time</dt>
                  <dd>{meta.engine.load_seconds ? `${meta.engine.load_seconds}s` : "—"}</dd>
                </div>
                {meta.engine.error ? (
                  <div>
                    <dt>Error</dt>
                    <dd>{meta.engine.error}</dd>
                  </div>
                ) : null}
              </dl>
            </section>

            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">Dataset</h2>
                  <p className="panel-sub">Indexed project-management tasks</p>
                </div>
                <span className="badge">
                  <SparklesIcon size={12} /> {formatNumber(meta.dataset.tasks)} tasks
                </span>
              </div>
              <dl className="definition-list">
                <div>
                  <dt>Rows read</dt>
                  <dd>{formatNumber(meta.dataset.rows_read)}</dd>
                </div>
                <div>
                  <dt>Duplicate rows removed</dt>
                  <dd>{formatNumber(meta.dataset.duplicates_removed)}</dd>
                </div>
                <div>
                  <dt>Blank rows removed</dt>
                  <dd>{formatNumber(meta.dataset.empty_removed)}</dd>
                </div>
                <div>
                  <dt>Source</dt>
                  <dd className="mono">{meta.dataset.source.split(/[\\/]/).pop()}</dd>
                </div>
              </dl>
            </section>
          </div>

          <div className="two-column">
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">Configuration</h2>
                  <p className="panel-sub">Defaults and limits enforced by the API</p>
                </div>
              </div>
              <dl className="definition-list">
                <div>
                  <dt>Default suggestions</dt>
                  <dd>{meta.limits.default_top_k}</dd>
                </div>
                <div>
                  <dt>Maximum suggestions</dt>
                  <dd>{meta.limits.max_top_k}</dd>
                </div>
                <div>
                  <dt>Default threshold</dt>
                  <dd>{meta.limits.default_threshold.toFixed(2)}</dd>
                </div>
                <div>
                  <dt>Feedback step</dt>
                  <dd>±{meta.limits.feedback_step.toFixed(2)} per rating</dd>
                </div>
                <div>
                  <dt>Adjustment cap</dt>
                  <dd>±{meta.limits.max_adjustment.toFixed(2)} per pair</dd>
                </div>
                <div>
                  <dt>Task length</dt>
                  <dd>
                    {meta.limits.min_task_length}–{meta.limits.max_task_length} characters
                  </dd>
                </div>
              </dl>
            </section>

            <section className="panel">
              <div className="panel-head">
                <div>
                  <h2 className="panel-title">API</h2>
                  <p className="panel-sub">Documented with OpenAPI at /docs</p>
                </div>
                <a className="link" href="/docs" target="_blank" rel="noreferrer">
                  Open docs <ExternalIcon size={13} />
                </a>
              </div>
              <ul className="endpoint-list">
                {meta.endpoints.map((endpoint) => (
                  <li key={`${endpoint.method}-${endpoint.path}`}>
                    <span className={`method ${endpoint.method.toLowerCase()}`}>
                      {endpoint.method}
                    </span>
                    <code>{endpoint.path}</code>
                    <span className="endpoint-description">{endpoint.description}</span>
                  </li>
                ))}
              </ul>
            </section>
          </div>

          <section className="panel">
            <div className="panel-head">
              <div>
                <h2 className="panel-title">Scope and limitations</h2>
                <p className="panel-sub">Verified against the source code</p>
              </div>
            </div>
            <ul className="notes-list">
              <li>
                <InfoIcon size={15} />
                <p>
                  K-Means clustering lives in <code>backend/tools/cluster_tasks.py</code> as an
                  offline analysis tool. The live recommendation path does not use clusters.
                </p>
              </li>
              <li>
                <InfoIcon size={15} />
                <p>
                  Feedback affects scores through stored pair adjustments. There is no learned
                  ranker and no model training loop.
                </p>
              </li>
              <li>
                <InfoIcon size={15} />
                <p>
                  The dataset is a synthetic corpus of project-management tasks (see{" "}
                  <code>docs/legacy/dataset-prompt.txt</code>); results are only as good as its
                  coverage.
                </p>
              </li>
            </ul>
          </section>
        </>
      ) : null}
    </div>
  );
}
