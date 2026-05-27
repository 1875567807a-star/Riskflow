from __future__ import annotations

HAZARD_CATALOG = {
    "插线板串联": {
        "risk_level": "高",
        "description": "现场存在插线板串联供电，可能导致线路过载、发热甚至引发火灾。",
        "default_location": "办公区域",
        "priority": "立即整改",
        "review_points": ["取消串联供电", "核查总功率与负载", "检查是否存在发热或烧蚀"],
        "prevention_tip": "建立定置供电点位，避免临时串接和私拉乱接。",
        "false_positive_hint": "若仅为单个合规插线板且未串联，不应判定为该隐患。",
        "label_aliases": {"power_strip_series", "power_strip", "socket_chain"},
    },
    "灭火器被遮挡": {
        "risk_level": "中",
        "description": "灭火器被物品遮挡，紧急情况下取用不便，会影响初期火情处置效率。",
        "default_location": "消防设施区域",
        "priority": "当班整改",
        "review_points": ["清理遮挡物", "确保取用通道畅通", "补充明显消防标识"],
        "prevention_tip": "保持灭火器周边可视、可达、可取，纳入每日点检。",
        "false_positive_hint": "若灭火器周边留有明确取用空间，不应误判为遮挡。",
        "label_aliases": {"extinguisher_blocked", "fire_extinguisher_blocked"},
    },
    "通道堆物": {
        "risk_level": "高",
        "description": "疏散通道存在堆物，会影响人员通行和紧急疏散。",
        "default_location": "疏散通道",
        "priority": "立即清障",
        "review_points": ["清空通道堆物", "划定禁放区域", "安排责任人复查"],
        "prevention_tip": "对通道区域实行红线管理，严禁临时堆放物料。",
        "false_positive_hint": "若物品未占用通道有效宽度，应降低该类判定优先级。",
        "label_aliases": {"channel_blocked", "aisle_blocked", "blocked_passage"},
    },
    "电线杂乱": {
        "risk_level": "中",
        "description": "电线布设杂乱，存在绊倒、绝缘磨损和短路风险。",
        "default_location": "设备供电区域",
        "priority": "尽快整理",
        "review_points": ["使用线槽或扎带规范布线", "避免拖地和交叉缠绕", "检查绝缘层磨损情况"],
        "prevention_tip": "固定电缆走向，建立布线标准并定期复查。",
        "false_positive_hint": "若仅为背景线条或地面纹理，不应直接判定为电线杂乱。",
        "label_aliases": {"messy_wires", "wire_disorder", "cable_clutter"},
    },
    "液体靠近电器": {
        "risk_level": "高",
        "description": "液体靠近电器设备，可能导致漏电、短路或触电事故。",
        "default_location": "设备台面",
        "priority": "立即隔离",
        "review_points": ["液体与电器分区放置", "增设防泄漏托盘", "补充现场警示标识"],
        "prevention_tip": "将液体容器移出电气作业面，形成物理隔离。",
        "false_positive_hint": "若液体容器已与电器保持安全距离，不应判定为高风险。",
        "label_aliases": {"liquid_near_electric", "liquid_near_device", "water_near_electric"},
    },
    "电线破损裸露": {
        "risk_level": "高",
        "description": "电线存在破损、绝缘层老化或导线裸露，容易引发漏电、短路和触电。",
        "default_location": "设备供电区域",
        "priority": "立即停用并更换",
        "review_points": ["停用破损线路", "更换合规电缆", "检查破损原因并补做防护"],
        "prevention_tip": "建立电缆点检台账，重点巡查转角、拖地和频繁弯折位置。",
        "false_positive_hint": "若仅为正常线缆外观或阴影纹理，不应直接判定为线缆破损。",
        "label_aliases": {"damaged_wire", "exposed_wire", "frayed_wire", "wire_damage", "cable_damage"},
    },
    "配电箱敞开": {
        "risk_level": "高",
        "description": "配电箱或电气控制柜处于敞开状态，存在误触、落尘和误操作风险。",
        "default_location": "配电设施区域",
        "priority": "立即关闭上锁",
        "review_points": ["关闭柜门并上锁", "检查内部是否有异常发热", "补充警示标识和责任牌"],
        "prevention_tip": "对配电箱执行专人管理，检修后立即复位闭锁。",
        "false_positive_hint": "若仅为设备柜玻璃门透明可视，不应误判为敞开。",
        "label_aliases": {"panel_open", "open_electrical_panel", "distribution_box_open", "breaker_box_open"},
    },
    "可燃物靠近电器": {
        "risk_level": "高",
        "description": "纸箱、纸张、布料等可燃物堆放在电器设备周边，可能在发热或短路时放大火灾风险。",
        "default_location": "设备周边",
        "priority": "立即清离",
        "review_points": ["移除周边可燃物", "保留安全散热距离", "设置禁放区域和警示标识"],
        "prevention_tip": "电器设备周边严禁长期堆放纸箱、包装和易燃杂物。",
        "false_positive_hint": "若可燃物与设备保持明显安全距离，应降低该类判定优先级。",
        "label_aliases": {
            "combustible_near_electric",
            "flammable_near_equipment",
            "paper_near_electric",
            "carton_near_electric",
        },
    },
    "安全出口被遮挡": {
        "risk_level": "高",
        "description": "安全出口、疏散门或出口标识被遮挡，会影响应急逃生和人员疏散。",
        "default_location": "安全出口",
        "priority": "立即清障",
        "review_points": ["清理出口前障碍物", "恢复出口标识可视性", "检查疏散门开启状态"],
        "prevention_tip": "对安全出口实行禁占管理，保持持续可视、可达、可开启。",
        "false_positive_hint": "若障碍物未影响出口使用或标识可视性，应避免误报。",
        "label_aliases": {"exit_blocked", "emergency_exit_blocked", "safety_exit_blocked", "blocked_exit"},
    },
    "地面积液": {
        "risk_level": "中",
        "description": "地面存在积液或湿滑区域，可能导致人员滑倒，液体扩散后还可能诱发设备风险。",
        "default_location": "地面通行区域",
        "priority": "尽快清理",
        "review_points": ["清理地面积液", "设置防滑警示", "排查渗漏源并整改"],
        "prevention_tip": "对地面渗漏点实施快速响应，及时清洁并追踪根因。",
        "false_positive_hint": "若仅为地面反光、阴影或正常材质纹理，不应误判为积液。",
        "label_aliases": {"floor_liquid", "wet_floor", "floor_spill", "ground_liquid"},
    },
    "明火或吸烟": {
        "risk_level": "高",
        "description": "作业区域出现明火、吸烟或未受控火源，容易引发火灾和爆燃事故。",
        "default_location": "作业现场",
        "priority": "立即制止",
        "review_points": ["立即停止火源行为", "检查周边易燃物", "按制度开展现场通报和复查"],
        "prevention_tip": "严格执行禁烟禁火制度，对重点区域配置视频巡查与提醒。",
        "false_positive_hint": "若仅为红色标识、反光或非火源高亮区域，不应误判为明火。",
        "label_aliases": {"open_flame_or_smoking", "indoor_smoking", "open_flame", "smoking"},
    },
}

ENHANCED_HAZARD_CATALOG = {
    "未佩戴安全帽": {
        "risk_level": "中",
        "description": "人员进入需要头部防护的实验或施工区域时未佩戴安全帽，可能在高处物体坠落、设备碰撞等情况下造成伤害。",
        "default_location": "人员作业区域",
        "priority": "立即提醒并补充佩戴",
        "review_points": ["核实该区域是否要求佩戴安全帽", "提醒人员立即佩戴安全帽", "记录违规人员与时间段"],
        "prevention_tip": "在入口和重点作业区域设置 PPE 合规检测与语音提醒，形成进入前校验。",
        "false_positive_hint": "若该区域不要求安全帽或目标并非作业人员，应降低该类告警优先级。",
        "label_aliases": {"no-hardhat", "no_helmet", "no-helmet", "without_helmet", "person_without_helmet"},
    },
    "未佩戴护目镜": {
        "risk_level": "高",
        "description": "人员在实验区域未佩戴护目镜，存在液体飞溅、粉尘、碎片或化学品伤害眼部的风险。",
        "default_location": "实验操作区域",
        "priority": "立即停止相关操作并补充防护",
        "review_points": ["核实人员是否处于实验操作状态", "提醒佩戴护目镜", "复查高风险实验台防护要求"],
        "prevention_tip": "将护目镜识别纳入实验室开机前检查，对未佩戴人员进行实时提醒。",
        "false_positive_hint": "若人员未处于实验操作状态，或画面角度无法清晰看到眼部，应结合人工复核。",
        "label_aliases": {"no-goggles", "no_safety_glasses", "no-safety-glasses", "without_safety_glasses"},
    },
    "未穿安全防护服": {
        "risk_level": "中",
        "description": "人员未穿实验服、反光背心或其他指定防护服，可能造成暴露、污染或现场识别困难。",
        "default_location": "人员作业区域",
        "priority": "提醒补充穿戴",
        "review_points": ["确认该区域防护服穿戴要求", "提醒人员穿戴实验服或防护服", "复核是否存在持续违规"],
        "prevention_tip": "在门禁、摄像头和巡检任务中加入防护服穿戴状态核验。",
        "false_positive_hint": "若普通通行区域不要求防护服，不应直接判定为违规。",
        "label_aliases": {"no-safety-vest", "no_safety_vest", "no-lab-coat", "without_lab_coat", "no_protective_clothing"},
    },
    "未佩戴防护手套": {
        "risk_level": "中",
        "description": "人员在实验操作中未佩戴防护手套，可能造成化学品、热源、锐器或污染物接触风险。",
        "default_location": "实验操作区域",
        "priority": "提醒补充佩戴",
        "review_points": ["核实是否正在进行实验操作", "提醒佩戴合规手套", "检查手套存放与领用是否充足"],
        "prevention_tip": "对化学、热源、样品处理等重点台位启用手套穿戴识别。",
        "false_positive_hint": "若目标手部被遮挡或未处于操作状态，需要结合上下文复核。",
        "label_aliases": {"no-gloves", "no_gloves", "without_gloves", "bare_hands"},
    },
    "未佩戴防护口罩": {
        "risk_level": "中",
        "description": "人员在粉尘、异味、微生物或化学实验场景中未佩戴防护口罩，存在吸入暴露风险。",
        "default_location": "实验操作区域",
        "priority": "提醒补充佩戴",
        "review_points": ["确认当前实验是否要求口罩", "提醒人员佩戴口罩或呼吸防护用品", "复核区域通风状态"],
        "prevention_tip": "将口罩识别与气体传感器、通风状态联动，避免单一视觉误判。",
        "false_positive_hint": "普通办公或走廊场景不应默认要求口罩。",
        "label_aliases": {"no-mask", "no_mask", "without_mask"},
    },
    "火焰烟雾预警": {
        "risk_level": "高",
        "description": "画面中出现火焰、烟雾或疑似燃烧迹象，可能引发火灾扩散和人员伤害。",
        "default_location": "消防安全区域",
        "priority": "立即核查并启动消防处置",
        "review_points": ["确认火焰或烟雾来源", "通知安全管理人员到场", "检查附近可燃物和消防器材"],
        "prevention_tip": "将火焰烟雾模型与温感摄像头、气体传感器和告警广播联动。",
        "false_positive_hint": "红色灯光、反光、雾气或蒸汽可能造成误报，应结合温感和人工复核。",
        "label_aliases": {"fire", "flame", "smoke", "smoking", "fire_smoke"},
    },
    "人员跌倒或倒地": {
        "risk_level": "高",
        "description": "检测到人员疑似跌倒、倒地或长时间异常卧倒，需要及时确认是否发生人身伤害。",
        "default_location": "人员活动区域",
        "priority": "立即现场确认",
        "review_points": ["确认人员意识与受伤情况", "联系现场负责人或医务人员", "保留视频证据并记录处置过程"],
        "prevention_tip": "对重点区域开启姿态识别与持续跟踪，减少单帧姿态误报。",
        "false_positive_hint": "检修、蹲坐、弯腰或画面遮挡可能被误判为跌倒，需要结合连续帧确认。",
        "label_aliases": {"fall", "fallen", "falling", "person_lying", "lying_person"},
    },
}

HAZARD_CATALOG.update(ENHANCED_HAZARD_CATALOG)

RISK_DEDUCTION = {"高": 30, "中": 15, "低": 5}
RISK_PRIORITY = {"高": 3, "中": 2, "低": 1}


def get_hazard_name_from_label(label: str) -> str | None:
    normalized = (label or "").strip().lower()
    for hazard_name, meta in HAZARD_CATALOG.items():
        if normalized == hazard_name.lower() or normalized in meta["label_aliases"]:
            return hazard_name
    return None


def get_hazard_meta(hazard_name: str) -> dict:
    return HAZARD_CATALOG.get(hazard_name, {})


def build_hazard_ai_payload(hazard_name: str, confidence: float = 0.0, bbox: list[float] | None = None) -> dict:
    meta = get_hazard_meta(hazard_name)
    bbox = bbox or []
    evidence = f"模型置信度 {confidence:.2f}"
    if len(bbox) == 4:
        x1, y1, x2, y2 = bbox
        evidence = f"模型置信度 {confidence:.2f}，定位框 [{int(x1)}, {int(y1)}, {int(x2)}, {int(y2)}]"

    validator_map = {
        "电线杂乱": "YOLO + 纹理规则复核",
        "电线破损裸露": "YOLO + 线缆破损规则复核",
        "通道堆物": "YOLO + 面积规则复核",
        "安全出口被遮挡": "YOLO + 疏散口遮挡规则复核",
        "液体靠近电器": "YOLO + 邻近关系规则复核",
        "可燃物靠近电器": "YOLO + 可燃物邻近规则复核",
        "地面积液": "YOLO + 地面液体规则复核",
        "配电箱敞开": "YOLO + 面板状态规则复核",
        "明火或吸烟": "YOLO + 火源规则复核",
    }

    return {
        "priority": meta.get("priority", "尽快处理"),
        "review_points": list(meta.get("review_points", [])),
        "prevention_tip": meta.get("prevention_tip", "建议将该场景纳入例行点检清单。"),
        "false_positive_hint": meta.get("false_positive_hint", "请结合现场人工复核，避免误报。"),
        "validator": validator_map.get(hazard_name, "YOLO + 置信度规则复核"),
        "evidence": evidence,
    }


def build_scene_assessment(hazards: list[dict], score: int, score_level: str, engine_status: dict | None = None) -> dict:
    engine_status = engine_status or {}
    if not hazards:
        return {
            "scene_summary": f"本次巡检未识别到明确隐患，当前环境安全评分为 {score} 分，整体状态为{score_level}。",
            "priority_actions": ["继续保持现场整洁，维持当前点检频次。"],
            "prevention_checklist": ["保持通道畅通", "规范布线", "液体远离电器", "消防器材无遮挡"],
            "engine_status": engine_status,
        }

    ranked = sorted(
        hazards,
        key=lambda item: (
            RISK_PRIORITY.get(str(item.get("risk_level")), 0),
            float(item.get("confidence") or 0.0),
        ),
        reverse=True,
    )
    top_names = "、".join(item.get("type") or item.get("hazard_type") or "未知隐患" for item in ranked[:3])
    high_count = sum(1 for item in hazards if item.get("risk_level") == "高")
    medium_count = sum(1 for item in hazards if item.get("risk_level") == "中")
    low_count = sum(1 for item in hazards if item.get("risk_level") == "低")

    priority_actions: list[str] = []
    prevention_checklist: list[str] = []
    for item in ranked:
        meta = get_hazard_meta(str(item.get("type") or item.get("hazard_type") or ""))
        if meta.get("priority") and f"{item.get('type')}: {meta['priority']}" not in priority_actions:
            priority_actions.append(f"{item.get('type')}: {meta['priority']}")
        for review_point in meta.get("review_points", []):
            if review_point not in prevention_checklist:
                prevention_checklist.append(review_point)

    return {
        "scene_summary": (
            f"本次巡检共识别 {len(hazards)} 项隐患，其中高风险 {high_count} 项、中风险 {medium_count} 项、低风险 {low_count} 项。"
            f" 当前安全评分为 {score} 分，建议优先处理 {top_names}。"
        ),
        "priority_actions": priority_actions[:4],
        "prevention_checklist": prevention_checklist[:6],
        "engine_status": engine_status,
    }


def score_level_from_value(score: int) -> str:
    if score >= 80:
        return "安全"
    if score >= 60:
        return "中风险"
    return "高风险"
