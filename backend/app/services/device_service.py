from __future__ import annotations

from datetime import datetime, timedelta
from math import floor

from sqlalchemy.orm import Session

from ..models import Hazard, Inspection, InspectionEvent, WorkOrder, WorkOrderStatus


DEVICE_CATALOG = [
    {
        "id": "CAM-416",
        "name": "416 实验室监控摄像头",
        "type": "监控摄像头",
        "location": "416 实验室",
        "capabilities": ["视频巡检", "隐患框标注", "异常快照"],
    },
    {
        "id": "CAM-417",
        "name": "417 实验室全景摄像头",
        "type": "监控摄像头",
        "location": "417 实验室",
        "capabilities": ["视频巡检", "人员行为识别", "违规留痕"],
    },
    {
        "id": "SEN-ENV-01",
        "name": "温湿度与气体探测节点",
        "type": "环境传感器",
        "location": "危化品暂存区",
        "capabilities": ["温湿度", "VOC", "CO2"],
    },
    {
        "id": "THERM-01",
        "name": "温感摄像头",
        "type": "温感摄像头",
        "location": "设备台面",
        "capabilities": ["热异常", "烟雾辅助", "火点复核"],
    },
    {
        "id": "ACCESS-01",
        "name": "实验室门禁终端",
        "type": "门禁系统",
        "location": "主入口",
        "capabilities": ["人员准入", "通行记录", "安全着装联动"],
    },
    {
        "id": "ROBOT-01",
        "name": "智能巡检机器人",
        "type": "巡检机器人",
        "location": "公共走廊",
        "capabilities": ["自主巡检", "路径避障", "离线补巡"],
    },
]


DEVICE_RISK_KEYWORDS = {
    "CAM-416": ["违规", "未佩戴", "人员", "安全着装", "物品", "错位"],
    "CAM-417": ["违规", "行为", "人员", "通道", "出口", "堆物"],
    "SEN-ENV-01": ["气体", "温湿度", "烟雾", "液体", "VOC", "CO2"],
    "THERM-01": ["火", "烟", "温", "过热", "明火"],
    "ACCESS-01": ["未佩戴", "安全着装", "人员", "准入"],
    "ROBOT-01": ["通道", "出口", "堆物", "设备", "物品"],
}


def _contains_any(value: str, keywords: list[str]) -> bool:
    text = str(value or "").lower()
    return any(keyword.lower() in text for keyword in keywords)


def _latest_time(*values: datetime | None) -> str:
    usable = [item for item in values if item is not None]
    return max(usable).isoformat() if usable else datetime.now().isoformat()


def _risk_score(level: str, confidence: float = 0.0) -> int:
    base = {"高": 88, "中": 58, "低": 30}.get(str(level or ""), 42)
    return min(100, max(0, int(round(base + max(0.0, min(confidence, 1.0)) * 10 - 5))))


def _status_from_risk(linked_high: int, linked_total: int, offline: bool = False) -> str:
    if offline:
        return "离线"
    if linked_high > 0:
        return "告警"
    if linked_total > 0:
        return "关注"
    return "在线"


def _build_sensor_readings(now: datetime, recent_events: list[InspectionEvent], recent_hazards: list[Hazard]) -> list[dict]:
    hazard_text = " ".join(
        [event.risk_type or "" for event in recent_events]
        + [hazard.hazard_type or "" for hazard in recent_hazards]
    )
    high_count = sum(1 for event in recent_events if event.risk_level == "高") + sum(
        1 for hazard in recent_hazards if hazard.risk_level == "高"
    )
    fire_count = sum(1 for token in ["火", "烟", "明火", "烟雾"] if token in hazard_text)
    gas_count = sum(1 for token in ["气体", "VOC", "CO2", "浓度"] if token in hazard_text)
    liquid_count = sum(1 for token in ["液体", "积液", "潮湿"] if token in hazard_text)

    temperature = round(24.0 + (now.minute % 7) * 0.35 + fire_count * 3.2 + min(high_count, 4) * 0.55, 1)
    humidity = round(48.0 + (now.second % 9) * 1.1 + liquid_count * 4.5, 1)
    voc = round(18.0 + gas_count * 18.0 + fire_count * 9.0 + min(high_count, 6) * 2.2, 1)
    co2 = int(620 + len(recent_events) * 18 + (now.minute % 5) * 24)
    smoke = round(min(1.0, 0.06 + fire_count * 0.26 + high_count * 0.018), 2)

    readings = [
        {
            "key": "temperature",
            "name": "当前温度",
            "value": temperature,
            "unit": "℃",
            "threshold": 32,
            "status": "告警" if temperature >= 38 else "关注" if temperature >= 32 else "正常",
            "device_id": "SEN-ENV-01",
        },
        {
            "key": "humidity",
            "name": "当前湿度",
            "value": humidity,
            "unit": "%",
            "threshold": 75,
            "status": "告警" if humidity >= 85 else "关注" if humidity >= 75 else "正常",
            "device_id": "SEN-ENV-01",
        },
        {
            "key": "voc",
            "name": "VOC 指数",
            "value": voc,
            "unit": "ppm",
            "threshold": 55,
            "status": "告警" if voc >= 80 else "关注" if voc >= 55 else "正常",
            "device_id": "SEN-ENV-01",
        },
        {
            "key": "co2",
            "name": "CO2 浓度",
            "value": co2,
            "unit": "ppm",
            "threshold": 1000,
            "status": "告警" if co2 >= 1400 else "关注" if co2 >= 1000 else "正常",
            "device_id": "SEN-ENV-01",
        },
        {
            "key": "smoke",
            "name": "烟雾指数",
            "value": smoke,
            "unit": "",
            "threshold": 0.35,
            "status": "告警" if smoke >= 0.55 else "关注" if smoke >= 0.35 else "正常",
            "device_id": "THERM-01",
        },
    ]
    return readings


def _build_device_items(
    now: datetime,
    recent_events: list[InspectionEvent],
    recent_hazards: list[Hazard],
    sensor_readings: list[dict],
) -> list[dict]:
    event_text = [
        {
            "type": event.risk_type,
            "level": event.risk_level,
            "confidence": float(event.confidence or 0.0),
            "time": event.timestamp,
            "source": event.source,
            "location": event.location,
        }
        for event in recent_events
    ]
    hazard_text = [
        {
            "type": hazard.hazard_type,
            "level": hazard.risk_level,
            "confidence": float(hazard.confidence or 0.0),
            "time": hazard.created_at,
            "source": "巡检记录",
            "location": hazard.location,
        }
        for hazard in recent_hazards
    ]
    risk_items = event_text + hazard_text

    devices: list[dict] = []
    for idx, template in enumerate(DEVICE_CATALOG):
        keywords = DEVICE_RISK_KEYWORDS.get(template["id"], [])
        linked = [item for item in risk_items if _contains_any(item["type"], keywords)]
        linked_high = sum(1 for item in linked if item["level"] == "高")
        offline = template["id"] == "ROBOT-01" and now.minute % 29 == 0
        status = _status_from_risk(linked_high, len(linked), offline=offline)
        latest = max((item["time"] for item in linked if item.get("time")), default=None)
        sensor = next((item for item in sensor_readings if item.get("device_id") == template["id"] and item["status"] != "正常"), None)
        if sensor and status == "在线":
            status = "关注" if sensor["status"] == "关注" else "告警"

        health = 0 if offline else max(58, 96 - linked_high * 12 - max(0, len(linked) - linked_high) * 5 - idx)
        devices.append(
            {
                **template,
                "status": status,
                "health": health,
                "online": not offline,
                "last_seen": _latest_time(latest, now - timedelta(seconds=idx * 46)),
                "linked_risk_count": len(linked),
                "high_risk_count": linked_high,
                "primary_metric": sensor["name"] if sensor else ("识别链路" if "摄像头" in template["type"] else "设备健康"),
                "primary_value": sensor["value"] if sensor else health,
                "primary_unit": sensor["unit"] if sensor else "%",
                "latest_risk": linked[0] if linked else None,
            }
        )
    return devices


def _build_zone_payload(recent_events: list[InspectionEvent], recent_hazards: list[Hazard]) -> list[dict]:
    defaults = ["416 实验室", "417 实验室", "危化品暂存区", "公共走廊"]
    zone_map: dict[str, dict] = {
        name: {"name": name, "risk_score": 18, "hazard_count": 0, "high_count": 0, "focus": "常规巡检"}
        for name in defaults
    }
    for item in list(recent_events) + list(recent_hazards):
        location = str(getattr(item, "location", "") or "").strip() or "未知区域"
        if location not in zone_map:
            zone_map[location] = {"name": location, "risk_score": 18, "hazard_count": 0, "high_count": 0, "focus": "现场复核"}
        level = str(getattr(item, "risk_level", "") or "")
        confidence = float(getattr(item, "confidence", 0.0) or 0.0)
        zone_map[location]["hazard_count"] += 1
        zone_map[location]["high_count"] += 1 if level == "高" else 0
        zone_map[location]["risk_score"] = max(zone_map[location]["risk_score"], _risk_score(level, confidence))
        zone_map[location]["focus"] = str(getattr(item, "risk_type", None) or getattr(item, "hazard_type", None) or "现场复核")
    return sorted(zone_map.values(), key=lambda item: (item["risk_score"], item["hazard_count"]), reverse=True)[:6]


def _build_alerts(devices: list[dict], readings: list[dict], recent_events: list[InspectionEvent]) -> list[dict]:
    alerts: list[dict] = []
    for reading in readings:
        if reading["status"] == "正常":
            continue
        alerts.append(
            {
                "id": f"sensor-{reading['key']}",
                "level": "高" if reading["status"] == "告警" else "中",
                "title": f"{reading['name']}越限",
                "source": reading["device_id"],
                "detail": f"{reading['name']} {reading['value']}{reading['unit']}，阈值 {reading['threshold']}{reading['unit']}。",
                "action": "联动现场复核并保留传感器读数。",
            }
        )

    for device in devices:
        if device["status"] not in {"告警", "离线"}:
            continue
        alerts.append(
            {
                "id": f"device-{device['id']}",
                "level": "高" if device["status"] == "告警" else "中",
                "title": f"{device['name']}状态{device['status']}",
                "source": device["id"],
                "detail": f"关联风险 {device['linked_risk_count']} 项，高风险 {device['high_risk_count']} 项。",
                "action": "优先查看对应视频证据并派发整改任务。",
            }
        )

    for event in recent_events[:4]:
        if event.risk_level != "高":
            continue
        alerts.append(
            {
                "id": f"event-{event.id}",
                "level": "高",
                "title": f"高风险事件：{event.risk_type}",
                "source": event.source,
                "detail": f"{event.location or '未知区域'} 捕获 {event.risk_type}，置信度 {float(event.confidence or 0):.2f}。",
                "action": "保留快照，进入整改闭环并复核同类风险。",
            }
        )
    return alerts[:10]


def build_device_overview(db: Session) -> dict:
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    recent_events = (
        db.query(InspectionEvent)
        .order_by(InspectionEvent.timestamp.desc())
        .limit(40)
        .all()
    )
    recent_hazards = db.query(Hazard).order_by(Hazard.created_at.desc()).limit(40).all()
    sensor_readings = _build_sensor_readings(now, recent_events, recent_hazards)
    devices = _build_device_items(now, recent_events, recent_hazards, sensor_readings)
    zones = _build_zone_payload(recent_events, recent_hazards)
    alerts = _build_alerts(devices, sensor_readings, recent_events)

    total = len(devices)
    online = sum(1 for item in devices if item["online"])
    alert_count = sum(1 for item in devices if item["status"] == "告警")
    warning_count = sum(1 for item in devices if item["status"] == "关注")
    today_events = db.query(InspectionEvent).filter(InspectionEvent.timestamp >= today_start).count()
    open_orders = db.query(WorkOrder).filter(WorkOrder.status != WorkOrderStatus.COMPLETED.value).count()
    coverage_score = int(max(0, min(100, floor((online / max(total, 1)) * 100) - alert_count * 6 - warning_count * 2)))

    return {
        "updated_at": now.isoformat(),
        "summary": {
            "total_devices": total,
            "online_devices": online,
            "offline_devices": total - online,
            "alert_devices": alert_count,
            "warning_devices": warning_count,
            "active_alerts": len(alerts),
            "today_events": int(today_events),
            "open_work_orders": int(open_orders),
            "coverage_score": coverage_score,
        },
        "devices": devices,
        "sensor_readings": sensor_readings,
        "zones": zones,
        "alerts": alerts,
        "rules": [
            {"name": "环境越限联动", "condition": "温度/VOC/CO2/烟雾超过阈值", "action": "生成告警并提示现场复核"},
            {"name": "高风险视觉事件", "condition": "视频或图片识别到高风险隐患", "action": "保留快照并进入整改闭环"},
            {"name": "设备状态巡检", "condition": "设备离线或健康度低于 70", "action": "提示运维检查并切换备用巡检源"},
            {"name": "同类隐患复发", "condition": "同一区域多次出现同类隐患", "action": "提高治理优先级并提示根因治理"},
        ],
    }
