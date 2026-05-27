from datetime import datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import Hazard, Inspection, InspectionEvent, WorkOrder, WorkOrderStatus
from .hazard_catalog import score_level_from_value
from .risk_engine import quantify_detection_risk, risk_deduction_from_score


def unique_hazards_for_score(detections: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}
    for item in detections:
        hazard_type = item.get("type") or item.get("hazard_type")
        if not hazard_type:
            continue
        current = merged.get(hazard_type)
        current_score = int(current.get("risk_score") or 0) if current else -1
        item_score = int(item.get("risk_score") or 0)
        if current is None or item_score > current_score or (
            item_score == current_score and float(item.get("confidence", 0)) > float(current.get("confidence", 0))
        ):
            merged[hazard_type] = item
    return list(merged.values())


def calculate_safety_score(detections: list[dict]) -> dict:
    scored: list[dict] = []
    for item in detections:
        current = dict(item)
        if current.get("risk_score") is None:
            scene_profile = current.get("scene_profile")
            quantified = quantify_detection_risk(
                hazard_type=str(current.get("type") or current.get("hazard_type") or "未知隐患"),
                risk_level=str(current.get("risk_level") or "中"),
                confidence=float(current.get("confidence") or 0.0),
                bbox=current.get("bbox") or [],
                image_width=int(current.get("image_width") or 0),
                image_height=int(current.get("image_height") or 0),
                scene_profile=scene_profile if isinstance(scene_profile, dict) and scene_profile.get("key") else None,
                scene_description=str(current.get("scene_description") or ""),
                source_name=str(current.get("source_name") or ""),
                media_type=str(current.get("media_type") or ""),
                stable_hits=int(current.get("stable_hits") or 1),
                vlm_confirmed=current.get("vlm_confirmed"),
                recurrence_count=int(current.get("recurrence_count") or 0),
                open_work_order_count=int(current.get("open_work_order_count") or 0),
                unresolved_same_type=int(current.get("unresolved_same_type") or 0),
                evidence=str(current.get("evidence") or current.get("risk_reason") or current.get("description") or ""),
                analysis_tags=list(current.get("analysis_tags") or []),
            )
            current.update(quantified)
        scored.append(current)

    deduplicated = unique_hazards_for_score(scored)
    total_deduction = sum(risk_deduction_from_score(int(item.get("risk_score") or 0)) for item in deduplicated)
    score = max(0, 100 - total_deduction)
    top_risk_score = max((int(item.get("risk_score") or 0) for item in deduplicated), default=0)
    avg_risk_score = round(
        sum(int(item.get("risk_score") or 0) for item in deduplicated) / max(1, len(deduplicated)),
        1,
    )
    return {
        "score": score,
        "score_level": score_level_from_value(score),
        "deduction": total_deduction,
        "top_risk_score": top_risk_score,
        "avg_risk_score": avg_risk_score,
    }


def build_overview(db: Session) -> dict:
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    inspection_count = db.query(Inspection).filter(Inspection.created_at >= today_start).count()
    hazard_count = (
        db.query(Hazard)
        .join(Inspection, Hazard.inspection_id == Inspection.id)
        .filter(Inspection.created_at >= today_start)
        .count()
    )
    total_orders = db.query(WorkOrder).count()
    fixed_orders = db.query(WorkOrder).filter(WorkOrder.status == WorkOrderStatus.COMPLETED.value).count()
    rectification_rate = round((fixed_orders / total_orders) * 100, 2) if total_orders else 0.0

    latest_inspection = db.query(Inspection).order_by(Inspection.created_at.desc()).first()
    latest_score = latest_inspection.safety_score if latest_inspection else 100
    latest_level = latest_inspection.score_level if latest_inspection else "安全"

    avg_score = db.query(func.avg(Inspection.safety_score)).scalar()
    avg_score_value = round(float(avg_score), 2) if avg_score is not None else 100.0
    return {
        "today_inspection_count": inspection_count,
        "today_hazard_count": hazard_count,
        "rectification_rate": rectification_rate,
        "environment_score": latest_score,
        "environment_score_level": latest_level,
        "average_score": avg_score_value,
    }


def build_risk_analysis(db: Session, days: int = 7) -> dict:
    end_date = datetime.now().date()
    start_date = end_date - timedelta(days=days - 1)
    start_dt = datetime.combine(start_date, datetime.min.time())

    rows = (
        db.query(func.date(InspectionEvent.timestamp).label("day"), func.count(InspectionEvent.id))
        .filter(InspectionEvent.timestamp >= start_dt)
        .group_by(func.date(InspectionEvent.timestamp))
        .all()
    )
    trend_map = {str(day): count for day, count in rows}
    trend = []
    for i in range(days):
        day = start_date + timedelta(days=i)
        day_str = day.strftime("%Y-%m-%d")
        trend.append({"date": day_str, "count": int(trend_map.get(day_str, 0))})

    risk_distribution_rows = (
        db.query(InspectionEvent.risk_level, func.count(InspectionEvent.id))
        .group_by(InspectionEvent.risk_level)
        .all()
    )
    distribution = {"高": 0, "中": 0, "低": 0}
    for level, count in risk_distribution_rows:
        distribution[str(level)] = int(count)

    fixed = db.query(WorkOrder).filter(WorkOrder.status == WorkOrderStatus.COMPLETED.value).count()
    unfixed = db.query(WorkOrder).filter(WorkOrder.status != WorkOrderStatus.COMPLETED.value).count()
    return {
        "trend": trend,
        "risk_distribution": distribution,
        "rectification": {"已整改": fixed, "未整改": unfixed},
    }


def forecast_risk_trend(trend: list[dict], forecast_days: int = 3) -> dict:
    normalized = [
        {"date": str(item.get("date")), "count": max(0, int(item.get("count") or 0))}
        for item in (trend or [])
        if item.get("date")
    ]
    if not normalized:
        normalized = [{"date": datetime.now().strftime("%Y-%m-%d"), "count": 0}]

    counts = [item["count"] for item in normalized]
    tail = counts[-3:] if len(counts) >= 3 else counts
    moving_avg = sum(tail) / max(1, len(tail))

    if len(counts) >= 2:
        recent_slope = (counts[-1] - counts[0]) / max(1, len(counts) - 1)
    else:
        recent_slope = 0.0

    forecast = []
    base_date = datetime.strptime(normalized[-1]["date"], "%Y-%m-%d").date()
    baseline = float(counts[-1])
    for offset in range(1, forecast_days + 1):
        weighted = baseline * 0.45 + moving_avg * 0.4 + recent_slope * offset * 0.35
        next_count = max(0, int(round(weighted)))
        forecast.append(
            {
                "date": (base_date + timedelta(days=offset)).strftime("%Y-%m-%d"),
                "count": next_count,
            }
        )
        baseline = next_count

    avg_forecast = sum(item["count"] for item in forecast) / max(1, len(forecast))
    avg_history = sum(counts[-3:]) / max(1, len(counts[-3:]))
    delta = avg_forecast - avg_history
    if delta >= 1.0:
        signal = "上升"
    elif delta <= -1.0:
        signal = "下降"
    else:
        signal = "平稳"

    summary = (
        f"未来 {forecast_days} 天隐患数量预计{signal}。"
        f" 近三日均值约 {avg_history:.1f}，预测均值约 {avg_forecast:.1f}。"
    )
    return {
        "historical": normalized,
        "forecast": forecast,
        "signal": signal,
        "summary": summary,
    }
