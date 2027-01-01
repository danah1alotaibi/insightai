"""Anomalies, forecasts, recommendations, the assistant and reports."""

from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.agent import graph, llm
from app.agent.rules import is_arabic
from app.agent.tools import Toolbox
from app.api.datasets import owned_dataset
from app.api.deps import get_current_user, get_data_user
from app.core.config import get_settings
from app.core.rate_limit import RateLimiter
from app.db.session import get_db
from app.models import Dataset, User
from app.schemas import AskRequest, Lang, ReportRequest
from app.services import datasets, insights, recommendations, reports
from app.services.narrative import describe_anomaly

router = APIRouter(tags=["insights"])
heavy_limiter = RateLimiter()


def _work(
    dataset: Dataset = Depends(owned_dataset),
    user: User = Depends(get_data_user),
    db: Session = Depends(get_db),
):
    """The mapped rows, after a per-user limit because these routes are expensive."""
    heavy_limiter.check(str(user.id), 60)
    if not dataset.mapping:
        raise HTTPException(422, "mapping_missing")
    return datasets.load_roles(db, dataset)


@router.get("/datasets/{dataset_id}/anomalies")
def get_anomalies(
    lang: Lang = "en", dataset: Dataset = Depends(owned_dataset), work=Depends(_work)
):
    found = insights.find_anomalies(work)
    items = [describe_anomaly(i, lang, dataset.currency) for i in found["items"]]
    return {**found, "items": items}


@router.get("/datasets/{dataset_id}/forecast")
def get_forecast(
    metric: Literal["revenue", "expenses", "profit", "units"] = "revenue",
    horizon: Literal["30", "60", "90"] = "30",
    work=Depends(_work),
):
    return insights.forecast_metric(work, metric, int(horizon))


@router.get("/datasets/{dataset_id}/recommendations")
def get_recommendations(
    lang: Lang = "en", dataset: Dataset = Depends(owned_dataset), work=Depends(_work)
):
    return recommendations.build(work, lang, dataset.currency)


@router.get("/assistant/status")
def assistant_status(user: User = Depends(get_current_user)):
    settings = get_settings()
    ready = llm.configured()
    return {
        "configured": ready,
        "provider": urlsplit(settings.llm_base_url).hostname if ready else None,
        "model": settings.llm_model if ready else None,
        "consent": user.llm_consent,
    }


@router.post("/datasets/{dataset_id}/ask")
def ask(
    body: AskRequest,
    dataset: Dataset = Depends(owned_dataset),
    user: User = Depends(get_data_user),
    work=Depends(_work),
):
    lang: Lang = "ar" if is_arabic(body.question) else "en"
    answer = graph.ask(
        Toolbox(work, dataset.currency, lang),
        body.question,
        [turn.model_dump() for turn in body.history],
        use_llm=llm.configured() and user.llm_consent,
    )
    return {"lang": lang, **answer}


@router.post("/datasets/{dataset_id}/report")
def create_report(
    body: ReportRequest, dataset: Dataset = Depends(owned_dataset), work=Depends(_work)
):
    pdf = reports.build_pdf(work, dataset, body.lang, set(body.sections))
    return _download(pdf, "application/pdf", f"insightai-report-{body.lang}.pdf")


@router.get("/datasets/{dataset_id}/export")
def export_results(
    lang: Lang = "en", dataset: Dataset = Depends(owned_dataset), work=Depends(_work)
):
    content = reports.build_csv(work, dataset, lang)
    return _download(content, "text/csv; charset=utf-8", "insightai-results.csv")


@router.get("/datasets/{dataset_id}/digest")
def get_digest(lang: Lang = "en", dataset: Dataset = Depends(owned_dataset), work=Depends(_work)):
    """A short summary for automations: is anything urgent, and a message ready to send."""
    return reports.digest(work, dataset, lang)


def _download(content: bytes, kind: str, name: str) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content, media_type=kind, headers=headers)
