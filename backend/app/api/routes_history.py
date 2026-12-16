"""Recommendation history endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ..dependencies import Services, get_services
from ..schemas import HistoryPage, RunDetail
from .errors import NotFoundError

router = APIRouter(tags=["history"])


@router.get("/history", response_model=HistoryPage, summary="Page through saved recommendation runs")
def list_history(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    services: Services = Depends(get_services),
) -> HistoryPage:
    limit = min(limit, services.settings.history_page_size)
    return HistoryPage(**services.history.list_runs(limit=limit, offset=offset))


@router.get("/history/{run_id}", response_model=RunDetail, summary="Load a saved run with results")
def get_history_run(run_id: int, services: Services = Depends(get_services)) -> RunDetail:
    run = services.history.get_run(run_id)
    if run is None:
        raise NotFoundError(f"Recommendation run {run_id} was not found.")
    return RunDetail(**run)
