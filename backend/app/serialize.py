"""Bentuk keluaran API laporan, divalidasi dengan skema Pydantic."""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, PlainSerializer

from .models import Analysis

UTC = Annotated[datetime, PlainSerializer(lambda d: d.isoformat(timespec="seconds") + "Z", return_type=str)]
Status = Literal["TRUE", "FALSE", "MISLEADING", "UNVERIFIED", "MIXED"]


class SourceOut(BaseModel):
    id: str
    title: str
    publisher: str
    domain: str
    url: str
    published_at: UTC | None
    accessed_at: UTC
    tier: str
    credibility: dict
    relevance: str
    rating: str
    cluster: int


class EvidenceOut(BaseModel):
    source_id: str
    stance: Literal["SUPPORT", "CONTRADICT", "NEUTRAL"]
    quote: str
    explanation: str
    method: str


class ClaimOut(BaseModel):
    claim: str
    central: bool
    status: Literal["SUPPORTED", "CONTRADICTED", "MISLEADING", "CONFLICTING", "INSUFFICIENT"]
    explanation: str
    entities: dict
    evidence: list[EvidenceOut]


class ImageOut(BaseModel):
    verdict: Literal["AUTHENTIC_CONTEXT_OK", "AUTHENTIC_WRONG_CONTEXT", "LIKELY_MANIPULATED", "UNVERIFIED"]
    explanation: str
    width: int
    height: int
    format: str
    exif: dict
    ocr_text: str
    description: str
    web_matches: list
    indicators: list


class ReportOut(BaseModel):
    id: str
    kind: str
    title: str
    submitted_text: str
    submitted_url: str
    state: Literal["queued", "running", "done", "failed"]
    steps: list
    error: str
    created_at: UTC
    finished_at: UTC | None
    verification_status: Status | None
    confidence_level: Literal["LOW", "MEDIUM", "HIGH"] | None
    confidence_score: int | None
    confidence_calibrated: bool
    evidence_strength: Literal["NONE", "WEAK", "MEDIUM", "STRONG"] | None
    completeness: dict
    summary: str
    reasons: list[str]
    claims: list[ClaimOut]
    supporting_evidence: list[str]
    contradicting_evidence: list[str]
    sources: list[SourceOut]
    image: ImageOut | None
    context: dict
    limitations: list[str]
    recommendation: str
    share_token: str | None


def report(a: Analysis, public: bool = False) -> dict:
    claims = [
        ClaimOut(
            claim=c.text, central=c.central, status=c.status, explanation=c.explanation, entities=c.entities,
            evidence=[EvidenceOut(source_id=e.source_id, stance=e.stance, quote=e.quote, explanation=e.explanation, method=e.method) for e in c.evidence],
        )
        for c in a.claims
    ]

    def ids(stance: str) -> list[str]:
        return list(dict.fromkeys(e.source_id for c in claims for e in c.evidence if e.stance == stance))

    im = a.image
    return ReportOut(
        id=a.id, kind=a.news.kind, title=a.news.title or (a.news.body or a.news.url)[:90] or "Gambar tanpa keterangan",
        submitted_text="" if public else a.news.body, submitted_url=a.news.url, state=a.state, steps=a.steps, error=a.error,
        created_at=a.created_at, finished_at=a.finished_at, verification_status=a.verification_status, confidence_level=a.confidence_level,
        confidence_score=a.confidence_score, confidence_calibrated=a.confidence_score is not None, evidence_strength=a.evidence_strength,
        completeness=a.completeness, summary=a.summary, reasons=a.reasons, claims=claims, supporting_evidence=ids("SUPPORT"),
        contradicting_evidence=ids("CONTRADICT"),
        sources=[SourceOut.model_validate(s, from_attributes=True) for s in sorted(a.sources, key=lambda s: -s.credibility.get("weight", 0))],
        image=ImageOut(
            verdict=im.verdict, explanation=im.explanation, width=im.width, height=im.height, format=im.format, exif={} if public else im.exif,
            ocr_text="" if public else im.ocr_text, description=im.description, web_matches=im.web_matches, indicators=im.indicators,
        ) if im else None,
        context=a.context, limitations=a.limitations, recommendation=a.recommendation, share_token=None if public else a.share_token,
    ).model_dump()


def list_item(a: Analysis) -> dict:
    return {
        "id": a.id, "kind": a.news.kind, "title": a.news.title or (a.news.body or a.news.url)[:90] or "Gambar tanpa keterangan", "state": a.state,
        "verification_status": a.verification_status, "evidence_strength": a.evidence_strength,
        "created_at": a.created_at.isoformat(timespec="seconds") + "Z", "shared": bool(a.share_token),
    }
