"""Data berlabel dari peninjauan manusia di dashboard admin."""
from sqlalchemy import select

from app.db import service_session
from app.models import Analysis, ModelEvaluation


def load() -> list[dict]:
    """Urut waktu, supaya pembagian latih/uji selalu berdasarkan periode."""
    with service_session() as db:
        rows = db.execute(
            select(Analysis, ModelEvaluation).join(ModelEvaluation, ModelEvaluation.analysis_id == Analysis.id).order_by(Analysis.created_at)
        ).all()
        return [
            {"id": a.id, "features": a.features, "predicted": e.predicted, "label": e.human_label, "score": e.raw_score, "kind": e.kind,
             "text": a.news.body or a.news.title, "at": a.created_at}
            for a, e in rows
        ]
