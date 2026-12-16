from __future__ import annotations

from app.engine import TaskSuggestionEngine, make_pair_key


def test_suggestions_respect_threshold_and_are_ranked(engine: TaskSuggestionEngine):
    result = engine.suggest("Implement user API", top_k=5, threshold=0.4)

    assert result.suggestions, "expected matches above the threshold"
    scores = [suggestion.score for suggestion in result.suggestions]
    assert scores == sorted(scores, reverse=True)
    assert all(score >= 0.4 for score in scores)
    assert [suggestion.rank for suggestion in result.suggestions] == list(
        range(1, len(result.suggestions) + 1)
    )
    assert result.matches_above_threshold >= len(result.suggestions)


def test_exact_query_is_not_suggested(engine: TaskSuggestionEngine):
    result = engine.suggest("Implement user API", top_k=10, threshold=0.0)
    assert all(suggestion.task.lower() != "implement user api" for suggestion in result.suggestions)


def test_top_k_limits_results(engine: TaskSuggestionEngine):
    result = engine.suggest("Implement user API", top_k=2, threshold=0.2)
    assert len(result.suggestions) <= 2


def test_impossible_threshold_returns_no_matches(engine: TaskSuggestionEngine):
    result = engine.suggest("Implement user API", top_k=5, threshold=0.99)
    assert result.suggestions == ()
    assert result.matches_above_threshold == 0


def test_threshold_changes_result_count(engine: TaskSuggestionEngine):
    low = engine.suggest("Configure AWS EC2 instances", top_k=25, threshold=0.2)
    high = engine.suggest("Configure AWS EC2 instances", top_k=25, threshold=0.7)
    assert len(low.suggestions) >= len(high.suggestions)


def test_feedback_adjustment_changes_score_and_order(engine: TaskSuggestionEngine):
    baseline = engine.suggest("Implement user API", top_k=5, threshold=0.2)
    target = baseline.suggestions[-1].task
    pair_key = make_pair_key("Implement user API", target)

    boosted = engine.suggest(
        "Implement user API",
        top_k=5,
        threshold=0.2,
        adjustments={pair_key: 0.3},
    )
    boosted_suggestion = next(item for item in boosted.suggestions if item.task == target)
    assert boosted_suggestion.adjustment == 0.3
    assert boosted_suggestion.score > boosted_suggestion.base_score
    assert boosted.adjustments_applied == 1


def test_negative_adjustment_can_remove_match(engine: TaskSuggestionEngine):
    baseline = engine.suggest("Implement user API", top_k=1, threshold=0.2)
    top = baseline.suggestions[0]
    pair_key = make_pair_key("Implement user API", top.task)

    penalised = engine.suggest(
        "Implement user API", top_k=1, threshold=0.2, adjustments={pair_key: -1.0}
    )
    assert all(item.task != top.task for item in penalised.suggestions)


def test_scores_are_clamped_to_unit_interval(engine: TaskSuggestionEngine):
    baseline = engine.suggest("Implement user API", top_k=1, threshold=0.0)
    top = baseline.suggestions[0]
    pair_key = make_pair_key("Implement user API", top.task)
    result = engine.suggest(
        "Implement user API", top_k=1, threshold=0.0, adjustments={pair_key: 5.0}
    )
    assert result.suggestions[0].score <= 1.0


def test_results_are_deterministic(engine: TaskSuggestionEngine):
    first = engine.suggest("Update API documentation", top_k=5, threshold=0.3)
    second = engine.suggest("Update API documentation", top_k=5, threshold=0.3)
    assert [item.task for item in first.suggestions] == [item.task for item in second.suggestions]
