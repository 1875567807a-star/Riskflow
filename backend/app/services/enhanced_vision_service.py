from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np

from .hazard_catalog import HAZARD_CATALOG

try:
    from ultralytics import YOLO
except Exception:  # pragma: no cover
    YOLO = None


HZ_NO_HELMET = "未佩戴安全帽"
HZ_NO_EYE_PROTECTION = "未佩戴护目镜"
HZ_NO_PROTECTIVE_CLOTHING = "未穿安全防护服"
HZ_NO_GLOVES = "未佩戴防护手套"
HZ_NO_MASK = "未佩戴防护口罩"
HZ_FIRE_SMOKE = "火焰烟雾预警"
HZ_PERSON_FALL = "人员跌倒或倒地"


ENHANCED_HAZARD_TYPES = {
    HZ_NO_HELMET,
    HZ_NO_EYE_PROTECTION,
    HZ_NO_PROTECTIVE_CLOTHING,
    HZ_NO_GLOVES,
    HZ_NO_MASK,
    HZ_FIRE_SMOKE,
    HZ_PERSON_FALL,
}


DIRECT_LABEL_MAP = {
    "no-hardhat": HZ_NO_HELMET,
    "no hardhat": HZ_NO_HELMET,
    "no_helmet": HZ_NO_HELMET,
    "no-helmet": HZ_NO_HELMET,
    "without helmet": HZ_NO_HELMET,
    "person without helmet": HZ_NO_HELMET,
    "no-goggles": HZ_NO_EYE_PROTECTION,
    "no goggles": HZ_NO_EYE_PROTECTION,
    "no-safety-glasses": HZ_NO_EYE_PROTECTION,
    "no safety glasses": HZ_NO_EYE_PROTECTION,
    "without safety glasses": HZ_NO_EYE_PROTECTION,
    "no-safety vest": HZ_NO_PROTECTIVE_CLOTHING,
    "no-safety-vest": HZ_NO_PROTECTIVE_CLOTHING,
    "no safety vest": HZ_NO_PROTECTIVE_CLOTHING,
    "no-lab-coat": HZ_NO_PROTECTIVE_CLOTHING,
    "no lab coat": HZ_NO_PROTECTIVE_CLOTHING,
    "without lab coat": HZ_NO_PROTECTIVE_CLOTHING,
    "no-gloves": HZ_NO_GLOVES,
    "no gloves": HZ_NO_GLOVES,
    "without gloves": HZ_NO_GLOVES,
    "no-mask": HZ_NO_MASK,
    "no mask": HZ_NO_MASK,
    "without mask": HZ_NO_MASK,
    "fire": HZ_FIRE_SMOKE,
    "flame": HZ_FIRE_SMOKE,
    "smoke": HZ_FIRE_SMOKE,
    "smoking": HZ_FIRE_SMOKE,
    "fall": HZ_PERSON_FALL,
    "fallen": HZ_PERSON_FALL,
    "falling": HZ_PERSON_FALL,
    "person lying": HZ_PERSON_FALL,
    "lying person": HZ_PERSON_FALL,
}


GEAR_LABEL_GROUPS = {
    "helmet": {"hardhat", "helmet", "safety helmet", "head_helmet"},
    "eye": {"goggles", "safety glasses", "protective glasses", "eye protection"},
    "clothing": {"safety vest", "vest", "reflective jacket", "lab coat", "protective clothing"},
    "gloves": {"glove", "gloves", "protective gloves"},
    "mask": {"mask", "face mask", "respirator"},
}


class EnhancedVisionService:
    """Optional safety-specialized detectors inspired by GitHub PPE/fire modules.

    The service keeps third-party model integration weight-driven: if a model file is
    present or configured, it participates in detection. If no model is available,
    the existing YOLO-World and VLM pipeline keeps working unchanged.
    """

    def __init__(self) -> None:
        backend_dir = Path(__file__).resolve().parents[2]
        self.models_dir = backend_dir / "models"
        self.device = os.getenv("ENHANCED_VISION_DEVICE", os.getenv("YOLO_DEVICE", "cpu")).strip() or "cpu"
        self.image_size = int(os.getenv("ENHANCED_VISION_IMGSZ", os.getenv("YOLO_IMGSZ", "960")))
        self.enabled = os.getenv("ENHANCED_VISION_ENABLED", "1").strip() != "0"
        self.ppe_enabled = self.enabled and os.getenv("PPE_DETECTION_ENABLED", "1").strip() != "0"
        self.fire_enabled = self.enabled and os.getenv("FIRE_SMOKE_DETECTION_ENABLED", "1").strip() != "0"
        self.ppe_confidence = float(os.getenv("PPE_CONF_THRESHOLD", "0.48"))
        self.fire_confidence = float(os.getenv("FIRE_SMOKE_CONF_THRESHOLD", "0.35"))
        self.absence_inference_enabled = os.getenv("PPE_ABSENCE_INFERENCE_ENABLED", "1").strip() != "0"
        self.min_person_area_ratio = float(os.getenv("PPE_MIN_PERSON_AREA_RATIO", "0.025"))
        self.max_per_type = max(1, int(os.getenv("ENHANCED_VISION_MAX_PER_TYPE", "4")))

        self.ppe_model_path = self._resolve_model_path(
            "PPE_MODEL_PATH",
            [
                "ppe-best.pt",
                "ppe_best.pt",
                "safety-gear-best.pt",
                "safety_gear_best.pt",
                "helmet-vest-best.pt",
                "helmet_vest_best.pt",
                "ppe.onnx",
            ],
        )
        self.fire_model_path = self._resolve_model_path(
            "FIRE_SMOKE_MODEL_PATH",
            [
                "fire-smoke-best.pt",
                "fire_smoke_best.pt",
                "fire-and-smoke-best.pt",
                "fire_and_smoke_best.pt",
                "firenetv1.pt",
                "fire-smoke.onnx",
            ],
        )
        self.ppe_model = self._load_model(self.ppe_model_path) if self.ppe_enabled else None
        self.fire_model = self._load_model(self.fire_model_path) if self.fire_enabled else None
        self.ppe_load_error = "" if self.ppe_model is not None or not self.ppe_model_path else "model not loaded"
        self.fire_load_error = "" if self.fire_model is not None or not self.fire_model_path else "model not loaded"

    def _resolve_model_path(self, env_name: str, filenames: list[str]) -> str:
        env_path = os.getenv(env_name, "").strip()
        if env_path:
            return env_path
        for filename in filenames:
            candidate = self.models_dir / filename
            if candidate.exists():
                return str(candidate)
        return ""

    @staticmethod
    def _load_model(model_path: str):
        if not YOLO or not model_path:
            return None
        try:
            return YOLO(model_path)
        except Exception:
            return None

    def get_status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "device": self.device,
            "image_size": self.image_size,
            "ppe": {
                "enabled": self.ppe_enabled,
                "ready": self.ppe_model is not None,
                "model_path": self.ppe_model_path,
                "confidence": self.ppe_confidence,
                "absence_inference_enabled": self.absence_inference_enabled,
                "supported_hazards": [
                    HZ_NO_HELMET,
                    HZ_NO_EYE_PROTECTION,
                    HZ_NO_PROTECTIVE_CLOTHING,
                    HZ_NO_GLOVES,
                    HZ_NO_MASK,
                ],
            },
            "fire_smoke": {
                "enabled": self.fire_enabled,
                "ready": self.fire_model is not None,
                "model_path": self.fire_model_path,
                "confidence": self.fire_confidence,
                "supported_hazards": [HZ_FIRE_SMOKE],
            },
            "message": self._status_message(),
        }

    def _status_message(self) -> str:
        ready = []
        if self.ppe_model is not None:
            ready.append("PPE安全着装模型")
        if self.fire_model is not None:
            ready.append("火焰烟雾模型")
        if ready:
            return "已启用增强识别：" + "、".join(ready)
        return "未发现增强模型权重，系统将继续使用 YOLO-World 与 VLM 复核。"

    def detect_frame(self, frame: np.ndarray, *, profile: str = "image") -> list[dict[str, Any]]:
        if frame is None or getattr(frame, "size", 0) == 0 or not self.enabled:
            return []
        detections: list[dict[str, Any]] = []
        detections.extend(self._detect_fire_smoke(frame))
        detections.extend(self._detect_ppe(frame))
        return self._postprocess(frame, detections)

    def _detect_fire_smoke(self, frame: np.ndarray) -> list[dict[str, Any]]:
        if self.fire_model is None:
            return []
        raw = self._predict(self.fire_model, frame, conf=self.fire_confidence)
        detections: list[dict[str, Any]] = []
        for item in raw:
            hazard_type = self._map_label_to_hazard(item["label"])
            if hazard_type != HZ_FIRE_SMOKE:
                continue
            detections.append(
                self._build_detection(
                    hazard_type,
                    item["confidence"],
                    item["bbox"],
                    "火焰烟雾专用YOLO模型",
                    f"label={item['label']}, conf={item['confidence']:.2f}",
                    ["fire-smoke", item["label"]],
                )
            )
        return detections

    def _detect_ppe(self, frame: np.ndarray) -> list[dict[str, Any]]:
        if self.ppe_model is None:
            return []
        raw = self._predict(self.ppe_model, frame, conf=self.ppe_confidence)
        detections: list[dict[str, Any]] = []
        persons: list[dict[str, Any]] = []
        gear: dict[str, list[dict[str, Any]]] = {key: [] for key in GEAR_LABEL_GROUPS}

        for item in raw:
            normalized = self._normalize_label(item["label"])
            direct_hazard = self._map_label_to_hazard(normalized)
            if direct_hazard and direct_hazard != HZ_FIRE_SMOKE:
                detections.append(
                    self._build_detection(
                        direct_hazard,
                        item["confidence"],
                        item["bbox"],
                        "PPE专用YOLO模型",
                        f"label={item['label']}, conf={item['confidence']:.2f}",
                        ["ppe-direct", normalized],
                    )
                )
                continue
            if normalized in {"person", "worker", "student"}:
                persons.append(item)
                continue
            for group, aliases in GEAR_LABEL_GROUPS.items():
                if normalized in aliases:
                    gear[group].append(item)

        if self.absence_inference_enabled and persons:
            detections.extend(self._infer_missing_ppe(frame, persons, gear))
        return detections

    def _infer_missing_ppe(
        self,
        frame: np.ndarray,
        persons: list[dict[str, Any]],
        gear: dict[str, list[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        height, width = frame.shape[:2]
        detections: list[dict[str, Any]] = []
        for person in persons:
            person_box = self._sanitize_bbox(person["bbox"], width, height)
            if not person_box:
                continue
            if self._area_ratio(person_box, width, height) < self.min_person_area_ratio:
                continue
            head_box = self._relative_region(person_box, y1_ratio=0.0, y2_ratio=0.42)
            torso_box = self._relative_region(person_box, y1_ratio=0.25, y2_ratio=0.78)
            hand_zone = self._relative_region(person_box, y1_ratio=0.38, y2_ratio=0.92, x_pad_ratio=0.16)

            if not self._has_associated_gear(head_box, gear["helmet"]):
                detections.append(
                    self._build_detection(
                        HZ_NO_HELMET,
                        min(0.86, person["confidence"] * 0.92),
                        head_box,
                        "PPE人体区域关联",
                        "person head region has no associated helmet",
                        ["ppe-association", "missing-helmet"],
                    )
                )
            if gear["eye"] and not self._has_associated_gear(head_box, gear["eye"], min_iou=0.01):
                detections.append(
                    self._build_detection(
                        HZ_NO_EYE_PROTECTION,
                        min(0.84, person["confidence"] * 0.88),
                        head_box,
                        "PPE人体区域关联",
                        "person head region has no associated goggles",
                        ["ppe-association", "missing-eye-protection"],
                    )
                )
            if not self._has_associated_gear(torso_box, gear["clothing"], min_iou=0.04):
                detections.append(
                    self._build_detection(
                        HZ_NO_PROTECTIVE_CLOTHING,
                        min(0.86, person["confidence"] * 0.90),
                        torso_box,
                        "PPE人体区域关联",
                        "person torso region has no associated safety clothing",
                        ["ppe-association", "missing-protective-clothing"],
                    )
                )
            if gear["gloves"] and not self._has_associated_gear(hand_zone, gear["gloves"], min_iou=0.01):
                detections.append(
                    self._build_detection(
                        HZ_NO_GLOVES,
                        min(0.82, person["confidence"] * 0.84),
                        hand_zone,
                        "PPE人体区域关联",
                        "person hand region has no associated gloves",
                        ["ppe-association", "missing-gloves"],
                    )
                )
        return detections

    def _predict(self, model, frame: np.ndarray, *, conf: float) -> list[dict[str, Any]]:
        try:
            results = model.predict(frame, conf=conf, device=self.device, verbose=False, imgsz=self.image_size)
        except Exception:
            return []
        if not results:
            return []
        result = results[0]
        names = result.names if hasattr(result, "names") else {}
        detections: list[dict[str, Any]] = []
        for box in result.boxes:
            label = str(names.get(int(box.cls[0].item()), "")).strip()
            bbox = [int(v) for v in box.xyxy[0].tolist()]
            confidence = round(float(box.conf[0].item()), 2)
            detections.append({"label": label, "bbox": bbox, "confidence": confidence})
        return detections

    def _postprocess(self, frame: np.ndarray, detections: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not detections:
            return []
        height, width = frame.shape[:2]
        buckets: dict[str, list[dict[str, Any]]] = {}
        for item in detections:
            hazard_type = str(item.get("type") or "")
            if hazard_type not in HAZARD_CATALOG:
                continue
            bbox = self._sanitize_bbox(item.get("bbox"), width, height)
            if not bbox:
                continue
            area_ratio = self._area_ratio(bbox, width, height)
            if area_ratio < 0.0006 or area_ratio > 0.88:
                continue
            current = dict(item)
            current["bbox"] = bbox
            current["box_area_ratio"] = round(area_ratio, 4)
            bucket = buckets.setdefault(hazard_type, [])
            if any(self._iou(existing["bbox"], bbox) >= 0.55 for existing in bucket):
                continue
            bucket.append(current)

        merged: list[dict[str, Any]] = []
        for bucket in buckets.values():
            bucket.sort(key=lambda item: float(item.get("confidence") or 0.0), reverse=True)
            merged.extend(bucket[: self.max_per_type])
        merged.sort(key=lambda item: (item.get("risk_level") == "高", float(item.get("confidence") or 0.0)), reverse=True)
        return merged

    def _build_detection(
        self,
        hazard_type: str,
        confidence: float,
        bbox: list[int],
        validator: str,
        evidence: str,
        analysis_tags: list[str],
    ) -> dict[str, Any]:
        meta = HAZARD_CATALOG[hazard_type]
        return {
            "type": hazard_type,
            "risk_level": meta["risk_level"],
            "confidence": round(float(confidence), 2),
            "bbox": bbox,
            "description": meta["description"],
            "location": meta["default_location"],
            "validator": validator,
            "evidence": evidence,
            "analysis_tags": analysis_tags,
            "detection_source": "EnhancedVision",
        }

    @classmethod
    def _map_label_to_hazard(cls, label: str) -> str:
        normalized = cls._normalize_label(label)
        if normalized in DIRECT_LABEL_MAP:
            return DIRECT_LABEL_MAP[normalized]
        for key, hazard_type in DIRECT_LABEL_MAP.items():
            if key in normalized:
                return hazard_type
        return ""

    @staticmethod
    def _normalize_label(label: str) -> str:
        return str(label or "").strip().lower().replace("_", " ").replace("/", " ")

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

    @classmethod
    def _has_associated_gear(cls, region_box: list[int], gear_items: list[dict[str, Any]], *, min_iou: float = 0.02) -> bool:
        for item in gear_items:
            bbox = item.get("bbox") or []
            if len(bbox) == 4 and cls._iou(region_box, bbox) >= min_iou:
                return True
            if len(bbox) == 4 and cls._coverage_ratio(bbox, region_box) >= 0.45:
                return True
        return False

    @staticmethod
    def _coverage_ratio(target_box: list[int], region_box: list[int]) -> float:
        tx1, ty1, tx2, ty2 = [int(v) for v in target_box]
        rx1, ry1, rx2, ry2 = [int(v) for v in region_box]
        inter_x1, inter_y1 = max(tx1, rx1), max(ty1, ry1)
        inter_x2, inter_y2 = min(tx2, rx2), min(ty2, ry2)
        inter = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
        return inter / max(1, (tx2 - tx1) * (ty2 - ty1))

    @staticmethod
    def _relative_region(
        bbox: list[int],
        *,
        y1_ratio: float,
        y2_ratio: float,
        x_pad_ratio: float = 0.0,
    ) -> list[int]:
        x1, y1, x2, y2 = bbox
        width = x2 - x1
        height = y2 - y1
        x_pad = int(width * x_pad_ratio)
        return [
            x1 - x_pad,
            y1 + int(height * y1_ratio),
            x2 + x_pad,
            y1 + int(height * y2_ratio),
        ]
