import { useEffect, useState } from "react";
import type { CSSProperties, KeyboardEvent } from "react";

import type { WorkspaceForm } from "../state/WorkspaceProvider";
import { ArrowUpRightIcon, MinusIcon, PlusIcon, SparklesIcon } from "./Icons";
import { Spinner } from "./States";

interface ComposerProps {
  form: WorkspaceForm;
  onChange: (update: Partial<WorkspaceForm>) => void;
  onSubmit: () => void;
  loading: boolean;
  examples: string[];
  maxTopK: number;
  animatePlaceholder?: boolean;
}

const MIN_THRESHOLD = 0.2;
const MAX_THRESHOLD = 0.9;

const DEFAULT_PLACEHOLDER = "Prepare the quarterly release for the mobile app…";
const DEMO_PLACEHOLDER = "Prepare the quarterly release…";

// --- TUNING: boot typing speed (larger = slower = easier to notice) ---
const BOOT_START_DELAY_MS = 1400;   // was 800
const TYPE_INTERVAL_MS = 38;        // was 22  (slower typing)
const HOLD_AFTER_TYPE_MS = 150;     // was 80  (longer pause before delete)
const DELETE_INTERVAL_MS = 16;      // was 12  (slower deletion)

function thresholdDescriptor(value: number): string {
  if (value <= 0.35) return "Broad";
  if (value <= 0.55) return "Balanced";
  if (value <= 0.75) return "Strict";
  return "Very strict";
}

export function Composer({
  form,
  onChange,
  onSubmit,
  loading,
  examples,
  maxTopK,
  animatePlaceholder = false,
}: ComposerProps) {
  const [bootText, setBootText] = useState<string | null>(null);

  useEffect(() => {
    if (!animatePlaceholder) {
      setBootText(null);
      return;
    }
    try {
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        setBootText(null);
        return;
      }
    } catch {
      /* ignore */
    }

    setBootText("");
    let cancelled = false;
    const timeouts: number[] = [];

    timeouts.push(
      window.setTimeout(() => {
        let i = 0;
        const typeNext = () => {
          if (cancelled) return;
          i += 1;
          setBootText(DEMO_PLACEHOLDER.slice(0, i));
          if (i < DEMO_PLACEHOLDER.length) {
            timeouts.push(window.setTimeout(typeNext, TYPE_INTERVAL_MS));
          } else {
            timeouts.push(
              window.setTimeout(() => {
                let j = DEMO_PLACEHOLDER.length;
                const deleteNext = () => {
                  if (cancelled) return;
                  j -= 1;
                  setBootText(DEMO_PLACEHOLDER.slice(0, j));
                  if (j > 0) {
                    timeouts.push(window.setTimeout(deleteNext, DELETE_INTERVAL_MS));
                  } else {
                    setBootText(null);
                  }
                };
                deleteNext();
              }, HOLD_AFTER_TYPE_MS),
            );
          }
        };
        typeNext();
      }, BOOT_START_DELAY_MS),
    );

    return () => {
      cancelled = true;
      timeouts.forEach((id) => window.clearTimeout(id));
    };
  }, [animatePlaceholder]);

  const placeholder = bootText !== null ? bootText : DEFAULT_PLACEHOLDER;

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      event.preventDefault();
      onSubmit();
    }
  };

  const fill = ((form.threshold - MIN_THRESHOLD) / (MAX_THRESHOLD - MIN_THRESHOLD)) * 100;
  const canSubmit = !loading && form.task.trim().length >= 3;

  return (
    <section className="deck" aria-labelledby="composer-title">
      <div className="deck-body">
        <div className="deck-top">
          <label className="deck-label" id="composer-title" htmlFor="task-input">
            <SparklesIcon size={14} />
            Describe the task
          </label>
          <span className="deck-count">{form.task.length}/200</span>
        </div>

        <textarea
          id="task-input"
          value={form.task}
          rows={2}
          maxLength={200}
          placeholder={placeholder}
          onChange={(event) => onChange({ task: event.target.value })}
          onKeyDown={handleKeyDown}
        />

        {examples.length > 0 ? (
          <div className="deck-examples">
            <span className="examples-label">Try</span>
            {examples.slice(0, 3).map((example) => (
              <button
                key={example}
                type="button"
                className="chip"
                onClick={() => onChange({ task: example })}
                title={example}
              >
                {example}
                <ArrowUpRightIcon size={11} />
              </button>
            ))}
          </div>
        ) : null}
      </div>

      <div className="deck-controls">
        <div className="control">
          <span className="control-label" id="count-label">
            Results
          </span>
          <div className="stepper" role="group" aria-labelledby="count-label">
            <button
              type="button"
              aria-label="Fewer suggestions"
              disabled={form.topK <= 1}
              onClick={() => onChange({ topK: Math.max(1, form.topK - 1) })}
            >
              <MinusIcon size={13} />
            </button>
            <span aria-live="polite">{form.topK}</span>
            <button
              type="button"
              aria-label="More suggestions"
              disabled={form.topK >= maxTopK}
              onClick={() => onChange({ topK: Math.min(maxTopK, form.topK + 1) })}
            >
              <PlusIcon size={13} />
            </button>
          </div>
        </div>

        <div className="control control-threshold">
          <div className="control-label">
            <span id="threshold-label">Match threshold</span>
            <span className="control-value is-accent">{form.threshold.toFixed(2)}</span>
          </div>
          <input
            type="range"
            min={MIN_THRESHOLD}
            max={MAX_THRESHOLD}
            step={0.05}
            value={form.threshold}
            aria-labelledby="threshold-label"
            aria-valuetext={`${form.threshold.toFixed(2)}, ${thresholdDescriptor(form.threshold).toLowerCase()}`}
            style={{ "--fill": `${fill}%` } as CSSProperties}
            onChange={(event) => onChange({ threshold: Number(event.target.value) })}
          />
          <div className="control-meter">
            <span className="control-descriptor">{thresholdDescriptor(form.threshold)}</span>
            <span>Stricter →</span>
          </div>
        </div>

        <button
          type="button"
          className="btn btn-primary generate"
          onClick={onSubmit}
          disabled={!canSubmit}
        >
          {loading ? <Spinner size={15} /> : <SparklesIcon size={15} />}
          {loading ? "Ranking…" : "Generate"}
        </button>
      </div>
    </section>
  );
}