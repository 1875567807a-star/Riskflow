from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .hazard_catalog import HAZARD_CATALOG, get_hazard_name_from_label

try:
    from ultralytics import YOLO, YOLOWorld
except Exception:  # pragma: no cover
    YOLO = None
    YOLOWorld = None

HZ_POWER_STRIP = "插线板串联"
HZ_EXTINGUISHER = "灭火器被遮挡"
HZ_PASSAGE = "通道堆物"
HZ_WIRE_CLUTTER = "电线杂乱"
HZ_LIQUID_NEAR_ELECTRIC = "液体靠近电器"
HZ_DAMAGED_WIRE = "电线破损裸露"
HZ_PANEL_OPEN = "配电箱敞开"
HZ_COMBUSTIBLE_NEAR_ELECTRIC = "可燃物靠近电器"
HZ_EXIT_BLOCKED = "安全出口被遮挡"
HZ_FLOOR_LIQUID = "地面积液"
HZ_OPEN_FLAME = "明火或吸烟"

WORLD_HAZARD_PROMPTS = {
    HZ_POWER_STRIP: ["power strip connected to another power strip", "extension cords chained together", "multiple power strips daisy chained"],
    HZ_LIQUID_NEAR_ELECTRIC: ["liquid near electrical equipment", "cup beside computer equipment", "bottle next to machine control panel"],
    HZ_EXTINGUISHER: ["blocked fire extinguisher", "obstructed fire extinguisher", "fire extinguisher behind boxes"],
    HZ_PASSAGE: ["objects blocking walkway", "boxes in aisle", "obstacle on evacuation passage"],
    HZ_WIRE_CLUTTER: ["messy cables", "tangled wires", "loose cables on floor"],
    HZ_DAMAGED_WIRE: ["damaged electrical wire", "frayed cable insulation", "exposed copper wire"],
    HZ_PANEL_OPEN: ["electrical panel left open", "breaker box door open", "open distribution cabinet"],
    HZ_COMBUSTIBLE_NEAR_ELECTRIC: ["cardboard boxes near electrical equipment", "paper beside power outlet", "combustible materials near machine"],
    HZ_EXIT_BLOCKED: ["emergency exit blocked", "obstructed exit door", "exit sign blocked by objects"],
    HZ_FLOOR_LIQUID: ["liquid spill on floor", "wet floor in lab", "puddle on ground indoors"],
    HZ_OPEN_FLAME: ["indoor smoking in workplace", "open flame indoors", "cigarette or lighter in work area"],
}

WORLD_OBJECT_PROMPTS = {
    "liquid": ["cup", "mug", "bottle", "beaker", "flask", "water bottle", "drink can"],
    "electric": [
        "computer monitor",
        "laptop",
        "electrical cabinet",
        "machine control panel",
        "power outlet",
        "socket",
        "printer",
        "server",
        "electrical equipment",
        "charger",
        "power adapter",
        "usb charger",
        "adapter",
        "power bank",
        "router",
        "modem",
        "surge protector",
        "extension socket",
    ],
    "extinguisher": ["fire extinguisher", "extinguisher cylinder"],
    "blocking_object": ["box", "carton box", "chair", "stool", "cabinet", "bucket", "trolley", "trash can", "person", "bag", "package"],
    "passage_object": ["box", "carton box", "chair", "stool", "bucket", "trolley", "trash can", "package", "bench"],
    "power_strip": [
        "power strip",
        "socket board",
        "extension cord",
        "multi socket strip",
        "plug adapter",
        "socket extension",
        "surge protector",
    ],
    "wire": ["cable", "wire", "charging cable", "extension cable", "power cord", "cable bundle", "loose wire"],
    "combustible": ["cardboard box", "paper", "tissue", "cloth", "book", "plastic bag", "foam box"],
    "exit": ["emergency exit", "exit sign", "safety exit", "exit door"],
    "floor_liquid": ["wet floor", "puddle", "liquid spill", "water stain on floor"],
    "flame": ["cigarette", "smoke", "lighter flame", "fire flame"],
}

HZ_NO_HELMET = "未佩戴安全帽"
HZ_NO_EYE_PROTECTION = "未佩戴护目镜"
HZ_NO_PROTECTIVE_CLOTHING = "未穿安全防护服"
HZ_NO_GLOVES = "未佩戴防护手套"
HZ_NO_MASK = "未佩戴防护口罩"
HZ_FIRE_SMOKE = "火焰烟雾预警"
HZ_PERSON_FALL = "人员跌倒或倒地"

WORLD_HAZARD_PROMPTS.update(
    {
        HZ_NO_HELMET: [
            "person without safety helmet",
            "worker not wearing hardhat",
            "no hardhat on person",
        ],
        HZ_NO_EYE_PROTECTION: [
            "person without safety goggles",
            "person not wearing safety glasses",
            "worker without eye protection",
        ],
        HZ_NO_PROTECTIVE_CLOTHING: [
            "person without lab coat",
            "person not wearing protective clothing",
            "worker without safety vest",
        ],
        HZ_NO_GLOVES: [
            "person without protective gloves",
            "bare hands handling lab equipment",
            "worker not wearing gloves",
        ],
        HZ_NO_MASK: [
            "person without face mask",
            "worker not wearing respirator",
            "person without protective mask",
        ],
        HZ_FIRE_SMOKE: [
            "smoke in room",
            "fire flame indoors",
            "visible smoke or fire",
        ],
        HZ_PERSON_FALL: [
            "person lying on floor",
            "person falling down",
            "fallen person on the ground",
        ],
    }
)

WORLD_OBJECT_PROMPTS.update(
    {
        "person": ["person", "worker", "student in lab"],
        "helmet": ["safety helmet", "hardhat"],
        "eye_protection": ["safety goggles", "safety glasses", "protective glasses"],
        "protective_clothing": ["lab coat", "protective clothing", "safety vest", "reflective jacket"],
        "gloves": ["protective gloves", "rubber gloves", "lab gloves"],
        "mask": ["face mask", "respirator", "protective mask"],
    }
)


class YoloDetectionService:
    def __init__(self) -> None:
        backend_dir = Path(__file__).resolve().parents[2]
        self.models_dir = backend_dir / "models"
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.model_path = self._resolve_custom_model_path()
        self.world_model_path = self._resolve_world_model_path()
        self.confidence_threshold = float(os.getenv("YOLO_CONF_THRESHOLD", "0.35"))
        self.world_confidence_threshold = float(os.getenv("YOLO_WORLD_CONF_THRESHOLD", "0.16"))
        self.world_original_rescue_confidence_threshold = float(os.getenv("YOLO_WORLD_ORIGINAL_RESCUE_CONF_THRESHOLD", "0.05"))
        self.world_rescue_confidence_threshold = float(os.getenv("YOLO_WORLD_RESCUE_CONF_THRESHOLD", "0.12"))
        self.device = os.getenv("YOLO_DEVICE", "cpu").strip() or "cpu"
        self.image_size = int(os.getenv("YOLO_IMGSZ", "960"))
        self.mock_enabled = os.getenv("YOLO_ENABLE_MOCK", "0").strip() == "1"
        self.world_enabled = os.getenv("YOLO_WORLD_ENABLED", "1").strip() != "0"
        self.world_rescue_enabled = os.getenv("YOLO_WORLD_RESCUE_ENABLED", "1").strip() != "0"
        self.max_per_type = max(1, int(os.getenv("YOLO_MAX_PER_TYPE", "2")))
        self.max_area_ratio = float(os.getenv("YOLO_MAX_AREA_RATIO", "0.80"))
        self.class_conf_thresholds = {
            HZ_POWER_STRIP: 0.48,
            HZ_LIQUID_NEAR_ELECTRIC: 0.45,
            HZ_EXTINGUISHER: 0.42,
            HZ_PASSAGE: 0.42,
            HZ_WIRE_CLUTTER: 0.34,
            HZ_DAMAGED_WIRE: 0.36,
            HZ_PANEL_OPEN: 0.42,
            HZ_COMBUSTIBLE_NEAR_ELECTRIC: 0.38,
            HZ_EXIT_BLOCKED: 0.40,
            HZ_FLOOR_LIQUID: 0.36,
            HZ_OPEN_FLAME: 0.34,
        }
        self.world_post_thresholds = {
            HZ_POWER_STRIP: 0.30,
            HZ_LIQUID_NEAR_ELECTRIC: 0.18,
            HZ_EXTINGUISHER: 0.22,
            HZ_PASSAGE: 0.24,
            HZ_WIRE_CLUTTER: 0.22,
            HZ_DAMAGED_WIRE: 0.28,
            HZ_PANEL_OPEN: 0.75,
            HZ_COMBUSTIBLE_NEAR_ELECTRIC: 0.45,
            HZ_EXIT_BLOCKED: 0.28,
            HZ_FLOOR_LIQUID: 0.50,
            HZ_OPEN_FLAME: 0.30,
        }
        self.class_min_area_ratios = {
            HZ_POWER_STRIP: 0.0016,
            HZ_LIQUID_NEAR_ELECTRIC: 0.0015,
            HZ_EXTINGUISHER: 0.0016,
            HZ_PASSAGE: 0.0100,
            HZ_WIRE_CLUTTER: 0.0024,
            HZ_DAMAGED_WIRE: 0.0012,
            HZ_PANEL_OPEN: 0.0035,
            HZ_COMBUSTIBLE_NEAR_ELECTRIC: 0.0035,
            HZ_EXIT_BLOCKED: 0.0035,
            HZ_FLOOR_LIQUID: 0.0045,
            HZ_OPEN_FLAME: 0.0003,
        }
        self.world_min_area_ratios = {
            HZ_POWER_STRIP: 0.0012,
            HZ_LIQUID_NEAR_ELECTRIC: 0.0010,
            HZ_EXTINGUISHER: 0.0010,
            HZ_PASSAGE: 0.0080,
            HZ_WIRE_CLUTTER: 0.0018,
            HZ_DAMAGED_WIRE: 0.0010,
            HZ_PANEL_OPEN: 0.0020,
            HZ_COMBUSTIBLE_NEAR_ELECTRIC: 0.0025,
            HZ_EXIT_BLOCKED: 0.0020,
            HZ_FLOOR_LIQUID: 0.0035,
            HZ_OPEN_FLAME: 0.0002,
        }
        self.model = None
        self.world_model = None
        self.model_load_error = ""
        self.world_load_error = ""
        self.world_prompt_meta: dict[str, dict[str, str]] = {}
        self.world_classes = self._build_world_classes()
        self._load_models()

    def _resolve_custom_model_path(self) -> str:
        env_path = os.getenv("YOLO_MODEL_PATH", "").strip()
        if env_path:
            return env_path
        for candidate in [self.models_dir / "best.pt", self.models_dir / "hazard-best.pt", self.models_dir / "ai-safety-best.pt", self.models_dir / "weights" / "best.pt"]:
            if candidate.exists():
                return str(candidate)
        return ""

    def _resolve_world_model_path(self) -> str:
        env_path = os.getenv("YOLO_WORLD_MODEL_PATH", "").strip()
        if env_path:
            return env_path
        local_model = self.models_dir / "yolov8s-worldv2.pt"
        return str(local_model) if local_model.exists() else "yolov8s-worldv2.pt"

    def _build_world_classes(self) -> list[str]:
        classes: list[str] = []
        for hazard_name, prompts in WORLD_HAZARD_PROMPTS.items():
            for prompt in prompts:
                key = prompt.strip().lower()
                if key in self.world_prompt_meta:
                    continue
                self.world_prompt_meta[key] = {"kind": "hazard", "target": hazard_name, "prompt": prompt}
                classes.append(prompt)
        for group_name, prompts in WORLD_OBJECT_PROMPTS.items():
            for prompt in prompts:
                key = prompt.strip().lower()
                if key in self.world_prompt_meta:
                    continue
                self.world_prompt_meta[key] = {"kind": "object", "target": group_name, "prompt": prompt}
                classes.append(prompt)
        return classes

    def _load_models(self) -> None:
        if YOLO and self.model_path and Path(self.model_path).exists():
            try:
                self.model = YOLO(self.model_path)
            except Exception as exc:  # pragma: no cover
                self.model_load_error = str(exc)
        if YOLOWorld and self.world_enabled:
            try:
                self.world_model = YOLOWorld(self.world_model_path)
                self.world_model.set_classes(self.world_classes)
            except Exception as exc:  # pragma: no cover
                self.world_load_error = str(exc)

    def get_status(self) -> dict[str, Any]:
        supported_hazards = list(HAZARD_CATALOG.keys())
        if self.model is not None and self.world_model is not None:
            return {"ready": True, "mode": "hybrid", "engine_name": "YOLOv8 + YOLO-World", "model_path": self.model_path, "world_model_path": self.world_model_path, "supported_hazards": supported_hazards, "message": "当前使用自定义 YOLOv8 与 YOLO-World 联合检测。"}
        if self.model is not None:
            return {"ready": True, "mode": "yolo", "engine_name": "自定义 YOLOv8", "model_path": self.model_path, "supported_hazards": supported_hazards, "message": "当前使用自定义 YOLOv8 检测。"}
        if self.world_model is not None:
            return {"ready": True, "mode": "world", "engine_name": "YOLO-World 零样本", "model_path": self.world_model_path, "supported_hazards": supported_hazards, "message": "当前启用 YOLO-World 零样本检测与规则复核。"}
        if self.mock_enabled:
            return {"ready": False, "mode": "mock", "engine_name": "演示数据模式", "model_path": self.model_path, "supported_hazards": supported_hazards, "message": "未加载可用模型，返回演示数据。"}
        message = "当前未加载可用检测模型。"
        if self.world_load_error:
            message = f"YOLO-World load failed: {self.world_load_error}"
        elif self.model_load_error:
            message = f"YOLO load failed: {self.model_load_error}"
        return {"ready": False, "mode": "offline", "engine_name": "offline", "model_path": self.model_path, "supported_hazards": supported_hazards, "message": message}

    def detect_image(self, image_path: Path) -> tuple[list[dict[str, Any]], int, int]:
        frame = cv2.imread(str(image_path))
        if frame is None:
            return [], 0, 0
        detections = self.detect_frame(frame)
        height, width = frame.shape[:2]
        return detections, width, height

    def detect_frame(self, frame: np.ndarray) -> list[dict[str, Any]]:
        if frame is None or frame.size == 0:
            return []
        raw: list[dict[str, Any]] = []
        if self.model is not None:
            raw.extend(self._detect_with_yolo(frame))
        if self.world_model is not None:
            raw.extend(self._detect_with_world(frame))
        primary = self._postprocess_detections(frame, raw, from_mock=False) if raw else []
        if primary or self.world_model is None or not self.world_rescue_enabled:
            return primary
        direct_rescue_raw = self._detect_with_world(
            frame,
            confidence_override=self.world_original_rescue_confidence_threshold,
        )
        direct_rescue = self._postprocess_detections(frame, direct_rescue_raw, from_mock=False)
        if direct_rescue:
            for item in direct_rescue:
                item["detection_source"] = f"{item.get('detection_source') or 'YOLO-World'} + original-rescue"
            return direct_rescue
        enhanced = self._enhance_frame(frame)
        rescue_raw = self._detect_with_world(enhanced, confidence_override=self.world_rescue_confidence_threshold)
        rescue = self._postprocess_detections(frame, rescue_raw, from_mock=False)
        if rescue:
            for item in rescue:
                item["detection_source"] = f"{item.get('detection_source') or 'YOLO-World'} + rescue"
            return rescue
        if self.mock_enabled:
            return self._postprocess_detections(frame, self._mock_detect(frame), from_mock=True)
        return []

    def _detect_with_yolo(self, frame: np.ndarray) -> list[dict[str, Any]]:
        if self.model is None:
            return []
        detections: list[dict[str, Any]] = []
        try:
            results = self.model.predict(frame, conf=self.confidence_threshold, device=self.device, verbose=False, imgsz=self.image_size)
            if not results:
                return detections
            result = results[0]
            names = result.names if hasattr(result, "names") else {}
            for box in result.boxes:
                label = str(names.get(int(box.cls[0].item()), ""))
                hazard_name = get_hazard_name_from_label(label)
                if not hazard_name:
                    continue
                x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                meta = HAZARD_CATALOG[hazard_name]
                detections.append({"type": hazard_name, "risk_level": meta["risk_level"], "confidence": round(float(box.conf[0].item()), 2), "bbox": [x1, y1, x2, y2], "description": meta["description"], "location": meta["default_location"], "detection_source": f"YOLOv8({self.device})"})
        except Exception:
            return []
        return detections

    def _detect_with_world(self, frame: np.ndarray, confidence_override: float | None = None) -> list[dict[str, Any]]:
        if self.world_model is None:
            return []
        detections: list[dict[str, Any]] = []
        object_hits: dict[str, list[dict[str, Any]]] = {}
        conf = confidence_override if confidence_override is not None else self.world_confidence_threshold
        try:
            results = self.world_model.predict(frame, conf=conf, device=self.device, verbose=False, imgsz=self.image_size)
            if not results:
                return detections
            result = results[0]
            names = result.names if hasattr(result, "names") else {}
            for box in result.boxes:
                label = str(names.get(int(box.cls[0].item()), "")).strip()
                lookup = self.world_prompt_meta.get(label.lower())
                if not lookup:
                    continue
                bbox = [int(v) for v in box.xyxy[0].tolist()]
                confidence = round(float(box.conf[0].item()), 2)
                if lookup["kind"] == "hazard":
                    hazard_name = lookup["target"]
                    meta = HAZARD_CATALOG[hazard_name]
                    detections.append({"type": hazard_name, "risk_level": meta["risk_level"], "confidence": confidence, "bbox": bbox, "description": meta["description"], "location": meta["default_location"], "validator": "零样本检测 + 规则复核", "evidence": f"prompt={lookup['prompt']}, conf={confidence:.2f}", "analysis_tags": ["YOLO-World", lookup["prompt"]], "detection_source": "YOLO-World", "postprocess_threshold": self.world_post_thresholds.get(hazard_name, 0.18), "min_area_ratio": self.world_min_area_ratios.get(hazard_name, 0.0010)})
                else:
                    object_hits.setdefault(lookup["target"], []).append({"label": lookup["prompt"], "confidence": confidence, "bbox": bbox})
        except Exception:
            return []
        h, w = frame.shape[:2]
        detections.extend(self._infer_liquid_near_electric(object_hits, w, h))
        detections.extend(self._infer_fire_extinguisher_blocked(object_hits, w, h))
        detections.extend(self._infer_power_strip_chain(object_hits, w, h))
        detections.extend(self._infer_wire_clutter(object_hits, w, h))
        detections.extend(self._infer_passage_blocked(object_hits, w, h))
        detections.extend(self._infer_combustible_near_electric(object_hits, w, h))
        detections.extend(self._infer_exit_blocked(object_hits, w, h))
        detections.extend(self._infer_floor_liquid(object_hits, w, h))
        detections.extend(self._infer_fire_or_smoking(object_hits, w, h))
        return detections

    def _postprocess_detections(self, frame: np.ndarray, detections: list[dict[str, Any]], *, from_mock: bool) -> list[dict[str, Any]]:
        if not detections:
            return []
        height, width = frame.shape[:2]
        filtered: list[dict[str, Any]] = []
        for raw in detections:
            hazard_name = str(raw.get("type") or raw.get("hazard_type") or "").strip()
            if hazard_name not in HAZARD_CATALOG:
                continue
            bbox = self._sanitize_bbox(raw.get("bbox"), width, height)
            if not bbox:
                continue
            confidence = float(raw.get("confidence") or 0.0)
            threshold = float(raw.get("postprocess_threshold") or self.class_conf_thresholds.get(hazard_name, self.confidence_threshold))
            if confidence < threshold:
                continue
            area_ratio = self._area_ratio(bbox, width, height)
            min_area_ratio = float(raw.get("min_area_ratio") or self.class_min_area_ratios.get(hazard_name, 0.0015))
            max_area_ratio = float(raw.get("max_area_ratio") or self.max_area_ratio)
            if area_ratio < min_area_ratio or area_ratio > max_area_ratio:
                continue
            x1, y1, x2, y2 = bbox
            crop = frame[y1:y2, x1:x2]
            validation = self._validate_crop(hazard_name, crop, area_ratio, bbox=bbox, frame_shape=frame.shape)
            if not validation["passed"]:
                continue
            meta = HAZARD_CATALOG[hazard_name]
            analysis_tags = list(dict.fromkeys(list(raw.get("analysis_tags") or []) + list(validation["analysis_tags"])))
            filtered.append({"type": hazard_name, "risk_level": raw.get("risk_level") or meta["risk_level"], "confidence": round(confidence, 2), "bbox": bbox, "description": raw.get("description") or meta["description"], "location": raw.get("location") or meta["default_location"], "analysis_tags": analysis_tags, "validator": raw.get("validator") or validation["validator"], "evidence": raw.get("evidence") or validation["evidence"], "box_area_ratio": round(area_ratio, 4), "detection_source": raw.get("detection_source") or ("mock" if from_mock else f"YOLOv8({self.device})")})
        filtered.sort(key=lambda item: (1 if item["risk_level"] == "高" else 0, item["confidence"]), reverse=True)
        grouped: dict[str, list[dict[str, Any]]] = {}
        for item in filtered:
            bucket = grouped.setdefault(item["type"], [])
            if any(self._is_same_target(existing["bbox"], item["bbox"], width, height) for existing in bucket):
                continue
            if len(bucket) >= self.max_per_type:
                continue
            bucket.append(item)
        merged = [item for bucket in grouped.values() for item in bucket]
        merged.sort(key=lambda item: (item["risk_level"] == "高", item["confidence"]), reverse=True)
        return merged

    def _validate_crop(self, hazard_name: str, crop: np.ndarray, area_ratio: float, *, bbox: list[int] | None, frame_shape: tuple[int, ...] | None) -> dict[str, Any]:
        if crop is None or crop.size == 0:
            return {"passed": False, "analysis_tags": ["invalid-box"], "validator": "规则复核", "evidence": "invalid crop"}
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        edge_density = float(np.count_nonzero(cv2.Canny(gray, 50, 150))) / float(gray.size)
        texture_score = float(np.std(gray))
        line_count = self._count_lines(gray)
        warm_ratio = self._warm_color_ratio(hsv)
        tags = [f"edge={edge_density:.2f}", f"texture={texture_score:.1f}", f"lines={line_count}"]
        if hazard_name == HZ_WIRE_CLUTTER:
            if line_count < 5 and (edge_density < 0.03 or texture_score < 12):
                return {"passed": False, "analysis_tags": tags + ["weak-wire-signal"], "validator": "线缆纹理复核", "evidence": "wire texture not strong enough"}
            return {"passed": True, "analysis_tags": tags + ["wire-pass"], "validator": "线缆纹理复核", "evidence": f"wire lines={line_count}, edge={edge_density:.2f}"}
        if hazard_name == HZ_DAMAGED_WIRE:
            if line_count < 3 or edge_density < 0.025:
                return {"passed": False, "analysis_tags": tags + ["weak-damage-signal"], "validator": "线缆破损复核", "evidence": "damaged wire signal not strong enough"}
            return {"passed": True, "analysis_tags": tags + ["damage-pass"], "validator": "线缆破损复核", "evidence": f"damage lines={line_count}, edge={edge_density:.2f}"}
        if hazard_name == HZ_PASSAGE and area_ratio < 0.015:
            return {"passed": False, "analysis_tags": tags + ["small-area"], "validator": "通道占用复核", "evidence": "blocked area too small"}
        if hazard_name == HZ_EXIT_BLOCKED and area_ratio < 0.008:
            return {"passed": False, "analysis_tags": tags + ["small-cover"], "validator": "出口遮挡复核", "evidence": "cover area too small"}
        if hazard_name == HZ_FLOOR_LIQUID:
            frame_height = frame_shape[0] if frame_shape else 0
            center_y = self._center(bbox)[1] if bbox else 0
            if frame_height and center_y < frame_height * 0.42:
                return {"passed": False, "analysis_tags": tags + ["not-floor-zone"], "validator": "??????", "evidence": "target not in floor area"}
            if area_ratio > 0.18:
                return {"passed": False, "analysis_tags": tags + ["oversized-floor-area"], "validator": "??????", "evidence": "floor liquid area too large, likely reflection"}
            return {"passed": True, "analysis_tags": tags + ["floor-pass"], "validator": "??????", "evidence": f"floor area={area_ratio:.3f}"}
        if hazard_name == HZ_OPEN_FLAME:
            if warm_ratio < 0.008 and texture_score < 10:
                return {"passed": False, "analysis_tags": tags + ["weak-flame-signal"], "validator": "????", "evidence": "warm color signal too weak"}
            return {"passed": True, "analysis_tags": tags + [f"warm={warm_ratio:.2f}"], "validator": "????", "evidence": f"warm={warm_ratio:.2f}"}
        if hazard_name == HZ_PANEL_OPEN:
            frame_height = frame_shape[0] if frame_shape else 0
            center_y = self._center(bbox)[1] if bbox else 0
            if area_ratio < 0.003:
                return {"passed": False, "analysis_tags": tags + ["small-panel"], "validator": "??????", "evidence": "panel target too small"}
            if area_ratio > 0.02:
                return {"passed": False, "analysis_tags": tags + ["oversized-panel"], "validator": "??????", "evidence": "panel area too large"}
            if frame_height and center_y > frame_height * 0.62:
                return {"passed": False, "analysis_tags": tags + ["panel-too-low"], "validator": "??????", "evidence": "panel target too low in frame"}
            if self._box_aspect_ratio(bbox) > 1.6:
                return {"passed": False, "analysis_tags": tags + ["panel-aspect-mismatch"], "validator": "??????", "evidence": "panel aspect ratio mismatch"}
            if line_count < 6 or texture_score < 18:
                return {"passed": False, "analysis_tags": tags + ["weak-panel-detail"], "validator": "??????", "evidence": "panel detail not strong enough"}
            return {"passed": True, "analysis_tags": tags + ["panel-pass"], "validator": "??????", "evidence": f"panel lines={line_count}"}
        validator = "规则复核"
        if hazard_name == HZ_PASSAGE:
            validator = "通道占用复核"
        elif hazard_name == HZ_EXIT_BLOCKED:
            validator = "出口遮挡复核"
        elif hazard_name == HZ_LIQUID_NEAR_ELECTRIC:
            validator = "邻近关系复核"
        elif hazard_name == HZ_COMBUSTIBLE_NEAR_ELECTRIC:
            validator = "可燃物邻近复核"
        elif hazard_name == HZ_PANEL_OPEN:
            validator = "面板状态复核"
        elif hazard_name == HZ_FLOOR_LIQUID:
            validator = "地面液体复核"
        elif hazard_name == HZ_OPEN_FLAME:
            validator = "火源复核"
        return {"passed": True, "analysis_tags": tags + ["rule-pass"], "validator": validator, "evidence": f"area={area_ratio:.3f}"}

    def _infer_liquid_near_electric(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        detections: list[dict[str, Any]] = []
        diagonal = max(math.hypot(width, height), 1.0)
        electrical_contexts = list(object_hits.get("electric", [])) + list(object_hits.get("power_strip", []))
        for liquid in object_hits.get("liquid", []):
            for electric in electrical_contexts:
                gap_ratio = self._edge_distance(liquid["bbox"], electric["bbox"]) / diagonal
                overlap = self._iou(liquid["bbox"], electric["bbox"])
                if gap_ratio > 0.18 and overlap < 0.01:
                    continue
                avg_conf = (float(liquid["confidence"]) + float(electric["confidence"])) / 2.0
                proximity_factor = max(0.68, 1.0 - gap_ratio * 2.1)
                confidence = round(max(min(liquid["confidence"], electric["confidence"]), avg_conf * 0.92) * proximity_factor, 2)
                tags = ["liquid", "electric", "near"]
                if overlap >= 0.03 or gap_ratio <= 0.015:
                    confidence = round(min(0.99, confidence + 0.05), 2)
                    tags.append("contact-risk")
                if any(keyword in electric["label"] for keyword in ["adapter", "charger", "socket", "power", "strip"]):
                    confidence = round(min(0.99, confidence + 0.04), 2)
                    tags.append("critical-power-context")
                detections.append(
                    self._build_inferred_detection(
                        HZ_LIQUID_NEAR_ELECTRIC,
                        confidence,
                        self._union_box(liquid["bbox"], electric["bbox"]),
                        "物体关系推断",
                        f"{liquid['label']} near {electric['label']}, gap={gap_ratio:.3f}, iou={overlap:.3f}",
                        tags,
                    )
                )
        return detections

    def _infer_fire_extinguisher_blocked(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        detections: list[dict[str, Any]] = []
        diagonal = max(math.hypot(width, height), 1.0)
        for extinguisher in object_hits.get("extinguisher", []):
            for obstacle in object_hits.get("blocking_object", []):
                overlap = self._coverage_ratio(extinguisher["bbox"], obstacle["bbox"])
                gap_ratio = self._edge_distance(extinguisher["bbox"], obstacle["bbox"]) / diagonal
                if overlap < 0.05 and gap_ratio > 0.04:
                    continue
                confidence = round(min(extinguisher["confidence"], obstacle["confidence"]) * max(0.62, 1.0 - gap_ratio * 3.0), 2)
                detections.append(self._build_inferred_detection(HZ_EXTINGUISHER, confidence, self._union_box(extinguisher["bbox"], obstacle["bbox"]), "遮挡推断", f"{obstacle['label']} blocks extinguisher", ["extinguisher", "block"]))
        return detections

    def _infer_power_strip_chain(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        detections: list[dict[str, Any]] = []
        strips = object_hits.get("power_strip", [])
        if len(strips) < 2:
            return detections
        diagonal = max(math.hypot(width, height), 1.0)
        for idx in range(len(strips)):
            for jdx in range(idx + 1, len(strips)):
                first, second = strips[idx], strips[jdx]
                gap_ratio = self._edge_distance(first["bbox"], second["bbox"]) / diagonal
                if gap_ratio > 0.18 and self._iou(first["bbox"], second["bbox"]) < 0.02:
                    continue
                confidence = round(min(first["confidence"], second["confidence"]) * max(0.60, 1.0 - gap_ratio * 2.4), 2)
                detections.append(self._build_inferred_detection(HZ_POWER_STRIP, confidence, self._union_box(first["bbox"], second["bbox"]), "配对推断", "power strips too close", ["power_strip", "pair"]))
        return detections

    def _infer_wire_clutter(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        wires = object_hits.get("wire", [])
        if not wires:
            return []
        detections: list[dict[str, Any]] = []
        for cluster in self._cluster_hits(wires, width, height, gap_ratio_limit=0.06):
            union_box = self._merge_boxes([item["bbox"] for item in cluster])
            area_ratio = self._area_ratio(union_box, width, height)
            if len(cluster) < 2 and self._box_aspect_ratio(union_box) < 2.8:
                continue
            confidence = round(sum(item["confidence"] for item in cluster) / len(cluster) * min(1.0, 0.72 + 0.05 * len(cluster)), 2)
            detections.append(self._build_inferred_detection(HZ_WIRE_CLUTTER, confidence, union_box, "聚集推断", f"wire cluster area={area_ratio:.3f}", ["wire", "cluster"]))
        return detections

    def _infer_passage_blocked(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        candidates: list[dict[str, Any]] = []
        for obstacle in object_hits.get("passage_object", []):
            bbox = obstacle["bbox"]
            area_ratio = self._area_ratio(bbox, width, height)
            cx, cy = self._center(bbox)
            if area_ratio >= 0.015 and width * 0.12 <= cx <= width * 0.88 and cy >= height * 0.40:
                candidates.append(obstacle)
        if not candidates:
            return []
        detections: list[dict[str, Any]] = []
        for cluster in self._cluster_hits(candidates, width, height, gap_ratio_limit=0.08):
            union_box = self._merge_boxes([item["bbox"] for item in cluster])
            area_ratio = self._area_ratio(union_box, width, height)
            if area_ratio < 0.020 and len(cluster) < 2:
                continue
            avg_conf = sum(item["confidence"] for item in cluster) / len(cluster)
            confidence = round(avg_conf * min(1.0, 0.70 + area_ratio * 2.5 + 0.04 * len(cluster)), 2)
            detections.append(self._build_inferred_detection(HZ_PASSAGE, confidence, union_box, "通道占用推断", f"passage blocked area={area_ratio:.3f}", ["passage", "obstacle"]))
        return detections

    def _infer_combustible_near_electric(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        detections: list[dict[str, Any]] = []
        diagonal = max(math.hypot(width, height), 1.0)
        for combustible in object_hits.get("combustible", []):
            for electric in object_hits.get("electric", []):
                gap_ratio = self._edge_distance(combustible["bbox"], electric["bbox"]) / diagonal
                if gap_ratio > 0.12 and self._iou(combustible["bbox"], electric["bbox"]) < 0.01:
                    continue
                confidence = round(min(combustible["confidence"], electric["confidence"]) * max(0.60, 1.0 - gap_ratio * 2.4), 2)
                detections.append(self._build_inferred_detection(HZ_COMBUSTIBLE_NEAR_ELECTRIC, confidence, self._union_box(combustible["bbox"], electric["bbox"]), "可燃物邻近推断", f"{combustible['label']} near {electric['label']}", ["combustible", "electric"]))
        return detections

    def _infer_exit_blocked(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        detections: list[dict[str, Any]] = []
        diagonal = max(math.hypot(width, height), 1.0)
        for exit_target in object_hits.get("exit", []):
            for obstacle in object_hits.get("blocking_object", []):
                overlap = self._coverage_ratio(exit_target["bbox"], obstacle["bbox"])
                gap_ratio = self._edge_distance(exit_target["bbox"], obstacle["bbox"]) / diagonal
                if overlap < 0.02 and gap_ratio > 0.05:
                    continue
                confidence = round(min(exit_target["confidence"], obstacle["confidence"]) * max(0.60, 1.0 - gap_ratio * 2.6), 2)
                detections.append(self._build_inferred_detection(HZ_EXIT_BLOCKED, confidence, self._union_box(exit_target["bbox"], obstacle["bbox"]), "出口遮挡推断", f"{obstacle['label']} near {exit_target['label']}", ["exit", "block"]))
        return detections

    def _infer_floor_liquid(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        detections: list[dict[str, Any]] = []
        candidates = list(object_hits.get("floor_liquid", []))
        for liquid in object_hits.get("liquid", []):
            _, cy = self._center(liquid["bbox"])
            if cy >= height * 0.52 and self._area_ratio(liquid["bbox"], width, height) >= 0.0025:
                candidates.append(liquid)
        for item in candidates:
            bbox = item["bbox"]
            area_ratio = self._area_ratio(bbox, width, height)
            if area_ratio < 0.004:
                continue
            confidence = round(item["confidence"] * min(1.0, 0.76 + area_ratio * 2.0), 2)
            detections.append(self._build_inferred_detection(HZ_FLOOR_LIQUID, confidence, bbox, "地面区域推断", f"floor liquid area={area_ratio:.3f}", ["floor", "liquid"]))
        return detections

    def _infer_fire_or_smoking(self, object_hits: dict[str, list[dict[str, Any]]], width: int, height: int) -> list[dict[str, Any]]:
        return [self._build_inferred_detection(HZ_OPEN_FLAME, item["confidence"], item["bbox"], "火源推断", f"fire source={item['label']}", ["fire"]) for item in object_hits.get("flame", [])]

    def _build_inferred_detection(self, hazard_name: str, confidence: float, bbox: list[int], validator: str, evidence: str, analysis_tags: list[str]) -> dict[str, Any]:
        meta = HAZARD_CATALOG[hazard_name]
        return {"type": hazard_name, "risk_level": meta["risk_level"], "confidence": round(confidence, 2), "bbox": bbox, "description": meta["description"], "location": meta["default_location"], "validator": validator, "evidence": evidence, "analysis_tags": analysis_tags, "detection_source": "YOLO-World relation", "postprocess_threshold": self.world_post_thresholds.get(hazard_name, 0.18), "min_area_ratio": self.world_min_area_ratios.get(hazard_name, 0.0010)}

    @staticmethod
    def _sanitize_bbox(raw_bbox: Any, width: int, height: int) -> list[int]:
        if not isinstance(raw_bbox, (list, tuple)) or len(raw_bbox) != 4:
            return []
        x1, y1, x2, y2 = [int(float(v)) for v in raw_bbox]
        x1 = max(0, min(x1, width - 1))
        y1 = max(0, min(y1, height - 1))
        x2 = max(x1 + 1, min(x2, width))
        y2 = max(y1 + 1, min(y2, height))
        return [x1, y1, x2, y2]

    @staticmethod
    def _area_ratio(bbox: list[int], width: int, height: int) -> float:
        x1, y1, x2, y2 = bbox
        return max(1, (x2 - x1) * (y2 - y1)) / max(1, width * height)

    @staticmethod
    def _iou(box_a: list[int], box_b: list[int]) -> float:
        ax1, ay1, ax2, ay2 = box_a
        bx1, by1, bx2, by2 = box_b
        inter_x1, inter_y1 = max(ax1, bx1), max(ay1, by1)
        inter_x2, inter_y2 = min(ax2, bx2), min(ay2, by2)
        inter = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
        union = max(1, (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter)
        return inter / union

    @staticmethod
    def _coverage_ratio(target_box: list[int], obstacle_box: list[int]) -> float:
        tx1, ty1, tx2, ty2 = target_box
        ox1, oy1, ox2, oy2 = obstacle_box
        inter_x1, inter_y1 = max(tx1, ox1), max(ty1, oy1)
        inter_x2, inter_y2 = min(tx2, ox2), min(ty2, oy2)
        inter = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
        return inter / max(1, (tx2 - tx1) * (ty2 - ty1))

    @staticmethod
    def _edge_distance(box_a: list[int], box_b: list[int]) -> float:
        ax1, ay1, ax2, ay2 = box_a
        bx1, by1, bx2, by2 = box_b
        dx = max(bx1 - ax2, ax1 - bx2, 0)
        dy = max(by1 - ay2, ay1 - by2, 0)
        return float(math.hypot(dx, dy))

    @staticmethod
    def _union_box(box_a: list[int], box_b: list[int]) -> list[int]:
        return [min(box_a[0], box_b[0]), min(box_a[1], box_b[1]), max(box_a[2], box_b[2]), max(box_a[3], box_b[3])]

    def _merge_boxes(self, boxes: list[list[int]]) -> list[int]:
        merged = boxes[0]
        for bbox in boxes[1:]:
            merged = self._union_box(merged, bbox)
        return merged

    @staticmethod
    def _center(bbox: list[int]) -> tuple[float, float]:
        x1, y1, x2, y2 = bbox
        return (x1 + x2) / 2.0, (y1 + y2) / 2.0

    @staticmethod
    def _box_aspect_ratio(bbox: list[int]) -> float:
        x1, y1, x2, y2 = bbox
        width = max(1, x2 - x1)
        height = max(1, y2 - y1)
        return max(width / height, height / width)

    def _cluster_hits(self, hits: list[dict[str, Any]], width: int, height: int, *, gap_ratio_limit: float) -> list[list[dict[str, Any]]]:
        if not hits:
            return []
        diagonal = max(math.hypot(width, height), 1.0)
        clusters: list[list[dict[str, Any]]] = []
        for hit in hits:
            matched = None
            for cluster in clusters:
                if any(self._iou(existing["bbox"], hit["bbox"]) >= 0.01 or self._edge_distance(existing["bbox"], hit["bbox"]) / diagonal <= gap_ratio_limit for existing in cluster):
                    matched = cluster
                    break
            if matched is None:
                clusters.append([hit])
            else:
                matched.append(hit)
        return clusters

    def _is_same_target(self, box_a: list[int], box_b: list[int], width: int, height: int) -> bool:
        if self._iou(box_a, box_b) >= 0.35:
            return True
        diagonal = max(math.hypot(width, height), 1.0)
        gap_ratio = self._edge_distance(box_a, box_b) / diagonal
        area_gap = abs(self._area_ratio(box_a, width, height) - self._area_ratio(box_b, width, height))
        return gap_ratio <= 0.04 and area_gap <= 0.015

    @staticmethod
    def _count_lines(gray: np.ndarray) -> int:
        height, width = gray.shape[:2]
        min_line_length = max(12, int(min(width, height) * 0.18))
        lines = cv2.HoughLinesP(cv2.Canny(gray, 60, 160), 1, np.pi / 180, threshold=24, minLineLength=min_line_length, maxLineGap=10)
        return 0 if lines is None else int(len(lines))

    @staticmethod
    def _warm_color_ratio(hsv: np.ndarray) -> float:
        lower_red1 = np.array([0, 70, 80])
        upper_red1 = np.array([18, 255, 255])
        lower_red2 = np.array([160, 70, 80])
        upper_red2 = np.array([180, 255, 255])
        lower_orange = np.array([10, 70, 80])
        upper_orange = np.array([40, 255, 255])
        mask = cv2.inRange(hsv, lower_red1, upper_red1) | cv2.inRange(hsv, lower_red2, upper_red2) | cv2.inRange(hsv, lower_orange, upper_orange)
        return float(np.count_nonzero(mask)) / float(mask.size)

    @staticmethod
    def _enhance_frame(frame: np.ndarray) -> np.ndarray:
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l_channel, a_channel, b_channel = cv2.split(lab)
        enhanced_l = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8)).apply(l_channel)
        enhanced = cv2.cvtColor(cv2.merge([enhanced_l, a_channel, b_channel]), cv2.COLOR_LAB2BGR)
        blurred = cv2.GaussianBlur(enhanced, (0, 0), 1.2)
        return cv2.addWeighted(enhanced, 1.08, blurred, -0.08, 0)

    def _mock_detect(self, frame: np.ndarray) -> list[dict[str, Any]]:
        height, width = frame.shape[:2]
        digest = hashlib.sha256(frame.tobytes()).hexdigest()
        hazard_names = list(HAZARD_CATALOG.keys())
        detection_count = 1 + int(digest[0], 16) % 3
        start = int(digest[1], 16) % len(hazard_names)
        selected_names: list[str] = []
        for offset in range(len(hazard_names)):
            hazard = hazard_names[(start + offset) % len(hazard_names)]
            if hazard not in selected_names:
                selected_names.append(hazard)
            if len(selected_names) >= detection_count:
                break
        detections: list[dict[str, Any]] = []
        for idx, hazard_name in enumerate(selected_names):
            size_w = max(int(width * (0.16 + (int(digest[2 + idx], 16) % 4) * 0.05)), 40)
            size_h = max(int(height * (0.15 + (int(digest[3 + idx], 16) % 4) * 0.05)), 40)
            max_x = max(width - size_w - 1, 1)
            max_y = max(height - size_h - 1, 1)
            x1 = int((int(digest[4 + idx], 16) / 15) * max_x)
            y1 = int((int(digest[5 + idx], 16) / 15) * max_y)
            x2 = min(x1 + size_w, width - 1)
            y2 = min(y1 + size_h, height - 1)
            meta = HAZARD_CATALOG[hazard_name]
            detections.append({"type": hazard_name, "risk_level": meta["risk_level"], "confidence": round(0.64 + (int(digest[6 + idx], 16) / 15) * 0.3, 2), "bbox": [x1, y1, x2, y2], "description": meta["description"], "location": meta["default_location"]})
        return detections
