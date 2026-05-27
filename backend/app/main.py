from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from sqlalchemy.orm import Session, selectinload

from .database import Base, engine, get_db
from .models import Hazard, Inspection, InspectionEvent, Report, Review, WorkOrder, WorkOrderStatus
from .services.ai_service import AIService
from .services.doubao_service import DoubaoVisionService
from .services.enhanced_vision_service import EnhancedVisionService
from .services.device_service import build_device_overview
from .services.hazard_catalog import build_hazard_ai_payload, build_scene_assessment
from .services.report_pdf import build_report_pdf
from .services.realtime_agent import RealtimeHazardAgent
from .services.risk_engine import quantify_detection_risk, resolve_scene_profile
from .services.risk_service import (
    build_overview,
    build_risk_analysis,
    calculate_safety_score,
    forecast_risk_trend,
)
from .services.storage import save_upload_file
from .services.video_service import detect_video_by_sampling
from .services.webhook_alert import WebhookAlertService
from .services.yolo_service import YoloDetectionService

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
UPLOAD_ROOT = BASE_DIR / "uploads"
ORIGINAL_DIR = UPLOAD_ROOT / "original"
REVIEW_DIR = UPLOAD_ROOT / "review"
VIDEO_DIR = UPLOAD_ROOT / "video"
REPORT_DIR = UPLOAD_ROOT / "reports"
TEMP_DIR = UPLOAD_ROOT / "temp"
AUTO_REPORT_ON_UPLOAD = os.getenv("AUTO_REPORT_ON_UPLOAD", "0").strip() != "0"
IMAGE_SYNC_REVIEW_LIMIT = max(0, int(os.getenv("IMAGE_SYNC_REVIEW_LIMIT", "1")))
VIDEO_SYNC_REVIEW_LIMIT = max(0, int(os.getenv("VIDEO_SYNC_REVIEW_LIMIT", "0")))
IMAGE_ALLOW_VLM_FALLBACK = os.getenv("IMAGE_ALLOW_VLM_FALLBACK", "1").strip() != "0"
VIDEO_ALLOW_VLM_FALLBACK = os.getenv("VIDEO_ALLOW_VLM_FALLBACK", "0").strip() != "0"
REALTIME_ALLOW_VLM_FALLBACK = os.getenv("REALTIME_ALLOW_VLM_FALLBACK", "0").strip() != "0"
REALTIME_VISUAL_FALLBACK_ENABLED = os.getenv("REALTIME_VISUAL_FALLBACK_ENABLED", "1").strip() != "0"
VIDEO_SAMPLE_FPS = max(1, int(os.getenv("VIDEO_SAMPLE_FPS", "1")))
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v"}

ai_service = AIService()
yolo_service = YoloDetectionService()
enhanced_vision_service = EnhancedVisionService()
doubao_service = DoubaoVisionService()
realtime_agent = RealtimeHazardAgent(doubao_service)
webhook_alert_service = WebhookAlertService()

app = FastAPI(title="AI安全隐患识别与整改闭环平台", version="2.0.0")

frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://127.0.0.1:5174")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        frontend_origin,
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
        "http://localhost:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

REALTIME_STATE: dict[str, object] = {
    "inspection_id": None,
    "image_path": "",
    "updated_at": "",
    "image_width": 0,
    "image_height": 0,
    "hazards": [],
    "committed_hazards": [],
    "safety_score": 100,
    "score_level": "安全",
    "location": "",
    "pending_reviews": 0,
    "pipeline_mode": "hybrid",
}


def to_public_upload_path(file_path: Path) -> str:
    rel_path = file_path.relative_to(UPLOAD_ROOT)
    return f"/uploads/{rel_path.as_posix()}"


def to_absolute_upload_path(public_path: str) -> Path:
    cleaned = public_path.replace("/uploads/", "").lstrip("/")
    return UPLOAD_ROOT / cleaned


def is_upload_type(file: UploadFile, media_prefix: str, allowed_extensions: set[str]) -> bool:
    content_type = str(file.content_type or "").lower()
    suffix = Path(file.filename or "").suffix.lower()
    return content_type.startswith(media_prefix) or suffix in allowed_extensions


def update_realtime_state(
    *,
    inspection_id: int | None,
    image_path: str,
    image_width: int,
    image_height: int,
    hazards: list[dict],
    committed_hazards: list[dict],
    safety_score: int | float,
    score_level: str,
    location: str,
    updated_at: str,
    pending_reviews: int = 0,
    pipeline_mode: str = "hybrid",
) -> None:
    REALTIME_STATE.update(
        {
            "inspection_id": inspection_id,
            "image_path": image_path,
            "updated_at": updated_at,
            "image_width": image_width,
            "image_height": image_height,
            "hazards": hazards,
            "committed_hazards": committed_hazards,
            "safety_score": safety_score,
            "score_level": score_level,
            "location": location,
            "pending_reviews": pending_reviews,
            "pipeline_mode": pipeline_mode,
        }
    )


def parse_bbox(raw_bbox: str | list | None) -> list[float]:
    if raw_bbox is None:
        return []
    if isinstance(raw_bbox, list):
        return [float(v) for v in raw_bbox]
    try:
        parsed = json.loads(raw_bbox)
        if isinstance(parsed, list):
            return [float(v) for v in parsed]
    except Exception:
        pass
    return []


def serialize_review(review: Review) -> dict:
    return {
        "id": review.id,
        "image_path": review.image_path,
        "is_success": review.is_success,
        "reason": review.reason,
        "created_at": review.created_at,
    }


def build_scene_description(
    *,
    inspection: Inspection | None = None,
    hazard: Hazard | None = None,
    scene_name: str = "",
    location: str = "",
) -> str:
    parts: list[str] = []
    for value in [
        scene_name,
        inspection.media_type if inspection else "",
        inspection.source_name if inspection and inspection.source_name else "",
        hazard.location if hazard and hazard.location else location,
    ]:
        cleaned = str(value or "").strip()
        if cleaned and cleaned not in parts:
            parts.append(cleaned)
    return " / ".join(parts) if parts else "现场区域"


def build_pipeline_status() -> dict:
    return {
        "mode": "hybrid",
        "message": "YOLO快速检测 + 豆包少量复核 + 报告按需生成",
        "fast_detector": yolo_service.get_status(),
        "enhanced_detectors": enhanced_vision_service.get_status(),
        "review_engine": doubao_service.get_status(),
        "auto_report_on_upload": AUTO_REPORT_ON_UPLOAD,
        "image_sync_review_limit": IMAGE_SYNC_REVIEW_LIMIT,
        "video_sync_review_limit": VIDEO_SYNC_REVIEW_LIMIT,
        "video_sample_fps": VIDEO_SAMPLE_FPS,
        "realtime_visual_fallback": REALTIME_VISUAL_FALLBACK_ENABLED,
    }


def count_open_work_orders(work_orders: list[WorkOrder] | None) -> int:
    return sum(1 for order in (work_orders or []) if order.status != WorkOrderStatus.COMPLETED.value)


def count_recurrence_events(
    inspection: Inspection | None,
    *,
    hazard_type: str,
    location: str = "",
) -> int:
    if inspection is None:
        return 0
    matches = [
        event
        for event in inspection.events or []
        if str(event.risk_type or "") == hazard_type
        and (not location or str(event.location or "") == location)
    ]
    return max(0, len(matches) - 1)


def count_unresolved_same_type(
    inspection: Inspection | None,
    *,
    hazard_type: str,
    exclude_hazard_id: int | None = None,
) -> int:
    if inspection is None:
        return 0
    count = 0
    for item in inspection.hazards or []:
        if exclude_hazard_id is not None and int(item.id) == int(exclude_hazard_id):
            continue
        if str(item.hazard_type or "") != hazard_type:
            continue
        if count_open_work_orders(item.work_orders) > 0:
            count += 1
    return count


def build_scene_profile(
    *,
    inspection: Inspection | None = None,
    scene_description: str = "",
    location: str = "",
) -> dict:
    return resolve_scene_profile(
        scene_description=scene_description,
        source_name=str(inspection.source_name or "") if inspection else "",
        location=location,
        media_type=str(inspection.media_type or "") if inspection else "",
    )


def quantify_detection_payload(
    detection: dict,
    *,
    inspection: Inspection | None = None,
    scene_description: str = "",
    image_width: int = 0,
    image_height: int = 0,
    recurrence_count: int = 0,
    open_work_order_count: int = 0,
    unresolved_same_type: int = 0,
) -> dict:
    current = dict(detection)
    hazard_type = str(current.get("type") or current.get("hazard_type") or "未知隐患")
    location = str(current.get("location") or "")
    profile = build_scene_profile(
        inspection=inspection,
        scene_description=scene_description,
        location=location,
    )
    quantified = quantify_detection_risk(
        hazard_type=hazard_type,
        risk_level=str(current.get("risk_level") or "中"),
        confidence=float(current.get("confidence") or 0.0),
        bbox=current.get("bbox") or [],
        image_width=image_width or int(current.get("image_width") or 0),
        image_height=image_height or int(current.get("image_height") or 0),
        scene_profile=profile,
        scene_description=scene_description,
        source_name=str(inspection.source_name or "") if inspection else str(current.get("source_name") or ""),
        media_type=str(inspection.media_type or "") if inspection else str(current.get("media_type") or ""),
        stable_hits=int(current.get("stable_hits") or 1),
        vlm_confirmed=current.get("vlm_confirmed"),
        recurrence_count=recurrence_count or int(current.get("recurrence_count") or 0),
        open_work_order_count=open_work_order_count or int(current.get("open_work_order_count") or 0),
        unresolved_same_type=unresolved_same_type or int(current.get("unresolved_same_type") or 0),
        evidence=str(current.get("evidence") or current.get("risk_reason") or current.get("description") or ""),
        analysis_tags=list(current.get("analysis_tags") or []),
    )
    current.update(quantified)
    current["scene_description"] = scene_description
    current["image_width"] = image_width or int(current.get("image_width") or 0)
    current["image_height"] = image_height or int(current.get("image_height") or 0)
    return current


def quantify_hazard_record(hazard: Hazard, inspection: Inspection | None = None) -> dict:
    scene_description = build_scene_description(inspection=inspection, hazard=hazard)
    detection = {
        "type": hazard.hazard_type,
        "hazard_type": hazard.hazard_type,
        "risk_level": hazard.risk_level,
        "confidence": float(hazard.confidence or 0.0),
        "bbox": parse_bbox(hazard.bbox),
        "location": str(hazard.location or ""),
        "vlm_confirmed": hazard.vlm_confirmed,
        "evidence": str(hazard.vlm_explanation or hazard.description or ""),
    }
    return quantify_detection_payload(
        detection,
        inspection=inspection,
        scene_description=scene_description,
        image_width=int(inspection.image_width or 0) if inspection else 0,
        image_height=int(inspection.image_height or 0) if inspection else 0,
        recurrence_count=count_recurrence_events(
            inspection,
            hazard_type=str(hazard.hazard_type or ""),
            location=str(hazard.location or ""),
        ),
        open_work_order_count=count_open_work_orders(hazard.work_orders),
        unresolved_same_type=count_unresolved_same_type(
            inspection,
            hazard_type=str(hazard.hazard_type or ""),
            exclude_hazard_id=int(hazard.id),
        ),
    )


def serialize_hazard(hazard: Hazard, inspection: Inspection | None = None) -> dict:
    work_orders = sorted(hazard.work_orders, key=lambda x: x.created_at, reverse=True)
    bbox = parse_bbox(hazard.bbox)
    ai_payload = build_hazard_ai_payload(
        hazard.hazard_type,
        confidence=float(hazard.confidence or 0),
        bbox=bbox,
    )
    scene_description = build_scene_description(inspection=inspection, hazard=hazard)
    quantified = quantify_hazard_record(hazard, inspection=inspection)
    validator = "YOLO快速检测 + 豆包复核" if hazard.vlm_confirmed is not None else "YOLO快速检测"
    return {
        "id": hazard.id,
        "type": hazard.hazard_type,
        "risk_type": hazard.hazard_type,
        "hazard_type": hazard.hazard_type,
        "risk_level": hazard.risk_level,
        "confidence": round(float(hazard.confidence or 0), 2),
        "bbox": bbox,
        "location": hazard.location,
        "vlm_confirmed": hazard.vlm_confirmed,
        "vlm_explanation": hazard.vlm_explanation,
        "description": hazard.description,
        "suggestion": hazard.suggestion,
        "scene_description": scene_description,
        "priority": ai_payload["priority"],
        "review_points": ai_payload["review_points"],
        "prevention_tip": ai_payload["prevention_tip"],
        "false_positive_hint": ai_payload["false_positive_hint"],
        "validator": validator,
        "evidence": ai_payload["evidence"],
        "risk_score": quantified["risk_score"],
        "risk_band": quantified["risk_band"],
        "governance_priority": quantified["governance_priority"],
        "scene_profile": quantified["scene_profile"],
        "score_breakdown": quantified["score_breakdown"],
        "evidence_items": quantified["evidence_items"],
        "dominant_factors": quantified["dominant_factors"],
        "governance_summary": quantified["governance_summary"],
        "box_area_ratio": quantified["box_area_ratio"],
        "recurrence_count": quantified["recurrence_count"],
        "open_work_order_count": quantified["open_work_order_count"],
        "unresolved_same_type": quantified["unresolved_same_type"],
        "created_at": hazard.created_at,
        "work_orders": [
            {
                "id": order.id,
                "title": order.title,
                "status": order.status,
                "deadline": order.deadline,
                "created_at": order.created_at,
                "updated_at": order.updated_at,
            }
            for order in work_orders
        ],
    }


def serialize_inspection(inspection: Inspection) -> dict:
    hazards = sorted(inspection.hazards, key=lambda x: x.created_at, reverse=True)
    hazard_payload = [serialize_hazard(h, inspection=inspection) for h in hazards]
    scene_profile = build_scene_profile(
        inspection=inspection,
        scene_description=build_scene_description(inspection=inspection),
    )
    total_risk_score = sum(int(item.get("risk_score") or 0) for item in hazard_payload)
    highest_risk_score = max((int(item.get("risk_score") or 0) for item in hazard_payload), default=0)
    unresolved_work_orders = sum(count_open_work_orders(h.work_orders) for h in hazards)
    closure_pressure = min(100, int(round(total_risk_score * 0.65 + unresolved_work_orders * 6)))
    scene_assessment = build_scene_assessment(
        hazard_payload,
        score=int(inspection.safety_score or 100),
        score_level=str(inspection.score_level or "安全"),
        engine_status=build_pipeline_status(),
    )
    return {
        "id": inspection.id,
        "media_type": inspection.media_type,
        "source_name": inspection.source_name,
        "image_path": inspection.image_path,
        "image_width": inspection.image_width,
        "image_height": inspection.image_height,
        "safety_score": inspection.safety_score,
        "score_level": inspection.score_level,
        "created_at": inspection.created_at,
        "hazards": hazard_payload,
        "scene_profile": {
            "key": scene_profile["key"],
            "name": scene_profile["name"],
            "description": scene_profile["description"],
            "focus": scene_profile["focus"],
            "matched_keywords": scene_profile["matched_keywords"],
        },
        "total_risk_score": total_risk_score,
        "highest_risk_score": highest_risk_score,
        "unresolved_work_orders": unresolved_work_orders,
        "closure_pressure": closure_pressure,
        "scene_summary": scene_assessment["scene_summary"],
        "priority_actions": scene_assessment["priority_actions"],
        "prevention_checklist": scene_assessment["prevention_checklist"],
        "engine_status": scene_assessment["engine_status"],
    }


def serialize_work_order(work_order: WorkOrder) -> dict:
    reviews = sorted(work_order.reviews, key=lambda r: r.created_at, reverse=True)
    inspection = work_order.hazard.inspection if work_order.hazard else None
    scene_description = build_scene_description(inspection=inspection, hazard=work_order.hazard)
    quantified = quantify_hazard_record(work_order.hazard, inspection=inspection)
    elapsed_hours = round((datetime.utcnow() - work_order.created_at).total_seconds() / 3600.0, 1)
    return {
        "id": work_order.id,
        "title": work_order.title,
        "status": work_order.status,
        "deadline": work_order.deadline,
        "created_at": work_order.created_at,
        "updated_at": work_order.updated_at,
        "hazard_id": work_order.hazard_id,
        "hazard_type": work_order.hazard.hazard_type,
        "risk_level": work_order.hazard.risk_level,
        "confidence": round(float(work_order.hazard.confidence or 0), 2),
        "bbox": parse_bbox(work_order.hazard.bbox),
        "location": work_order.hazard.location,
        "vlm_confirmed": work_order.hazard.vlm_confirmed,
        "vlm_explanation": work_order.hazard.vlm_explanation,
        "hazard_description": work_order.hazard.description,
        "suggestion": work_order.hazard.suggestion,
        "scene_description": scene_description,
        "scene_profile": quantified["scene_profile"],
        "risk_score": quantified["risk_score"],
        "risk_band": quantified["risk_band"],
        "governance_priority": quantified["governance_priority"],
        "evidence_items": quantified["evidence_items"],
        "dominant_factors": quantified["dominant_factors"],
        "elapsed_hours": elapsed_hours,
        "reviews": [serialize_review(r) for r in reviews],
    }


def serialize_report(report: Report) -> dict:
    sections = extract_report_sections(report.content)
    return {
        "id": report.id,
        "inspection_id": report.inspection_id,
        "content": report.content,
        "sections": sections,
        "pdf_path": report.pdf_path,
        "created_at": report.created_at,
    }


def get_inspection_or_404(db: Session, inspection_id: int) -> Inspection:
    inspection = (
        db.query(Inspection)
        .options(
            selectinload(Inspection.hazards).selectinload(Hazard.work_orders),
            selectinload(Inspection.events),
        )
        .filter(Inspection.id == inspection_id)
        .first()
    )
    if inspection is None:
        raise HTTPException(status_code=404, detail="巡检记录不存在")
    return inspection


def get_work_order_or_404(db: Session, work_order_id: int) -> WorkOrder:
    work_order = (
        db.query(WorkOrder)
        .options(
            selectinload(WorkOrder.hazard).selectinload(Hazard.inspection),
            selectinload(WorkOrder.reviews),
        )
        .filter(WorkOrder.id == work_order_id)
        .first()
    )
    if work_order is None:
        raise HTTPException(status_code=404, detail="整改工单不存在")
    return work_order


def get_hazard_or_404(db: Session, hazard_id: int) -> Hazard:
    hazard = (
        db.query(Hazard)
        .options(
            selectinload(Hazard.inspection).selectinload(Inspection.hazards).selectinload(Hazard.work_orders),
            selectinload(Hazard.work_orders).selectinload(WorkOrder.reviews),
        )
        .filter(Hazard.id == hazard_id)
        .first()
    )
    if hazard is None:
        raise HTTPException(status_code=404, detail="隐患记录不存在")
    return hazard


def save_frame_crop(frame: np.ndarray | None, raw_bbox: list | None, *, prefix: str) -> Path | None:
    if frame is None or raw_bbox is None or len(raw_bbox) != 4:
        return None
    height, width = frame.shape[:2]
    bbox = parse_bbox(raw_bbox)
    if len(bbox) != 4:
        return None
    x1, y1, x2, y2 = [int(v) for v in bbox]
    x1 = max(0, min(x1, width - 1))
    y1 = max(0, min(y1, height - 1))
    x2 = max(x1 + 1, min(x2, width))
    y2 = max(y1 + 1, min(y2, height))
    crop = frame[y1:y2, x1:x2]
    if crop is None or crop.size == 0:
        return None

    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    crop_path = TEMP_DIR / f"{prefix}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
    cv2.imwrite(str(crop_path), crop)
    return crop_path


def cleanup_temp_path(path: Path | None) -> None:
    if path and path.exists() and path.parent == TEMP_DIR:
        try:
            path.unlink()
        except Exception:
            pass


def build_hazard_image_path(hazard: Hazard) -> tuple[Path | None, bool]:
    inspection = hazard.inspection
    if inspection is None or inspection.media_type != "图片巡检":
        return None, False
    image_path = to_image_abs_path(inspection.image_path)
    if image_path is None:
        return None, False
    bbox = parse_bbox(hazard.bbox)
    cropped = save_frame_crop(cv2.imread(str(image_path)), bbox, prefix=f"hazard_{hazard.id}") if len(bbox) == 4 else None
    if cropped is not None:
        return cropped, True
    return image_path, False


def build_fast_rectification_payload(hazard_type: str, confidence: float = 0.0, bbox: list | None = None) -> dict:
    payload = build_hazard_ai_payload(hazard_type, confidence=confidence, bbox=parse_bbox(bbox))
    measures = [str(item).strip() for item in payload.get("review_points", []) if str(item).strip()][:3]
    suggestion = "；".join(measures) if measures else str(payload.get("prevention_tip") or "请立即完成整改闭环。")
    return {
        "suggestion": suggestion,
        "measures": measures,
        "risk_reason": str(payload.get("evidence") or ""),
    }


def enrich_detections_with_ai(
    frame: np.ndarray | None,
    detections: list[dict],
    *,
    scene_name: str,
    skip_text_ai: bool = False,
) -> list[dict]:
    if not detections:
        return []

    risk_cache: dict[tuple[str, str], dict] = {}
    advice_cache: dict[tuple[str, str, str], dict] = {}
    enriched: list[dict] = []
    image_height = int(frame.shape[0]) if frame is not None else 0
    image_width = int(frame.shape[1]) if frame is not None else 0

    for idx, item in enumerate(detections):
        current = dict(item)
        hazard_type = str(current.get("type") or current.get("hazard_type") or "").strip()
        if not hazard_type:
            enriched.append(current)
            continue

        scene_description = build_scene_description(
            scene_name=scene_name,
            location=str(current.get("location") or ""),
        )
        current["scene_description"] = scene_description

        fast_payload = build_fast_rectification_payload(
            hazard_type,
            confidence=float(current.get("confidence") or 0.0),
            bbox=current.get("bbox") or [],
        )
        current.setdefault("risk_reason", str(current.get("description") or fast_payload["risk_reason"] or ""))
        current.setdefault("suggestion", fast_payload["suggestion"])
        current.setdefault("ai_rectification_measures", fast_payload["measures"])
        current = quantify_detection_payload(
            current,
            scene_description=scene_description,
            image_width=image_width,
            image_height=image_height,
        )

        if current.get("vlm_confirmed") is False:
            enriched.append(current)
            continue

        if skip_text_ai:
            enriched.append(current)
            continue

        crop_path = save_frame_crop(frame, current.get("bbox"), prefix=f"det_{idx}") if frame is not None else None
        try:
            risk_key = (hazard_type, scene_description)
            if risk_key not in risk_cache:
                risk_cache[risk_key] = ai_service.judge_risk_level(
                    hazard_type=hazard_type,
                    scene_description=scene_description,
                    current_risk_level=str(current.get("risk_level") or "中"),
                    image_path=crop_path,
                    image_hint=str(current.get("description") or ""),
                )
            risk_result = risk_cache[risk_key]
            current["risk_level"] = str(risk_result.get("risk_level") or current.get("risk_level") or "中")
            current["risk_reason"] = str(risk_result.get("risk_reason") or "")

            advice_key = (hazard_type, current["risk_level"], scene_description)
            if advice_key not in advice_cache:
                advice_cache[advice_key] = ai_service.generate_rectification_advice(
                    hazard_type=hazard_type,
                    risk_level=current["risk_level"],
                    scene_description=scene_description,
                    hazard_description=str(current.get("description") or ""),
                )
            advice = advice_cache[advice_key]
            current["suggestion"] = str(
                advice.get("summary")
                or current.get("suggestion")
                or ai_service.generate_rectification_suggestion(
                    hazard_type=hazard_type,
                    hazard_description=str(current.get("description") or ""),
                    risk_level=current["risk_level"],
                    scene_description=scene_description,
                )
            )
            current["ai_rectification_measures"] = advice.get("measures") or []
            current = quantify_detection_payload(
                current,
                scene_description=scene_description,
                image_width=image_width,
                image_height=image_height,
            )
        finally:
            cleanup_temp_path(crop_path)

        enriched.append(current)

    return enriched


def extract_report_sections(content: str) -> dict:
    section_titles = {
        "一、巡检报告": "inspection_report",
        "二、风险分析": "risk_analysis",
        "三、整改建议": "rectification_suggestions",
        "四、结论摘要": "summary",
    }
    sections = {
        "title": "AI巡检报告",
        "inspection_report": "",
        "risk_analysis": "",
        "rectification_suggestions": [],
        "summary": "",
    }
    current_key = ""
    suggestion_items: list[str] = []

    for raw_line in (content or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("【") and line.endswith("】"):
            sections["title"] = line.strip("【】")
            continue
        if line in section_titles:
            current_key = section_titles[line]
            continue
        if current_key == "rectification_suggestions":
            prefix = line.split(".", 1)[0].strip()
            if prefix.isdigit() and "." in line:
                suggestion_items.append(line.split(".", 1)[-1].strip())
            else:
                suggestion_items.append(line)
            continue
        if current_key:
            previous = str(sections.get(current_key) or "")
            sections[current_key] = f"{previous}\n{line}".strip() if previous else line

    sections["rectification_suggestions"] = suggestion_items
    return sections


def build_report_payload(inspection: Inspection) -> dict:
    hazards = []
    fixed_count = 0
    unfixed_count = 0
    for hazard in inspection.hazards:
        quantified = quantify_hazard_record(hazard, inspection=inspection)
        status = WorkOrderStatus.PENDING.value
        latest_reason = "未复核"
        if hazard.work_orders:
            order = sorted(hazard.work_orders, key=lambda item: item.created_at, reverse=True)[0]
            status = order.status
            if status == WorkOrderStatus.COMPLETED.value:
                fixed_count += 1
            else:
                unfixed_count += 1
            if order.reviews:
                latest_reason = sorted(order.reviews, key=lambda x: x.created_at, reverse=True)[0].reason
        hazards.append(
            {
                "type": hazard.hazard_type,
                "risk_level": hazard.risk_level,
                "confidence": round(float(hazard.confidence or 0), 2),
                "description": hazard.description,
                "suggestion": hazard.suggestion,
                "risk_score": quantified["risk_score"],
                "risk_band": quantified["risk_band"],
                "governance_priority": quantified["governance_priority"],
                "scene_profile": quantified["scene_profile"]["name"],
                "dominant_factors": quantified["dominant_factors"],
                "work_order_status": status,
                "review_reason": latest_reason,
            }
        )

    risk_counts = {"高": 0, "中": 0, "低": 0}
    for event in inspection.events:
        risk_counts[event.risk_level] = risk_counts.get(event.risk_level, 0) + 1

    return {
        "inspection_id": inspection.id,
        "inspection_time": inspection.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        "media_type": inspection.media_type,
        "hazards": hazards,
        "fixed_count": fixed_count,
        "unfixed_count": unfixed_count,
        "safety_score": inspection.safety_score,
        "score_level": inspection.score_level,
        "risk_analysis": risk_counts,
        "scene_profile": resolve_scene_profile(
            scene_description=build_scene_description(inspection=inspection),
            source_name=str(inspection.source_name or ""),
            media_type=str(inspection.media_type or ""),
        )["name"],
        "highest_risk_score": max((item["risk_score"] for item in hazards), default=0),
    }


def send_report_webhook(report: Report, inspection: Inspection) -> list[dict]:
    try:
        return webhook_alert_service.send_report_created(
            report=serialize_report(report),
            inspection=build_report_payload(inspection),
        )
    except Exception as exc:
        return [{"platform": "webhook", "ok": False, "status_code": 0, "error": str(exc)}]


def send_work_order_webhook(
    work_order: WorkOrder,
    *,
    action: str,
    review: Review | None = None,
    comparison: dict | None = None,
) -> list[dict]:
    try:
        return webhook_alert_service.send_work_order_update(
            work_order=serialize_work_order(work_order),
            action=action,
            review=serialize_review(review) if review is not None else None,
            comparison=comparison,
        )
    except Exception as exc:
        return [{"platform": "webhook", "ok": False, "status_code": 0, "error": str(exc)}]


def create_report_record(db: Session, inspection: Inspection, *, reuse_existing: bool = False) -> Report:
    if reuse_existing:
        existing = (
            db.query(Report)
            .filter(Report.inspection_id == inspection.id)
            .order_by(Report.created_at.desc())
            .first()
        )
        if existing is not None:
            return existing

    report_bundle = ai_service.generate_report_bundle(build_report_payload(inspection))
    report_text = str(report_bundle.get("full_report") or ai_service.generate_report(build_report_payload(inspection)))

    report = Report(inspection_id=inspection.id, content=report_text)
    db.add(report)
    db.flush()

    pdf_path = REPORT_DIR / f"inspection_{inspection.id}_report_{report.id}.pdf"
    build_report_pdf(report_text, pdf_path)
    report.pdf_path = to_public_upload_path(pdf_path)
    db.commit()
    db.refresh(report)
    send_report_webhook(report, inspection)
    return report


def create_hazards_and_work_orders(db: Session, inspection: Inspection, detections: list[dict]) -> None:
    merged_by_type: dict[str, dict] = {}
    for item in detections:
        hazard_type = str(item.get("type") or item.get("hazard_type"))
        if not hazard_type:
            continue
        if hazard_type not in merged_by_type or float(item.get("confidence", 0)) > float(
            merged_by_type[hazard_type].get("confidence", 0)
        ):
            merged_by_type[hazard_type] = item

    for hazard_type, det in merged_by_type.items():
        scene_description = str(
            det.get("scene_description")
            or build_scene_description(
                inspection=inspection,
                location=str(det.get("location") or ""),
            )
        )
        fast_payload = build_fast_rectification_payload(
            hazard_type,
            confidence=float(det.get("confidence") or 0.0),
            bbox=det.get("bbox") or [],
        )
        suggestion = str(det.get("suggestion") or "").strip() or fast_payload["suggestion"]
        hazard = Hazard(
            inspection_id=inspection.id,
            hazard_type=hazard_type,
            risk_level=str(det.get("risk_level") or "中"),
            confidence=float(det.get("confidence") or 0.0),
            bbox=json.dumps(det.get("bbox") or [], ensure_ascii=False),
            location=str(det.get("location") or "未知区域"),
            vlm_confirmed=det.get("vlm_confirmed"),
            vlm_explanation=str(det.get("vlm_explanation") or ""),
            description=str(det.get("description") or ""),
            suggestion=suggestion,
        )
        db.add(hazard)
        db.flush()
        db.add(
            WorkOrder(
                hazard_id=hazard.id,
                title=f"整改任务：{hazard_type}",
                status=WorkOrderStatus.PENDING.value,
            )
        )


def create_events(
    db: Session,
    inspection: Inspection,
    detections: list[dict],
    *,
    source: str,
    image_path: str,
    frame_time: float | None = None,
) -> None:
    for det in detections:
        db.add(
            InspectionEvent(
                inspection_id=inspection.id,
                timestamp=datetime.utcnow(),
                risk_type=str(det.get("type") or det.get("hazard_type") or "未知隐患"),
                risk_level=str(det.get("risk_level") or "中"),
                confidence=float(det.get("confidence") or 0.0),
                image_path=image_path,
                bbox=json.dumps(det.get("bbox") or [], ensure_ascii=False),
                location=str(det.get("location") or "未知区域"),
                frame_time=frame_time,
                source=source,
            )
        )


def to_image_abs_path(public_path: str | None) -> Path | None:
    if not public_path or not str(public_path).startswith("/uploads/"):
        return None
    abs_path = to_absolute_upload_path(str(public_path))
    return abs_path if abs_path.exists() else None


def build_inspection_ai_context(inspection: Inspection) -> dict:
    payload = serialize_inspection(inspection)
    payload["event_count"] = len(inspection.events or [])
    return payload


def build_work_order_ai_context(
    work_order: WorkOrder,
    *,
    after_hazards: list[dict],
    after_score: dict,
) -> dict:
    latest_review = sorted(work_order.reviews, key=lambda item: item.created_at, reverse=True)[0]
    inspection = work_order.hazard.inspection
    before_quantified = quantify_hazard_record(work_order.hazard, inspection=inspection)
    return {
        "work_order_id": work_order.id,
        "before_hazard_type": work_order.hazard.hazard_type,
        "before_description": work_order.hazard.description,
        "before_score": int(inspection.safety_score or 70) if inspection else 70,
        "before_risk_score": before_quantified["risk_score"],
        "before_scene_profile": before_quantified["scene_profile"]["name"],
        "before_dominant_factors": before_quantified["dominant_factors"],
        "after_score": int(after_score["score"]),
        "after_hazards": after_hazards,
        "after_total_risk_score": sum(int(item.get("risk_score") or 0) for item in after_hazards),
        "review_reason": latest_review.reason,
        "review_success": latest_review.is_success,
    }


def review_detections_with_vlm(
    frame: np.ndarray,
    detections: list[dict],
    *,
    scene_name: str,
    max_reviews: int | None = None,
) -> list[dict]:
    reviewed = doubao_service.review_detections_from_frame(
        frame,
        detections,
        scene_name=scene_name,
        max_reviews=max_reviews,
    )
    return reviewed or detections


def dedupe_detections_by_type(detections: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}
    for item in detections or []:
        hazard_type = str(item.get("type") or item.get("hazard_type") or "").strip()
        if not hazard_type:
            continue
        if hazard_type not in merged or float(item.get("confidence") or 0.0) > float(
            merged[hazard_type].get("confidence") or 0.0
        ):
            merged[hazard_type] = dict(item)
    return list(merged.values())


def detection_iou(box_a: list | None, box_b: list | None) -> float:
    a = parse_bbox(box_a)
    b = parse_bbox(box_b)
    if len(a) != 4 or len(b) != 4:
        return 0.0
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    inter_x1, inter_y1 = max(ax1, bx1), max(ay1, by1)
    inter_x2, inter_y2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, inter_x2 - inter_x1) * max(0.0, inter_y2 - inter_y1)
    union = max(1.0, (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter)
    return inter / union


def merge_detection_results(*groups: list[dict]) -> list[dict]:
    merged: list[dict] = []
    for group in groups:
        for item in group or []:
            hazard_type = str(item.get("type") or item.get("hazard_type") or "").strip()
            if not hazard_type:
                continue
            current = dict(item)
            match_idx = next(
                (
                    idx
                    for idx, existing in enumerate(merged)
                    if str(existing.get("type") or existing.get("hazard_type") or "") == hazard_type
                    and detection_iou(existing.get("bbox"), current.get("bbox")) >= 0.55
                ),
                None,
            )
            if match_idx is None:
                merged.append(current)
                continue

            existing = merged[match_idx]
            existing_conf = float(existing.get("confidence") or 0.0)
            current_conf = float(current.get("confidence") or 0.0)
            winner = current if current_conf > existing_conf else existing
            loser = existing if winner is current else current
            combined_tags = list(
                dict.fromkeys(list(winner.get("analysis_tags") or []) + list(loser.get("analysis_tags") or []))
            )
            winner["analysis_tags"] = combined_tags
            winner["detection_source"] = " + ".join(
                value
                for value in dict.fromkeys(
                    [
                        str(winner.get("detection_source") or "").strip(),
                        str(loser.get("detection_source") or "").strip(),
                    ]
                )
                if value
            )
            merged[match_idx] = winner
    merged.sort(key=lambda item: (str(item.get("risk_level") or "") == "高", float(item.get("confidence") or 0.0)), reverse=True)
    return merged


def clamp_detection_box(raw_box: list[int], width: int, height: int) -> list[int]:
    if len(raw_box) != 4:
        return []
    x1, y1, x2, y2 = [int(value) for value in raw_box]
    x1 = max(0, min(x1, width - 1))
    y1 = max(0, min(y1, height - 1))
    x2 = max(x1 + 1, min(x2, width))
    y2 = max(y1 + 1, min(y2, height))
    return [x1, y1, x2, y2]


def union_detection_boxes(boxes: list[list[int]], width: int, height: int) -> list[int]:
    sanitized = [clamp_detection_box(box, width, height) for box in boxes]
    sanitized = [box for box in sanitized if box]
    if not sanitized:
        return []
    return [
        min(box[0] for box in sanitized),
        min(box[1] for box in sanitized),
        max(box[2] for box in sanitized),
        max(box[3] for box in sanitized),
    ]


def detection_box_area_ratio(box: list[int], width: int, height: int) -> float:
    if len(box) != 4:
        return 0.0
    x1, y1, x2, y2 = box
    return max(1, (x2 - x1) * (y2 - y1)) / max(1, width * height)


def detection_box_gap_ratio(box_a: list[int], box_b: list[int], width: int, height: int) -> float:
    if len(box_a) != 4 or len(box_b) != 4:
        return 1.0
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    dx = max(bx1 - ax2, ax1 - bx2, 0)
    dy = max(by1 - ay2, ay1 - by2, 0)
    return float(np.hypot(dx, dy)) / max(1.0, float(np.hypot(width, height)))


def contour_candidate_boxes(
    mask: np.ndarray,
    *,
    width: int,
    height: int,
    min_area: float,
    max_area_ratio: float,
    min_extent: float = 0.12,
) -> list[list[int]]:
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: list[tuple[float, list[int]]] = []
    for contour in contours:
        area = float(cv2.contourArea(contour))
        if area < min_area:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        if w < 8 or h < 8:
            continue
        bbox = clamp_detection_box([x, y, x + w, y + h], width, height)
        if not bbox:
            continue
        bbox_area = max(1, (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]))
        area_ratio = bbox_area / max(1, width * height)
        extent = area / bbox_area
        if area_ratio > max_area_ratio or extent < min_extent:
            continue
        boxes.append((area, bbox))
    boxes.sort(key=lambda item: item[0], reverse=True)
    return [box for _, box in boxes]


def detect_realtime_visual_fallback(frame: np.ndarray) -> list[dict]:
    """Lightweight local guardrail for electrical desktop scenes when models miss."""
    if not REALTIME_VISUAL_FALLBACK_ENABLED or frame is None or frame.size == 0:
        return []

    height, width = frame.shape[:2]
    if width < 160 or height < 120:
        return []

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 50, 150)
    edge_density = float(np.count_nonzero(edges)) / max(1, width * height)
    min_line_length = max(28, int(min(width, height) * 0.12))
    lines = cv2.HoughLinesP(
        edges,
        1,
        np.pi / 180,
        threshold=34,
        minLineLength=min_line_length,
        maxLineGap=12,
    )
    line_segments = [] if lines is None else [line[0].tolist() for line in lines]
    line_count = len(line_segments)

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    white_mask = cv2.inRange(hsv, np.array([0, 0, 135]), np.array([180, 82, 255]))
    white_mask = cv2.morphologyEx(white_mask, cv2.MORPH_CLOSE, kernel, iterations=1)
    dark_mask = cv2.inRange(hsv, np.array([0, 0, 0]), np.array([180, 255, 88]))
    dark_mask = cv2.morphologyEx(dark_mask, cv2.MORPH_CLOSE, kernel, iterations=1)
    saturated_mask = (
        cv2.inRange(hsv, np.array([35, 60, 55]), np.array([95, 255, 255]))
        | cv2.inRange(hsv, np.array([0, 80, 55]), np.array([14, 255, 255]))
        | cv2.inRange(hsv, np.array([162, 80, 55]), np.array([180, 255, 255]))
    )
    saturated_mask = cv2.morphologyEx(saturated_mask, cv2.MORPH_OPEN, kernel, iterations=1)

    bright_regions = [
        box
        for box in contour_candidate_boxes(
            white_mask,
            width=width,
            height=height,
            min_area=max(120, width * height * 0.00045),
            max_area_ratio=0.18,
            min_extent=0.18,
        )
        if (box[2] - box[0] >= 22 and box[3] - box[1] >= 10)
    ][:5]
    dark_regions = [
        box
        for box in contour_candidate_boxes(
            dark_mask,
            width=width,
            height=height,
            min_area=max(100, width * height * 0.00035),
            max_area_ratio=0.14,
            min_extent=0.10,
        )
        if not (box[1] <= height * 0.04 and detection_box_area_ratio(box, width, height) > 0.08)
    ][:5]
    liquid_like_regions = [
        box
        for box in contour_candidate_boxes(
            saturated_mask,
            width=width,
            height=height,
            min_area=max(100, width * height * 0.00035),
            max_area_ratio=0.045,
            min_extent=0.16,
        )
        if detection_box_area_ratio(box, width, height) >= 0.008
        and max((box[2] - box[0]) / max(1, box[3] - box[1]), (box[3] - box[1]) / max(1, box[2] - box[0])) <= 4.5
    ][:4]

    line_box = []
    if line_segments:
        points_x = [value for x1, _, x2, _ in line_segments for value in (x1, x2)]
        points_y = [value for _, y1, _, y2 in line_segments for value in (y1, y2)]
        line_box = clamp_detection_box(
            [min(points_x) - 10, min(points_y) - 10, max(points_x) + 10, max(points_y) + 10],
            width,
            height,
        )

    cable_signal = line_count >= 7 and edge_density >= 0.008
    electrical_surface_signal = bool(bright_regions) and (line_count >= 5 or bool(dark_regions))
    if not (cable_signal or electrical_surface_signal):
        return []

    detections: list[dict] = []

    if cable_signal:
        wire_box = union_detection_boxes([line_box, *dark_regions[:2]], width, height)
        if wire_box and detection_box_area_ratio(wire_box, width, height) > 0.55:
            wire_box = union_detection_boxes(dark_regions[:3], width, height) or line_box
        if wire_box and detection_box_area_ratio(wire_box, width, height) <= 0.55:
            detections.append(
                {
                    "type": "电线杂乱",
                    "risk_level": "中",
                    "confidence": round(min(0.86, 0.54 + min(line_count, 18) * 0.012 + len(dark_regions) * 0.03), 2),
                    "bbox": wire_box,
                    "description": "实时画面中存在多条线缆交叉或集中堆叠，可能造成绊倒、绝缘磨损或短路风险。",
                    "location": "摄像头巡检区域",
                    "validator": "实时电气规则兜底",
                    "evidence": f"model-empty fallback: lines={line_count}, edge={edge_density:.3f}, dark_regions={len(dark_regions)}",
                    "analysis_tags": ["realtime-visual-fallback", "wire-texture", f"lines={line_count}"],
                    "detection_source": "Realtime visual fallback",
                }
            )

    if electrical_surface_signal and (len(bright_regions) >= 2 or dark_regions):
        strip_box = union_detection_boxes([*bright_regions[:2], *dark_regions[:2]], width, height)
        if strip_box and detection_box_area_ratio(strip_box, width, height) > 0.45:
            strip_box = union_detection_boxes([*bright_regions[:1], *dark_regions[:1]], width, height)
        if strip_box and detection_box_area_ratio(strip_box, width, height) <= 0.45:
            detections.append(
                {
                    "type": "插线板串联",
                    "risk_level": "高",
                    "confidence": round(min(0.82, 0.58 + len(bright_regions) * 0.035 + min(line_count, 16) * 0.008), 2),
                    "bbox": strip_box,
                    "description": "实时画面中存在插排、电源适配器与线缆集中连接，疑似临时串接或过载用电场景。",
                    "location": "摄像头巡检区域",
                    "validator": "实时电气规则兜底",
                    "evidence": f"model-empty fallback: bright_regions={len(bright_regions)}, dark_regions={len(dark_regions)}, lines={line_count}",
                    "analysis_tags": ["realtime-visual-fallback", "power-strip", "cable-cluster"],
                    "detection_source": "Realtime visual fallback",
                }
            )

    electrical_boxes = [*bright_regions[:3], *dark_regions[:2]]
    for liquid_box in liquid_like_regions:
        nearest_gap = min((detection_box_gap_ratio(liquid_box, box, width, height) for box in electrical_boxes), default=1.0)
        if nearest_gap > 0.20:
            continue
        risk_box = union_detection_boxes([liquid_box, *electrical_boxes[:2]], width, height)
        if not risk_box or detection_box_area_ratio(risk_box, width, height) > 0.70:
            continue
        detections.append(
            {
                "type": "液体靠近电器",
                "risk_level": "高",
                "confidence": round(min(0.84, 0.62 + (0.20 - nearest_gap) * 0.6), 2),
                "bbox": risk_box,
                "description": "实时画面中有疑似饮料、瓶罐或液体容器靠近电源设备，存在漏电、短路或触电风险。",
                "location": "摄像头巡检区域",
                "validator": "实时电气规则兜底",
                "evidence": f"model-empty fallback: liquid_like=1, nearest_gap={nearest_gap:.3f}",
                "analysis_tags": ["realtime-visual-fallback", "liquid", "electric-near"],
                "detection_source": "Realtime visual fallback",
            }
        )
        break

    return detections


def detect_hazards_with_engine(
    frame: np.ndarray,
    *,
    scene_name: str,
    review_limit: int = 4,
    profile: str = "image",
) -> list[dict]:
    if frame is None or frame.size == 0:
        return []

    effective_review_limit = max(0, int(review_limit))
    allow_vlm_fallback = IMAGE_ALLOW_VLM_FALLBACK
    if profile == "video":
        allow_vlm_fallback = VIDEO_ALLOW_VLM_FALLBACK
    elif profile == "realtime":
        allow_vlm_fallback = REALTIME_ALLOW_VLM_FALLBACK

    if profile == "realtime":
        detections = merge_detection_results(
            yolo_service.detect_frame(frame),
            enhanced_vision_service.detect_frame(frame, profile=profile),
        )
        if not detections:
            detections = detect_realtime_visual_fallback(frame)
        if not detections and allow_vlm_fallback and doubao_service.detection_enabled:
            detections = doubao_service.detect_hazards_from_frame(frame, scene_name=scene_name)
        return enrich_detections_with_ai(frame, detections, scene_name=scene_name, skip_text_ai=True)

    detections = merge_detection_results(
        yolo_service.detect_frame(frame),
        enhanced_vision_service.detect_frame(frame, profile=profile),
    )
    if detections:
        if effective_review_limit > 0:
            detections = review_detections_with_vlm(
                frame,
                detections,
                scene_name=scene_name,
                max_reviews=effective_review_limit,
            )
        return enrich_detections_with_ai(frame, detections, scene_name=scene_name, skip_text_ai=True)

    if allow_vlm_fallback and doubao_service.detection_enabled:
        detections = doubao_service.detect_hazards_from_frame(frame, scene_name=scene_name)
        if detections and effective_review_limit > 0:
            detections = review_detections_with_vlm(
                frame,
                detections,
                scene_name=scene_name,
                max_reviews=effective_review_limit,
            )
        return enrich_detections_with_ai(frame, detections, scene_name=scene_name, skip_text_ai=True)

    return []


def send_high_risk_webhooks(
    detections: list[dict],
    *,
    image_path: str,
    camera: str,
) -> list[dict]:
    return webhook_alert_service.send_high_risk_alerts(
        detections,
        image_path=image_path,
        camera=camera,
    )


def build_bigscreen_payload(db: Session) -> dict:
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    overview = build_overview(db)
    analysis = build_risk_analysis(db, days=7)
    device_overview = build_device_overview(db)
    inspections = (
        db.query(Inspection)
        .options(selectinload(Inspection.hazards))
        .order_by(Inspection.created_at.desc())
        .limit(20)
        .all()
    )
    latest = inspections[0] if inspections else None

    hazard_distribution: dict[str, int] = {}
    logs: list[dict] = []
    for inspection in inspections:
        for hazard in sorted(inspection.hazards, key=lambda item: item.created_at, reverse=True):
            hazard_distribution[hazard.hazard_type] = hazard_distribution.get(hazard.hazard_type, 0) + 1
            logs.append(
                {
                    "id": f"{inspection.id}-{hazard.id}",
                    "time": inspection.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "location": hazard.location,
                    "risk_type": hazard.hazard_type,
                    "risk_level": hazard.risk_level,
                    "image_path": inspection.image_path,
                    "vlm_explanation": hazard.vlm_explanation or "",
                }
            )
    logs = logs[:12]

    reviewed_total = db.query(Hazard).filter(Hazard.vlm_confirmed.isnot(None)).count()
    reviewed_true = db.query(Hazard).filter(Hazard.vlm_confirmed.is_(True)).count()
    vlm_accuracy = round((reviewed_true / reviewed_total) * 100, 2) if reviewed_total else 0.0

    env_temp = round(24 + (now.second % 6) * 0.4, 1)
    env_humidity = round(48 + (now.minute % 8) * 1.6, 1)
    earliest = db.query(Inspection).order_by(Inspection.created_at.asc()).first()
    running_days = max(1, (now.date() - earliest.created_at.date()).days + 1) if earliest else 1
    today_frame_count = db.query(InspectionEvent).filter(InspectionEvent.timestamp >= today_start).count()

    latest_payload = serialize_inspection(latest) if latest else None
    latest_high_risk = None
    if latest_payload:
        latest_high_risk = next((item for item in latest_payload.get("hazards", []) if item.get("risk_level") == "高"), None)

    return {
        "header": {
            "current_time": now.strftime("%Y-%m-%d %H:%M:%S"),
            "running_days": running_days,
            "temperature": env_temp,
            "humidity": env_humidity,
        },
        "metrics": {
            "today_frame_count": today_frame_count,
            "current_hazard_count": len(latest_payload.get("hazards", [])) if latest_payload else 0,
            "vlm_accuracy": vlm_accuracy,
            "rectification_rate": overview.get("rectification_rate", 0.0),
        },
        "distribution": [{"name": key, "value": value} for key, value in hazard_distribution.items()],
        "trend": analysis.get("trend", []),
        "latest_inspection": latest_payload,
        "latest_high_risk": latest_high_risk,
        "logs": logs,
        "device_overview": device_overview,
    }


def ensure_sqlite_column(table_name: str, column_name: str, ddl: str) -> None:
    if not engine.url.drivername.startswith("sqlite"):
        return
    with engine.begin() as conn:
        rows = conn.exec_driver_sql(f"PRAGMA table_info({table_name})").fetchall()
        existing = {row[1] for row in rows}
        if column_name not in existing:
            conn.exec_driver_sql(f"ALTER TABLE {table_name} ADD COLUMN {ddl}")


def run_compat_migrations() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_sqlite_column("inspections", "media_type", "media_type TEXT DEFAULT '图片巡检'")
    ensure_sqlite_column("inspections", "source_name", "source_name TEXT")
    ensure_sqlite_column("inspections", "image_width", "image_width INTEGER")
    ensure_sqlite_column("inspections", "image_height", "image_height INTEGER")
    ensure_sqlite_column("inspections", "safety_score", "safety_score INTEGER DEFAULT 100")
    ensure_sqlite_column("inspections", "score_level", "score_level TEXT DEFAULT '安全'")

    ensure_sqlite_column("hazards", "confidence", "confidence REAL DEFAULT 0")
    ensure_sqlite_column("hazards", "bbox", "bbox TEXT DEFAULT '[]'")
    ensure_sqlite_column("hazards", "location", "location TEXT DEFAULT '未知区域'")
    ensure_sqlite_column("hazards", "vlm_confirmed", "vlm_confirmed BOOLEAN")
    ensure_sqlite_column("hazards", "vlm_explanation", "vlm_explanation TEXT")

    ensure_sqlite_column("reports", "pdf_path", "pdf_path TEXT")


@app.on_event("startup")
def startup() -> None:
    ORIGINAL_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    run_compat_migrations()


app.mount("/uploads", StaticFiles(directory=str(UPLOAD_ROOT)), name="uploads")


@app.get("/api/health")
def health():
    return {
        "message": "服务正常运行",
        "engine_status": build_pipeline_status(),
        "enhanced_detector_status": enhanced_vision_service.get_status(),
        "doubao_status": doubao_service.get_status(),
        "agent_status": ai_service.get_status(),
        "webhook_status": webhook_alert_service.get_status(),
    }


@app.post("/api/inspections/detect")
def upload_and_detect(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not is_upload_type(file, "image/", IMAGE_EXTENSIONS):
        raise HTTPException(status_code=400, detail="仅支持图片文件")

    origin_image = save_upload_file(file, ORIGINAL_DIR)
    public_path = to_public_upload_path(origin_image)
    frame = cv2.imread(str(origin_image))
    height, width = (frame.shape[:2] if frame is not None else (0, 0))
    detections = []
    if frame is not None:
        detections = detect_hazards_with_engine(
            frame,
            scene_name=file.filename or "图片巡检",
            review_limit=IMAGE_SYNC_REVIEW_LIMIT,
            profile="image",
        )
    score = calculate_safety_score(detections)

    inspection = Inspection(
        media_type="图片巡检",
        source_name=file.filename,
        image_path=public_path,
        image_width=width,
        image_height=height,
        safety_score=score["score"],
        score_level=score["score_level"],
    )
    db.add(inspection)
    db.flush()

    create_hazards_and_work_orders(db, inspection, detections)
    create_events(db, inspection, detections, source="图片巡检", image_path=public_path)
    db.commit()
    send_high_risk_webhooks(detections, image_path=public_path, camera=file.filename or "图片巡检")

    inspection = get_inspection_or_404(db, inspection.id)
    auto_report = None
    if AUTO_REPORT_ON_UPLOAD:
        try:
            auto_report = create_report_record(db, inspection, reuse_existing=True)
            inspection = get_inspection_or_404(db, inspection.id)
        except Exception:
            auto_report = None
    payload = serialize_inspection(inspection)
    if auto_report is not None:
        payload["latest_report"] = serialize_report(auto_report)
    return payload


@app.post("/api/video/detect")
def upload_video_and_detect(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not is_upload_type(file, "video/", VIDEO_EXTENSIONS):
        raise HTTPException(status_code=400, detail="仅支持视频文件")

    video_path = save_upload_file(file, VIDEO_DIR)
    public_video_path = to_public_upload_path(video_path)
    video_result = detect_video_by_sampling(
        video_path,
        yolo_service=yolo_service,
        sample_fps=VIDEO_SAMPLE_FPS,
        detection_callback=lambda frame, frame_index, fps: detect_hazards_with_engine(
            frame,
            scene_name=file.filename or "视频巡检",
            review_limit=VIDEO_SYNC_REVIEW_LIMIT,
            profile="video",
        ),
    )
    detections = video_result["all_detections"]
    score = calculate_safety_score(detections)

    inspection = Inspection(
        media_type="视频巡检",
        source_name=file.filename,
        image_path=public_video_path,
        image_width=video_result["width"],
        image_height=video_result["height"],
        safety_score=score["score"],
        score_level=score["score_level"],
    )
    db.add(inspection)
    db.flush()

    create_hazards_and_work_orders(db, inspection, detections)
    for frame_event in video_result["frame_events"]:
        create_events(
            db,
            inspection,
            frame_event["hazards"],
            source="视频巡检",
            image_path=public_video_path,
            frame_time=float(frame_event["timestamp"]),
        )
    db.commit()
    send_high_risk_webhooks(detections, image_path=public_video_path, camera=file.filename or "视频巡检")

    inspection = get_inspection_or_404(db, inspection.id)
    auto_report = None
    if AUTO_REPORT_ON_UPLOAD:
        try:
            auto_report = create_report_record(db, inspection, reuse_existing=True)
            inspection = get_inspection_or_404(db, inspection.id)
        except Exception:
            auto_report = None
    return {
        "inspection": serialize_inspection(inspection),
        "latest_report": serialize_report(auto_report) if auto_report is not None else None,
        "video_result": {
            "duration": video_result["duration"],
            "fps": video_result["fps"],
            "width": video_result["width"],
            "height": video_result["height"],
            "sample_fps": video_result["sample_fps"],
            "frame_events": video_result["frame_events"],
        },
    }


@app.post("/api/video/realtime-frame")
def detect_realtime_frame(
    file: UploadFile = File(...),
    inspection_id: int | None = Form(default=None),
    location: str = Form(default="摄像头区域"),
    db: Session = Depends(get_db),
):
    if not is_upload_type(file, "image/", IMAGE_EXTENSIONS):
        raise HTTPException(status_code=400, detail="仅支持图片帧")

    image_bytes = file.file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="图片帧不能为空")
    frame = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(status_code=400, detail="图片帧解析失败")

    snapshot_path = VIDEO_DIR / "realtime_latest.jpg"
    cv2.imwrite(str(snapshot_path), frame)
    snapshot_public_path = to_public_upload_path(snapshot_path)
    updated_at = datetime.utcnow().isoformat()
    event_image_path = snapshot_public_path

    fast_detections = detect_hazards_with_engine(
        frame,
        scene_name=location or "摄像头区域",
        review_limit=2,
        profile="realtime",
    )
    h, w = frame.shape[:2]
    for det in fast_detections:
        det["location"] = location

    review_bundle = realtime_agent.process_frame(
        frame,
        fast_detections,
        session_key=f"camera::{location or 'default'}",
        scene_name=location or "摄像头区域",
        location=location or "摄像头区域",
    )
    detections = review_bundle["hazards"]
    committed_detections = review_bundle["committed_hazards"]
    score = calculate_safety_score(detections)

    inspection = None
    if inspection_id is None:
        inspection = Inspection(
            media_type="视频巡检",
            source_name="摄像头实时巡检",
            image_path=snapshot_public_path,
            image_width=w,
            image_height=h,
            safety_score=score["score"],
            score_level=score["score_level"],
        )
        db.add(inspection)
        db.flush()
        inspection_id = inspection.id
    else:
        inspection = db.query(Inspection).filter(Inspection.id == inspection_id).first()
        if inspection is None:
            raise HTTPException(status_code=404, detail="实时巡检会话不存在")
        inspection.safety_score = score["score"]
        inspection.score_level = score["score_level"]
        inspection.image_path = snapshot_public_path
        inspection.image_width = w
        inspection.image_height = h

    existing_types = (
        set(
            r[0]
            for r in db.query(Hazard.hazard_type)
            .filter(Hazard.inspection_id == inspection_id)
            .all()
        )
        if inspection_id
        else set()
    )
    if committed_detections:
        event_snapshot_path = VIDEO_DIR / f"realtime_event_{datetime.utcnow().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
        cv2.imwrite(str(event_snapshot_path), frame)
        event_image_path = to_public_upload_path(event_snapshot_path)
    new_detections = [d for d in committed_detections if str(d.get("type")) not in existing_types]
    if inspection:
        create_hazards_and_work_orders(db, inspection, new_detections)
        create_events(db, inspection, committed_detections, source="视频巡检", image_path=event_image_path)
    db.commit()

    update_realtime_state(
        inspection_id=inspection_id,
        image_path=snapshot_public_path,
        image_width=w,
        image_height=h,
        hazards=detections,
        committed_hazards=committed_detections,
        safety_score=score["score"],
        score_level=str(score["score_level"]),
        location=location or "摄像头区域",
        updated_at=updated_at,
        pending_reviews=int(review_bundle.get("pending_reviews") or 0),
        pipeline_mode="hybrid",
    )

    alert_image_path = event_image_path
    if any(str(item.get("risk_level")) == "高" for item in committed_detections):
        snapshot_path = ORIGINAL_DIR / f"realtime_{datetime.utcnow().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
        cv2.imwrite(str(snapshot_path), frame)
        alert_image_path = to_public_upload_path(snapshot_path)
    send_high_risk_webhooks(committed_detections, image_path=alert_image_path, camera=location or "摄像头区域")

    scene_assessment = build_scene_assessment(
        detections,
        score=int(score["score"]),
        score_level=str(score["score_level"]),
        engine_status=build_pipeline_status(),
    )

    return {
        "inspection_id": inspection_id,
        "timestamp": updated_at,
        "image_path": snapshot_public_path,
        "image_width": w,
        "image_height": h,
        "hazards": detections,
        "committed_hazards": committed_detections,
        "pending_reviews": int(review_bundle.get("pending_reviews") or 0),
        "pipeline_mode": "hybrid",
        "safety_score": score["score"],
        "score_level": score["score_level"],
        "scene_summary": scene_assessment["scene_summary"],
        "priority_actions": scene_assessment["priority_actions"],
        "prevention_checklist": scene_assessment["prevention_checklist"],
        "engine_status": scene_assessment["engine_status"],
    }

@app.get("/api/inspections")
def list_inspections(db: Session = Depends(get_db)):
    inspections = (
        db.query(Inspection)
        .options(selectinload(Inspection.hazards).selectinload(Hazard.work_orders))
        .order_by(Inspection.created_at.desc())
        .all()
    )
    return [serialize_inspection(item) for item in inspections]


@app.delete("/api/inspections/clear")
@app.post("/api/inspections/clear")
def clear_inspections(db: Session = Depends(get_db)):
    db.query(Review).delete(synchronize_session=False)
    db.query(WorkOrder).delete(synchronize_session=False)
    db.query(InspectionEvent).delete(synchronize_session=False)
    db.query(Hazard).delete(synchronize_session=False)
    db.query(Report).delete(synchronize_session=False)
    db.query(Inspection).delete(synchronize_session=False)
    db.commit()
    return {"message": "巡检记录已清空"}


@app.get("/api/inspections/{inspection_id:int}")
def get_inspection(inspection_id: int, db: Session = Depends(get_db)):
    inspection = get_inspection_or_404(db, inspection_id)
    return serialize_inspection(inspection)


@app.get("/api/inspections/{inspection_id:int}/events")
def get_inspection_events(inspection_id: int, db: Session = Depends(get_db)):
    inspection = get_inspection_or_404(db, inspection_id)
    events = (
        db.query(InspectionEvent)
        .filter(InspectionEvent.inspection_id == inspection.id)
        .order_by(InspectionEvent.timestamp.desc())
        .all()
    )
    return [
        {
            "id": item.id,
            "timestamp": item.timestamp,
            "risk_type": item.risk_type,
            "risk_level": item.risk_level,
            "confidence": item.confidence,
            "image_path": item.image_path,
            "bbox": parse_bbox(item.bbox),
            "location": item.location,
            "frame_time": item.frame_time,
            "source": item.source,
        }
        for item in events
    ]


@app.post("/api/inspections/{inspection_id:int}/multimodal-review")
def run_multimodal_review(inspection_id: int, db: Session = Depends(get_db)):
    inspection = get_inspection_or_404(db, inspection_id)
    payload = build_inspection_ai_context(inspection)
    image_path = to_image_abs_path(inspection.image_path) if inspection.media_type == "图片巡检" else None
    return ai_service.generate_multimodal_review(payload, image_path=image_path)


@app.post("/api/inspections/{inspection_id:int}/scene-explanation")
def run_scene_explanation(inspection_id: int, db: Session = Depends(get_db)):
    inspection = get_inspection_or_404(db, inspection_id)
    payload = build_inspection_ai_context(inspection)
    image_path = to_image_abs_path(inspection.image_path) if inspection.media_type == "图片巡检" else None
    return ai_service.generate_scene_explanation(payload, image_path=image_path)


@app.post("/api/hazards/{hazard_id:int}/risk-assessment")
def run_hazard_risk_assessment(hazard_id: int, db: Session = Depends(get_db)):
    hazard = get_hazard_or_404(db, hazard_id)
    scene_description = build_scene_description(inspection=hazard.inspection, hazard=hazard)
    image_path, should_cleanup = build_hazard_image_path(hazard)
    try:
        result = ai_service.judge_risk_level(
            hazard_type=hazard.hazard_type,
            scene_description=scene_description,
            current_risk_level=hazard.risk_level,
            image_path=image_path,
            image_hint=hazard.description,
        )
    finally:
        if should_cleanup:
            cleanup_temp_path(image_path)

    hazard.risk_level = str(result.get("risk_level") or hazard.risk_level or "中")
    db.commit()
    db.refresh(hazard)
    quantified = quantify_hazard_record(hazard, inspection=hazard.inspection)
    return {
        "hazard_id": hazard.id,
        "hazard_type": hazard.hazard_type,
        "scene_description": scene_description,
        "risk_level": hazard.risk_level,
        "risk_reason": str(result.get("risk_reason") or ""),
        "risk_score": quantified["risk_score"],
        "risk_band": quantified["risk_band"],
        "governance_priority": quantified["governance_priority"],
        "scene_profile": quantified["scene_profile"],
        "evidence_items": quantified["evidence_items"],
    }


@app.post("/api/hazards/{hazard_id:int}/rectification-suggestion")
def run_hazard_rectification_suggestion(hazard_id: int, db: Session = Depends(get_db)):
    hazard = get_hazard_or_404(db, hazard_id)
    scene_description = build_scene_description(inspection=hazard.inspection, hazard=hazard)
    result = ai_service.generate_rectification_advice(
        hazard_type=hazard.hazard_type,
        risk_level=hazard.risk_level,
        scene_description=scene_description,
        hazard_description=hazard.description,
    )
    hazard.suggestion = str(
        result.get("summary")
        or "；".join(str(item).strip() for item in result.get("measures", []) if str(item).strip())
        or hazard.suggestion
    )
    db.commit()
    db.refresh(hazard)
    quantified = quantify_hazard_record(hazard, inspection=hazard.inspection)
    return {
        "hazard_id": hazard.id,
        "hazard_type": hazard.hazard_type,
        "risk_level": hazard.risk_level,
        "scene_description": scene_description,
        "suggestion": hazard.suggestion,
        "measures": [str(item).strip() for item in result.get("measures", []) if str(item).strip()],
        "risk_score": quantified["risk_score"],
        "governance_priority": quantified["governance_priority"],
        "scene_profile": quantified["scene_profile"],
    }


@app.post("/api/hazards/{hazard_id:int}/knowledge-explanation")
def run_hazard_knowledge_explanation(hazard_id: int, db: Session = Depends(get_db)):
    hazard = get_hazard_or_404(db, hazard_id)
    scene_description = build_scene_description(inspection=hazard.inspection, hazard=hazard)
    image_path, should_cleanup = build_hazard_image_path(hazard)
    try:
        result = ai_service.generate_safety_explanation(
            hazard_type=hazard.hazard_type,
            risk_level=hazard.risk_level,
            scene_description=scene_description,
            image_path=image_path,
        )
    finally:
        if should_cleanup:
            cleanup_temp_path(image_path)

    quantified = quantify_hazard_record(hazard, inspection=hazard.inspection)
    return {
        "hazard_id": hazard.id,
        "hazard_type": hazard.hazard_type,
        "risk_level": hazard.risk_level,
        "scene_description": scene_description,
        "risk_reason": str(result.get("risk_reason") or ""),
        "possible_consequences": [
            str(item).strip()
            for item in result.get("possible_consequences", [])
            if str(item).strip()
        ],
        "prevention_focus": [
            str(item).strip()
            for item in result.get("prevention_focus", [])
            if str(item).strip()
        ],
        "risk_score": quantified["risk_score"],
        "scene_profile": quantified["scene_profile"],
        "evidence_items": quantified["evidence_items"],
    }


@app.get("/api/work-orders")
def list_work_orders(db: Session = Depends(get_db)):
    work_orders = (
        db.query(WorkOrder)
        .options(
            selectinload(WorkOrder.hazard).selectinload(Hazard.inspection),
            selectinload(WorkOrder.reviews),
        )
        .order_by(WorkOrder.created_at.desc())
        .all()
    )
    return [serialize_work_order(order) for order in work_orders]


@app.post("/api/work-orders/{work_order_id}/start")
def start_work_order(work_order_id: int, db: Session = Depends(get_db)):
    work_order = get_work_order_or_404(db, work_order_id)
    changed = False
    if work_order.status in {WorkOrderStatus.PENDING.value, WorkOrderStatus.FAILED.value}:
        work_order.status = WorkOrderStatus.IN_PROGRESS.value
        changed = True
        db.commit()
    db.refresh(work_order)
    if changed:
        send_work_order_webhook(work_order, action="工单已进入整改中")
    return serialize_work_order(work_order)


@app.post("/api/work-orders/{work_order_id}/review")
def review_work_order(
    work_order_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)
):
    if not is_upload_type(file, "image/", IMAGE_EXTENSIONS):
        raise HTTPException(status_code=400, detail="仅支持图片文件")

    work_order = get_work_order_or_404(db, work_order_id)
    review_image = save_upload_file(file, REVIEW_DIR)
    review_public_path = to_public_upload_path(review_image)

    review_result = ai_service.evaluate_rectification(
        hazard_type=work_order.hazard.hazard_type,
        original_description=work_order.hazard.description,
        review_image_path=review_image,
    )
    review = Review(
        work_order_id=work_order.id,
        image_path=review_public_path,
        is_success=review_result["is_success"],
        reason=review_result["reason"],
    )
    db.add(review)

    work_order.status = (
        WorkOrderStatus.COMPLETED.value if review_result["is_success"] else WorkOrderStatus.FAILED.value
    )
    db.commit()
    db.refresh(work_order)
    db.refresh(review)
    send_work_order_webhook(work_order, action="整改复核完成", review=review)
    return {
        "work_order_id": work_order.id,
        "status": work_order.status,
        "review": serialize_review(review),
    }


@app.post("/api/work-orders/{work_order_id}/compare")
def compare_work_order_rectification(work_order_id: int, db: Session = Depends(get_db)):
    work_order = get_work_order_or_404(db, work_order_id)
    if not work_order.reviews:
        raise HTTPException(status_code=400, detail="该工单尚未上传整改后图片")

    latest_review = sorted(work_order.reviews, key=lambda item: item.created_at, reverse=True)[0]
    inspection = work_order.hazard.inspection
    before_quantified = quantify_hazard_record(work_order.hazard, inspection=inspection)
    after_image_path = to_image_abs_path(latest_review.image_path)
    if after_image_path is None:
        raise HTTPException(status_code=404, detail="整改后图片不存在")

    after_frame = cv2.imread(str(after_image_path))
    after_hazards = (
        detect_hazards_with_engine(
            after_frame,
            scene_name=f"整改复核#{work_order.id}",
            review_limit=3,
        )
        if after_frame is not None
        else []
    )
    after_score = calculate_safety_score(after_hazards)
    payload = build_work_order_ai_context(
        work_order,
        after_hazards=after_hazards,
        after_score=after_score,
    )

    before_image_path = None
    if work_order.hazard.inspection and work_order.hazard.inspection.media_type == "图片巡检":
        before_image_path = to_image_abs_path(work_order.hazard.inspection.image_path)

    ai_compare = ai_service.compare_before_after(
        payload,
        before_image_path=before_image_path,
        after_image_path=after_image_path,
    )
    before_type = str(work_order.hazard.hazard_type or "")
    after_primary = [
        item
        for item in after_hazards
        if str(item.get("type") or item.get("hazard_type") or "") == before_type
    ]
    after_primary_risk_score = max((int(item.get("risk_score") or 0) for item in after_primary), default=0)
    residual_risk_score = sum(int(item.get("risk_score") or 0) for item in after_hazards)
    residual_high_risks = [
        item for item in after_hazards if int(item.get("risk_score") or 0) >= 70 or str(item.get("risk_level")) == "高"
    ]
    risk_delta = max(0, int(before_quantified["risk_score"]) - after_primary_risk_score)
    resolved = after_primary_risk_score == 0 and bool(latest_review.is_success)
    if resolved and not residual_high_risks:
        closure_quality = "根因消除"
    elif not after_primary and latest_review.is_success:
        closure_quality = "主风险已消除"
    elif risk_delta >= 20:
        closure_quality = "风险下降明显"
    else:
        closure_quality = "仍需继续整改"

    improvement_score = int(
        max(
            0,
            min(
                100,
                round(
                    risk_delta * 0.9
                    + (12 if latest_review.is_success else -10)
                    - min(residual_risk_score, 40) * 0.25
                ),
            ),
        )
    )
    evidence_summary = (
        f"整改前主风险分 {before_quantified['risk_score']}，整改后同类主风险分 {after_primary_risk_score}，"
        f"残留总风险分 {residual_risk_score}。"
    )
    result = dict(ai_compare)
    result.update(
        {
            "resolved": resolved,
            "result_label": "整改有效" if resolved else ("部分改善" if risk_delta >= 15 else "仍需整改"),
            "improvement_score": improvement_score,
            "closure_quality": closure_quality,
            "before_risk_score": before_quantified["risk_score"],
            "after_primary_risk_score": after_primary_risk_score,
            "residual_risk_score": residual_risk_score,
            "risk_delta": risk_delta,
            "before_scene_profile": before_quantified["scene_profile"],
            "before_dominant_factors": before_quantified["dominant_factors"],
            "evidence_summary": evidence_summary,
            "remaining_hazards": after_hazards,
            "new_risks": [item for item in after_hazards if str(item.get("type") or "") != before_type],
        }
    )
    send_work_order_webhook(work_order, action="整改前后对比完成", comparison=result)
    return result


@app.get("/api/analysis/overview")
def get_overview(db: Session = Depends(get_db)):
    return build_overview(db)


@app.get("/api/analysis/risk")
def get_risk_analysis(days: int = Query(default=7, ge=3, le=30), db: Session = Depends(get_db)):
    return build_risk_analysis(db, days=days)


@app.get("/api/analysis/risk-forecast")
def get_risk_forecast(
    days: int = Query(default=7, ge=3, le=30),
    forecast_days: int = Query(default=3, ge=1, le=14),
    db: Session = Depends(get_db),
):
    analysis = build_risk_analysis(db, days=days)
    return forecast_risk_trend(analysis.get("trend", []), forecast_days=forecast_days)


@app.get("/api/devices/overview")
def get_device_overview(db: Session = Depends(get_db)):
    return build_device_overview(db)


@app.get("/api/bigscreen/summary")
def get_bigscreen_summary(db: Session = Depends(get_db)):
    return build_bigscreen_payload(db)


@app.get("/api/video/realtime-state")
def get_realtime_state():
    location = str(REALTIME_STATE.get("location") or "").strip()
    if not location:
        return REALTIME_STATE
    snapshot = realtime_agent.get_session_snapshot(f"camera::{location}")
    merged = dict(REALTIME_STATE)
    if snapshot.get("hazards"):
        merged["hazards"] = snapshot["hazards"]
    merged["pending_reviews"] = int(snapshot.get("pending_reviews") or 0)
    return merged


@app.post("/api/assistant/ask")
def ask_safety_assistant(payload: dict = Body(...), db: Session = Depends(get_db)):
    question = str(payload.get("question") or "").strip()
    inspection_id = payload.get("inspection_id")
    work_order_id = payload.get("work_order_id")

    context: dict = {}
    if inspection_id:
        inspection = get_inspection_or_404(db, int(inspection_id))
        inspection_payload = build_inspection_ai_context(inspection)
        recent_events = (
            db.query(InspectionEvent)
            .filter(InspectionEvent.inspection_id == inspection.id)
            .order_by(InspectionEvent.timestamp.desc())
            .limit(10)
            .all()
        )
        context.update(
            {
                "inspection_id": inspection.id,
                "safety_score": inspection_payload.get("safety_score"),
                "score_level": inspection_payload.get("score_level"),
                "hazards": inspection_payload.get("hazards"),
                "scene_summary": inspection_payload.get("scene_summary"),
                "priority_actions": inspection_payload.get("priority_actions"),
                "inspection_records": [
                    {
                        "timestamp": item.timestamp,
                        "risk_type": item.risk_type,
                        "risk_level": item.risk_level,
                        "location": item.location,
                        "source": item.source,
                    }
                    for item in recent_events
                ],
            }
        )

    if work_order_id:
        work_order = get_work_order_or_404(db, int(work_order_id))
        context.update(
            {
                "work_order_id": work_order.id,
                "work_order_status": work_order.status,
                "work_order_hazard_type": work_order.hazard.hazard_type,
                "work_order_risk_level": work_order.hazard.risk_level,
                "work_order_scene_description": build_scene_description(
                    inspection=work_order.hazard.inspection,
                    hazard=work_order.hazard,
                ),
                "work_order_latest_reviews": [serialize_review(item) for item in work_order.reviews[:3]],
            }
        )

    if not inspection_id:
        latest_inspections = (
            db.query(Inspection)
            .options(selectinload(Inspection.hazards))
            .order_by(Inspection.created_at.desc())
            .limit(5)
            .all()
        )
        context["system_snapshot"] = [
            {
                "inspection_id": item.id,
                "created_at": item.created_at,
                "safety_score": item.safety_score,
                "score_level": item.score_level,
                "hazards": [
                    {
                        "type": hazard.hazard_type,
                        "risk_level": hazard.risk_level,
                        "location": hazard.location,
                    }
                    for hazard in item.hazards[:5]
                ],
            }
            for item in latest_inspections
        ]

    return ai_service.answer_safety_question(question, context=context)


@app.post("/api/inspections/{inspection_id}/report")
def generate_report(inspection_id: int, db: Session = Depends(get_db)):
    inspection = (
        db.query(Inspection)
        .options(
            selectinload(Inspection.hazards).selectinload(Hazard.work_orders).selectinload(WorkOrder.reviews),
            selectinload(Inspection.events),
        )
        .filter(Inspection.id == inspection_id)
        .first()
    )
    if inspection is None:
        raise HTTPException(status_code=404, detail="巡检记录不存在")
    return serialize_report(create_report_record(db, inspection, reuse_existing=False))


@app.get("/api/reports/{report_id}")
def get_report(report_id: int, db: Session = Depends(get_db)):
    report = db.query(Report).filter(Report.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=404, detail="报告不存在")
    return serialize_report(report)


@app.get("/api/reports/{report_id}/pdf")
def export_report_pdf(report_id: int, db: Session = Depends(get_db)):
    report = db.query(Report).filter(Report.id == report_id).first()
    if report is None:
        raise HTTPException(status_code=404, detail="报告不存在")
    if not report.pdf_path:
        raise HTTPException(status_code=404, detail="报告PDF尚未生成")

    pdf_abs_path = to_absolute_upload_path(report.pdf_path)
    if not pdf_abs_path.exists():
        build_report_pdf(report.content, pdf_abs_path)

    return FileResponse(
        path=str(pdf_abs_path),
        media_type="application/pdf",
        filename=f"AI巡检报告_{report.inspection_id}_{report.id}.pdf",
    )















