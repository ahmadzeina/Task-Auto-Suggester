"""Offline exploratory clustering of the task corpus.

This is the preserved K-Means experiment from the original project. It is an
analysis tool and is **not** part of the live recommendation path: the API
ranks tasks by cosine similarity over the full corpus, without cluster
filtering or cluster labels.

The original script had a broken import (``from collections import Counterpip``)
and wrote a 17 MB artifact containing every embedding vector. This version:

* runs from the backend directory with ``python tools/cluster_tasks.py``;
* writes a compact report (tasks, cluster assignments, keyword labels and the
  centroid matrix) that is easy to inspect;
* keeps the same preprocessing, model (all-MiniLM-L6-v2) and K-Means settings
  (10 clusters, random_state=42, n_init=10) so results stay comparable.

Usage:
    python tools/cluster_tasks.py --clusters 10
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def preprocess(text: str, nlp) -> str:
    doc = nlp(text)
    tokens = [token.lemma_.lower() for token in doc if not token.is_stop and not token.is_punct]
    return " ".join(tokens) or text.strip().lower()


def load_tasks(dataset: Path) -> list[str]:
    with dataset.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return [
            row["task"].strip()
            for row in reader
            if row.get("task") and row["task"].strip()
        ]


def label_clusters(nlp, tasks: list[str], assignments: list[int], n_clusters: int) -> dict[str, str]:
    labels: dict[str, str] = {}
    for cluster_id in range(n_clusters):
        cluster_tasks = [tasks[i] for i in range(len(tasks)) if assignments[i] == cluster_id]
        if not cluster_tasks:
            labels[str(cluster_id)] = "empty"
            continue
        doc = nlp(" ".join(cluster_tasks))
        words = [
            token.lemma_
            for token in doc
            if token.pos_ in {"NOUN", "VERB"} and not token.is_stop
        ]
        keywords = [word for word, _ in Counter(words).most_common(3)]
        labels[str(cluster_id)] = " | ".join(keywords) or "unlabeled"
    return labels


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=BACKEND_DIR / "data" / "tasks.csv",
        help="CSV file with a 'task' column (default: backend/data/tasks.csv)",
    )
    parser.add_argument("--clusters", type=int, default=10, help="Number of K-Means clusters")
    parser.add_argument(
        "--output",
        type=Path,
        default=BACKEND_DIR / "data" / "artifacts" / "cluster_report.json",
        help="Where to write the JSON report",
    )
    parser.add_argument(
        "--with-embeddings",
        action="store_true",
        help="Also store every embedding vector (large file)",
    )
    args = parser.parse_args()

    import numpy as np
    import spacy
    from sentence_transformers import SentenceTransformer
    from sklearn.cluster import KMeans

    tasks = load_tasks(args.dataset)
    if not tasks:
        raise SystemExit(f"No tasks found in {args.dataset}")

    nlp = spacy.load("en_core_web_sm")
    encoder = SentenceTransformer("all-MiniLM-L6-v2")

    processed = [preprocess(task, nlp) for task in tasks]
    embeddings = encoder.encode(processed, normalize_embeddings=True, show_progress_bar=False)

    n_clusters = max(1, min(args.clusters, len(tasks)))
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    assignments = kmeans.fit_predict(embeddings)
    labels = label_clusters(nlp, tasks, assignments.tolist(), n_clusters)

    report = {
        "model": "all-MiniLM-L6-v2",
        "dataset": str(args.dataset),
        "task_count": len(tasks),
        "n_clusters": n_clusters,
        "cluster_labels": labels,
        "cluster_sizes": dict(Counter(assignments.tolist()).most_common()),
        "tasks": [
            {"task": task, "cluster": int(cluster), "label": labels[str(int(cluster))]}
            for task, cluster in zip(tasks, assignments, strict=True)
        ],
        "centroids": np.asarray(kmeans.cluster_centers_).tolist(),
    }
    if args.with_embeddings:
        report["embeddings"] = np.asarray(embeddings).tolist()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Wrote {args.output} ({len(tasks)} tasks, {n_clusters} clusters)")
    for cluster_id, label in labels.items():
        size = int(sum(1 for assignment in assignments if assignment == int(cluster_id)))
        print(f"  cluster {cluster_id:>2} | {size:>4} tasks | {label}")


if __name__ == "__main__":
    main()
