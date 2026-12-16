from __future__ import annotations

from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


def test_health_reports_ready_engine(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] is True
    assert body["engine"]["ready"] is True
    assert body["engine"]["tasks_indexed"] > 0


def test_suggestions_return_ranked_results_and_save_history(client: TestClient):
    response = client.post(
        "/api/v1/suggestions",
        json={"task": "Implement user API", "top_k": 3, "threshold": 0.3},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["run_id"] is not None
    assert body["query"] == "Implement user API"
    assert 0 < len(body["suggestions"]) <= 3
    scores = [item["score"] for item in body["suggestions"]]
    assert scores == sorted(scores, reverse=True)
    assert body["meta"]["tasks_indexed"] > 0
    assert body["meta"]["model"]

    history = client.get("/api/v1/history").json()
    assert history["total"] == 1
    assert history["items"][0]["run_id"] == body["run_id"]
    assert history["items"][0]["preview"]

    detail = client.get(f"/api/v1/history/{body['run_id']}")
    assert detail.status_code == 200
    assert len(detail.json()["suggestions"]) == len(body["suggestions"])


def test_suggestions_validation_errors_use_error_envelope(client: TestClient):
    cases = [
        {"task": "a", "top_k": 3, "threshold": 0.4},
        {"task": "   ", "top_k": 3, "threshold": 0.4},
        {"task": "Valid task", "top_k": 0, "threshold": 0.4},
        {"task": "Valid task", "top_k": 3, "threshold": 2},
        {"task": "Valid task", "top_k": 3, "threshold": 0.4, "unexpected": True},
    ]
    for payload in cases:
        response = client.post("/api/v1/suggestions", json=payload)
        assert response.status_code == 422, payload
        body = response.json()
        assert body["error"]["code"] == "validation_error"
        assert body["error"]["details"]


def test_no_match_scenario_returns_message(client: TestClient):
    response = client.post(
        "/api/v1/suggestions",
        json={"task": "Implement user API", "top_k": 5, "threshold": 0.99},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["suggestions"] == []
    assert "threshold" in body["message"].lower()


def test_feedback_is_persisted_and_adjusts_scores(client: TestClient):
    suggestion = client.post(
        "/api/v1/suggestions",
        json={"task": "Implement user API", "top_k": 3, "threshold": 0.2},
    ).json()
    run_id = suggestion["run_id"]
    target = suggestion["suggestions"][0]

    created = client.post(
        "/api/v1/feedback",
        json={
            "original_task": "Implement user API",
            "suggested_task": target["task"],
            "feedback_type": "relevant",
            "comment": "Exactly what I needed",
            "run_id": run_id,
            "rank": target["rank"],
        },
    )
    assert created.status_code == 201
    assert created.json()["comment"] == "Exactly what I needed"

    stats = client.get("/api/v1/feedback/stats").json()
    assert stats["total_feedback"] == 1
    assert stats["relevant_count"] == 1
    assert stats["useful_rate"] == 1.0
    assert stats["top_feedback_pairs"][0]["count"] == 1
    assert stats["adjustments"][0]["delta"] == 0.05

    after = client.post(
        "/api/v1/suggestions",
        json={"task": "Implement user API", "top_k": 3, "threshold": 0.2},
    ).json()
    adjusted = [item for item in after["suggestions"] if item["task"] == target["task"]]
    if adjusted:
        assert adjusted[0]["adjustment"] == 0.05

    recent = client.get("/api/v1/feedback").json()
    assert recent[0]["suggested_task"] == target["task"]


def test_invalid_feedback_type_is_rejected(client: TestClient):
    response = client.post(
        "/api/v1/feedback",
        json={
            "original_task": "Task A",
            "suggested_task": "Task B",
            "feedback_type": "maybe",
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_unknown_history_run_returns_404(client: TestClient):
    response = client.get("/api/v1/history/9999")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_meta_and_overview(client: TestClient):
    meta = client.get("/api/v1/meta").json()
    assert meta["engine"]["ready"] is True
    assert meta["limits"]["max_top_k"] >= 1
    assert meta["examples"]

    overview = client.get("/api/v1/overview").json()
    assert overview["activity"]["runs"] == 0
    assert overview["dataset"]["tasks"] > 0


def test_legacy_endpoints_keep_original_shapes(client: TestClient):
    response = client.post(
        "/suggest-tasks", json={"task": "Implement user API", "top_k": 3, "threshold": 0.3}
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) <= {"suggestions", "message"}
    assert all(isinstance(item, str) for item in body["suggestions"])

    feedback = client.post(
        "/submit-feedback",
        json={
            "original_task": "Implement user API",
            "suggested_task": body["suggestions"][0],
            "feedback_type": "irrelevant",
        },
    )
    assert feedback.status_code == 200
    assert feedback.json()["message"] == "Feedback submitted successfully."

    stats = client.get("/feedback-stats").json()
    assert stats["total_feedback"] == 1
    assert stats["irrelevant_count"] == 1
    assert "task_pair" in stats["top_feedback_pairs"][0]

    versions = client.get("/library-versions").json()
    assert "fastapi" in versions


def test_engine_unavailable_returns_503(settings: Settings):
    app = create_app(settings, engine=None, engine_error="model download failed")
    with TestClient(app) as client:
        health = client.get("/api/v1/health").json()
        assert health["status"] == "degraded"
        assert health["engine"]["ready"] is False

        response = client.post(
            "/api/v1/suggestions",
            json={"task": "Implement user API", "top_k": 3, "threshold": 0.4},
        )
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "engine_unavailable"
