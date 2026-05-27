from __future__ import annotations

from typing import Any

from .hazard_catalog import get_hazard_meta

SCENE_PROFILES: dict[str, dict[str, Any]] = {
    "lab": {
        "name": "高校实验室",
        "description": "聚焦实验台、试剂、通道和应急设施的持续风险治理。",
        "keywords": ["实验室", "实验台", "试剂", "化学", "化工", "实训", "仪器"],
        "focus": ["液体与电器隔离", "明火管控", "应急通道可达", "消防设备无遮挡"],
        "hazard_weights": {
            "液体靠近电器": 1.22,
            "明火或吸烟": 1.2,
            "可燃物靠近电器": 1.18,
            "配电箱敞开": 1.16,
            "安全出口被遮挡": 1.14,
            "灭火器被遮挡": 1.12,
        },
    },
    "power_room": {
        "name": "配电与机房",
        "description": "聚焦配电设施、线路健康和机房周边可燃物控制。",
        "keywords": ["配电", "机房", "弱电", "电气", "电柜", "服务器", "控制柜", "机柜"],
        "focus": ["配电设施闭锁", "线路绝缘完好", "可燃物远离设备", "液体禁止靠近"],
        "hazard_weights": {
            "配电箱敞开": 1.24,
            "电线破损裸露": 1.22,
            "可燃物靠近电器": 1.2,
            "液体靠近电器": 1.2,
            "插线板串联": 1.15,
            "电线杂乱": 1.12,
        },
    },
    "office": {
        "name": "教学办公区",
        "description": "聚焦办公教学区的人流通道、临时用电和日常消防治理。",
        "keywords": ["办公室", "办公", "教室", "工位", "走廊", "会议室", "宿舍", "楼道"],
        "focus": ["临时用电规范", "通道与出口畅通", "电线整理", "日常消防巡检"],
        "hazard_weights": {
            "插线板串联": 1.2,
            "通道堆物": 1.18,
            "安全出口被遮挡": 1.18,
            "电线杂乱": 1.16,
            "灭火器被遮挡": 1.14,
            "地面积液": 1.12,
        },
    },
    "generic": {
        "name": "校园通用场景",
        "description": "适用于尚未明确分类的校园安全场景。",
        "keywords": [],
        "focus": ["高风险先处置", "重复隐患先治理", "未闭环风险持续追踪"],
        "hazard_weights": {},
    },
}

AREA_SENSITIVE_HAZARDS = {
    "通道堆物",
    "安全出口被遮挡",
    "灭火器被遮挡",
    "地面积液",
}

RELATION_HINTS = (
    "near",
    "blocks",
    "contact-risk",
    "cluster",
    "pair",
    "passage",
    "exit",
    "遮挡",
    "邻近",
    "推断",
    "gap=",
    "iou=",
)


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def resolve_scene_profile(
    *,
    scene_description: str = "",
    source_name: str = "",
    location: str = "",
    media_type: str = "",
) -> dict[str, Any]:
    text = " ".join(
        str(part or "").strip().lower()
        for part in [scene_description, source_name, location, media_type]
        if str(part or "").strip()
    )
    best_key = "generic"
    best_hits: list[str] = []
    for key, profile in SCENE_PROFILES.items():
        if key == "generic":
            continue
        hits = [keyword for keyword in profile["keywords"] if keyword.lower() in text]
        if len(hits) > len(best_hits):
            best_key = key
            best_hits = hits

    profile = SCENE_PROFILES[best_key]
    return {
        "key": best_key,
        "name": profile["name"],
        "description": profile["description"],
        "focus": list(profile["focus"]),
        "matched_keywords": best_hits[:3],
        "hazard_weights": dict(profile["hazard_weights"]),
    }


def slim_scene_profile(profile: dict[str, Any]) -> dict[str, Any]:
    return {
        "key": str(profile.get("key") or "generic"),
        "name": str(profile.get("name") or SCENE_PROFILES["generic"]["name"]),
        "description": str(profile.get("description") or ""),
        "focus": list(profile.get("focus") or []),
        "matched_keywords": list(profile.get("matched_keywords") or []),
    }


def risk_deduction_from_score(score: int) -> int:
    if score >= 85:
        return 40
    if score >= 70:
        return 30
    if score >= 55:
        return 20
    if score >= 40:
        return 12
    return 6


def _bbox_area_ratio(bbox: list[float] | None, width: int | None, height: int | None) -> float:
    if not isinstance(bbox, list) or len(bbox) != 4:
        return 0.0
    if not width or not height:
        return 0.0
    x1, y1, x2, y2 = [float(v) for v in bbox]
    return max(0.0, (x2 - x1) * (y2 - y1)) / max(1.0, float(width * height))


def _hazard_scene_weight(scene_profile: dict[str, Any], hazard_type: str) -> float:
    weights = scene_profile.get("hazard_weights") or {}
    return float(weights.get(hazard_type) or 1.0)


def _has_relation_signal(evidence: str, analysis_tags: list[str]) -> bool:
    haystack = f"{evidence} {' '.join(analysis_tags)}".lower()
    return any(hint in haystack for hint in RELATION_HINTS)


def quantify_detection_risk(
    *,
    hazard_type: str,
    risk_level: str,
    confidence: float,
    bbox: list[float] | None,
    image_width: int | None = None,
    image_height: int | None = None,
    scene_profile: dict[str, Any] | None = None,
    scene_description: str = "",
    source_name: str = "",
    media_type: str = "",
    stable_hits: int = 1,
    vlm_confirmed: bool | None = None,
    recurrence_count: int = 0,
    open_work_order_count: int = 0,
    unresolved_same_type: int = 0,
    evidence: str = "",
    analysis_tags: list[str] | None = None,
) -> dict[str, Any]:
    meta = get_hazard_meta(hazard_type)
    analysis_tags = [str(item).strip() for item in (analysis_tags or []) if str(item).strip()]
    profile = scene_profile or resolve_scene_profile(
        scene_description=scene_description,
        source_name=source_name,
        location="",
        media_type=media_type,
    )

    normalized_level = str(risk_level or meta.get("risk_level") or "中").strip()
    base_score = {"高": 56, "中": 38, "低": 24}.get(normalized_level, 32)
    area_ratio = _bbox_area_ratio(bbox, image_width, image_height)
    scene_weight = _hazard_scene_weight(profile, hazard_type)
    relation_signal = _has_relation_signal(evidence, analysis_tags)

    confidence_score = clamp(float(confidence or 0.0), 0.0, 1.0) * 18.0
    area_score_cap = 18.0 if hazard_type in AREA_SENSITIVE_HAZARDS else 10.0
    area_scale = 540.0 if hazard_type in AREA_SENSITIVE_HAZARDS else 260.0
    area_score = clamp(area_ratio * area_scale, 0.0, area_score_cap)
    persistence_score = clamp(max(0, int(stable_hits or 0) - 1) * 3.0, 0.0, 14.0)
    recurrence_score = clamp(max(0, int(recurrence_count or 0)) * 3.0, 0.0, 12.0)
    backlog_score = clamp(
        max(0, int(open_work_order_count or 0)) * 4.0 + max(0, int(unresolved_same_type or 0)) * 2.0,
        0.0,
        12.0,
    )
    relation_bonus = 8.0 if relation_signal else 0.0
    review_bonus = 8.0 if vlm_confirmed is True else (-8.0 if vlm_confirmed is False else 0.0)
    scene_bonus = (scene_weight - 1.0) * 45.0

    raw_score = (
        base_score
        + confidence_score
        + area_score
        + persistence_score
        + recurrence_score
        + backlog_score
        + relation_bonus
        + review_bonus
        + scene_bonus
    )
    risk_score = int(round(clamp(raw_score, 0.0, 100.0)))

    if risk_score >= 85:
        risk_band = "极高"
        governance_priority = "P0"
    elif risk_score >= 70:
        risk_band = "高"
        governance_priority = "P1"
    elif risk_score >= 45:
        risk_band = "中"
        governance_priority = "P2"
    else:
        risk_band = "低"
        governance_priority = "P3"

    components = {
        "base_score": int(round(base_score)),
        "confidence_score": round(confidence_score, 1),
        "area_score": round(area_score, 1),
        "persistence_score": round(persistence_score, 1),
        "recurrence_score": round(recurrence_score, 1),
        "backlog_score": round(backlog_score, 1),
        "relation_bonus": int(round(relation_bonus)),
        "review_bonus": int(round(review_bonus)),
        "scene_bonus": round(scene_bonus, 1),
        "scene_weight": round(scene_weight, 2),
    }

    driver_items = [
        ("场景加权", components["scene_bonus"]),
        ("关系证据", components["relation_bonus"]),
        ("持续命中", components["persistence_score"]),
        ("重复出现", components["recurrence_score"]),
        ("未闭环压力", components["backlog_score"]),
        ("模型置信度", components["confidence_score"]),
    ]
    dominant_factors = [name for name, score in sorted(driver_items, key=lambda item: item[1], reverse=True) if score > 0][:4]

    evidence_items = [
        f"场景画像：{profile['name']}",
        f"模型置信度：{float(confidence or 0.0):.2f}",
    ]
    if area_ratio > 0:
        evidence_items.append(f"目标面积占画面：{area_ratio * 100:.1f}%")
    if relation_signal:
        evidence_items.append("检测结果包含关系型证据，属于结构性风险而非单点分类。")
    if stable_hits and int(stable_hits) > 1:
        evidence_items.append(f"实时稳定命中：{int(stable_hits)} 帧")
    if recurrence_count:
        evidence_items.append(f"同类风险重复出现：{int(recurrence_count)} 次")
    if open_work_order_count:
        evidence_items.append(f"当前未闭环工单：{int(open_work_order_count)} 个")
    if unresolved_same_type:
        evidence_items.append(f"同类未消除风险：{int(unresolved_same_type)} 处")
    if vlm_confirmed is True:
        evidence_items.append("豆包复核已确认该风险。")
    elif vlm_confirmed is False:
        evidence_items.append("豆包复核认为该目标存在误报可能。")
    if evidence:
        evidence_items.append(f"原始证据：{str(evidence).strip()[:120]}")

    governance_summary = (
        f"{profile['name']}场景下，{hazard_type} 当前综合风险分 {risk_score}/100，"
        f"等级为{risk_band}，建议按 {governance_priority} 优先级推进处置。"
    )

    return {
        "risk_score": risk_score,
        "risk_band": risk_band,
        "governance_priority": governance_priority,
        "scene_profile": slim_scene_profile(profile),
        "score_breakdown": components,
        "evidence_items": evidence_items,
        "dominant_factors": dominant_factors,
        "governance_summary": governance_summary,
        "box_area_ratio": round(area_ratio, 4),
        "recurrence_count": int(recurrence_count or 0),
        "open_work_order_count": int(open_work_order_count or 0),
        "unresolved_same_type": int(unresolved_same_type or 0),
    }
