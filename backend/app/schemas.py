from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class HazardDetection(BaseModel):
    type: str
    risk_level: str
    confidence: float
    bbox: list[float]
    description: str
    location: str


class InspectionSummary(BaseModel):
    id: int
    media_type: str
    image_path: str
    image_width: int | None = None
    image_height: int | None = None
    safety_score: int
    score_level: str
    created_at: datetime
    hazards: list[HazardDetection]


class WorkOrderReview(BaseModel):
    id: int
    image_path: str
    is_success: bool
    reason: str
    created_at: datetime


class WorkOrderSummary(BaseModel):
    id: int
    title: str
    status: str
    hazard_type: str
    risk_level: str
    confidence: float
    bbox: list[float]
    location: str
    hazard_description: str
    suggestion: str
    reviews: list[WorkOrderReview]
