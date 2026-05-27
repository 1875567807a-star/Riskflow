from __future__ import annotations

import copy
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any


class RealtimeHazardAgent:
    def __init__(self, doubao_service) -> None:
        self.doubao_service = doubao_service
        self.track_ttl = max(6.0, float(os.getenv("REALTIME_TRACK_TTL", "12")))
        self.match_iou_threshold = min(0.9, max(0.1, float(os.getenv("REALTIME_TRACK_IOU", "0.35"))))
        self.review_cooldown = max(1.0, float(os.getenv("REALTIME_REVIEW_COOLDOWN", "6")))
        self.review_retry_hits = max(2, int(os.getenv("REALTIME_REVIEW_RETRY_HITS", "3")))
        self.review_min_hits = max(1, int(os.getenv("REALTIME_REVIEW_MIN_HITS", "2")))
        self.low_confidence_threshold = min(0.95, max(0.2, float(os.getenv("REALTIME_LOW_CONF_THRESHOLD", "0.58"))))
        self.max_reviews_per_cycle = max(1, int(os.getenv("REALTIME_MAX_REVIEWS_PER_CYCLE", "2")))
        self.executor = ThreadPoolExecutor(max_workers=max(1, int(os.getenv("REALTIME_REVIEW_WORKERS", "2"))))
        self._lock = threading.Lock()
        self._sessions: dict[str, dict[str, Any]] = {}

    def process_frame(
        self,
        frame,
        detections: list[dict[str, Any]],
        *,
        session_key: str,
        scene_name: str,
        location: str,
    ) -> dict[str, Any]:
        now = time.time()
        scheduled_reviews: list[dict[str, Any]] = []

        with self._lock:
            session = self._sessions.setdefault(session_key, {"next_track_id": 1, "tracks": {}})
            self._cleanup_session(session, now)
            matched_track_ids: set[int] = set()
            visible: list[dict[str, Any]] = []

            ranked_detections = sorted(
                [dict(item) for item in detections or []],
                key=lambda item: float(item.get("confidence") or 0.0),
                reverse=True,
            )

            for det in ranked_detections:
                track = self._match_track(session["tracks"], det, matched_track_ids)
                if track is None:
                    track = self._create_track(session, det, now)
                else:
                    self._update_track(track, det, now)

                matched_track_ids.add(int(track["track_id"]))
                merged = self._build_detection_payload(track, det, scene_name=scene_name, location=location)
                track["last_payload"] = copy.deepcopy(merged)

                if self._should_schedule_review(track, merged, now) and len(scheduled_reviews) < self.max_reviews_per_cycle:
                    track["review_pending"] = True
                    track["review_submitted_at"] = now
                    scheduled_reviews.append(
                        {
                            "session_key": session_key,
                            "track_id": int(track["track_id"]),
                            "bbox": list(merged.get("bbox") or []),
                            "risk_type": str(merged.get("type") or merged.get("hazard_type") or "未知隐患"),
                            "risk_level": str(merged.get("risk_level") or "中"),
                            "scene_name": scene_name,
                        }
                    )

                if self._should_display(track, merged):
                    visible.append(merged)

            for track_id, track in session["tracks"].items():
                if track_id in matched_track_ids:
                    continue
                if now - float(track.get("last_seen_at") or now) > 1.0:
                    continue
                payload = dict(track.get("last_payload") or {})
                if payload and self._should_display(track, payload):
                    visible.append(payload)

            pending_reviews = sum(
                1
                for item in session["tracks"].values()
                if item.get("review_pending") and now - float(item.get("last_seen_at") or now) <= self.track_ttl
            )

        for payload in scheduled_reviews:
            self._submit_review(frame, **payload)

        committed = [item for item in visible if self._is_committed(item)]
        return {
            "hazards": visible,
            "committed_hazards": committed,
            "pending_reviews": pending_reviews + len(scheduled_reviews),
        }

    def get_session_snapshot(self, session_key: str) -> dict[str, Any]:
        now = time.time()
        with self._lock:
            session = self._sessions.get(session_key)
            if not session:
                return {"pending_reviews": 0, "hazards": []}
            self._cleanup_session(session, now)
            hazards = []
            for track in session["tracks"].values():
                payload = dict(track.get("last_payload") or {})
                if payload and self._should_display(track, payload):
                    hazards.append(payload)
            pending_reviews = sum(1 for item in session["tracks"].values() if item.get("review_pending"))
            return {"pending_reviews": pending_reviews, "hazards": hazards}

    def _cleanup_session(self, session: dict[str, Any], now: float) -> None:
        stale_track_ids = [
            track_id
            for track_id, track in session["tracks"].items()
            if now - float(track.get("last_seen_at") or now) > self.track_ttl
        ]
        for track_id in stale_track_ids:
            session["tracks"].pop(track_id, None)

    def _match_track(
        self,
        tracks: dict[int, dict[str, Any]],
        detection: dict[str, Any],
        matched_track_ids: set[int],
    ) -> dict[str, Any] | None:
        hazard_type = str(detection.get("type") or detection.get("hazard_type") or "").strip()
        bbox = detection.get("bbox") or []
        if not hazard_type or not isinstance(bbox, list) or len(bbox) != 4:
            return None

        best_track = None
        best_score = 0.0
        for track_id, track in tracks.items():
            if track_id in matched_track_ids:
                continue
            if str(track.get("hazard_type") or "") != hazard_type:
                continue
            score = self._iou(track.get("bbox") or [], bbox)
            if score >= self.match_iou_threshold and score > best_score:
                best_track = track
                best_score = score
        return best_track

    def _create_track(self, session: dict[str, Any], detection: dict[str, Any], now: float) -> dict[str, Any]:
        track_id = int(session["next_track_id"])
        session["next_track_id"] += 1
        track = {
            "track_id": track_id,
            "hazard_type": str(detection.get("type") or detection.get("hazard_type") or ""),
            "bbox": list(detection.get("bbox") or []),
            "confidence": float(detection.get("confidence") or 0.0),
            "risk_level": str(detection.get("risk_level") or "中"),
            "first_seen_at": now,
            "last_seen_at": now,
            "stable_hits": 1,
            "review_pending": False,
            "review_submitted_at": 0.0,
            "last_reviewed_at": 0.0,
            "hits_since_review": 1,
            "vlm_confirmed": None,
            "vlm_explanation": "",
            "review_source": "",
            "last_payload": {},
        }
        session["tracks"][track_id] = track
        return track

    def _update_track(self, track: dict[str, Any], detection: dict[str, Any], now: float) -> None:
        current_conf = float(detection.get("confidence") or 0.0)
        track["bbox"] = list(detection.get("bbox") or [])
        track["confidence"] = round(max(float(track.get("confidence") or 0.0), current_conf), 2)
        track["risk_level"] = str(detection.get("risk_level") or track.get("risk_level") or "中")
        track["last_seen_at"] = now
        track["stable_hits"] = int(track.get("stable_hits") or 0) + 1
        track["hits_since_review"] = int(track.get("hits_since_review") or 0) + 1

    def _build_detection_payload(
        self,
        track: dict[str, Any],
        detection: dict[str, Any],
        *,
        scene_name: str,
        location: str,
    ) -> dict[str, Any]:
        payload = dict(detection)
        payload["track_id"] = int(track["track_id"])
        payload["stable_hits"] = int(track.get("stable_hits") or 1)
        payload["scene_description"] = payload.get("scene_description") or scene_name or "现场区域"
        payload["location"] = payload.get("location") or location or "未知区域"
        payload["review_pending"] = bool(track.get("review_pending"))
        payload["vlm_confirmed"] = track.get("vlm_confirmed")
        if track.get("vlm_explanation"):
            payload["vlm_explanation"] = str(track.get("vlm_explanation") or "")

        if track.get("vlm_confirmed") is True:
            payload["validator"] = "YOLO快速检测 + 豆包复核已确认"
        elif track.get("vlm_confirmed") is False:
            payload["validator"] = "YOLO快速检测，豆包判为疑似误报"
        elif track.get("review_pending"):
            payload["validator"] = "YOLO快速检测，豆包复核中"
        else:
            payload["validator"] = "YOLO快速检测"
        return payload

    def _should_schedule_review(self, track: dict[str, Any], detection: dict[str, Any], now: float) -> bool:
        if not self.doubao_service.enabled:
            return False
        if bool(track.get("review_pending")):
            return False
        if now - float(track.get("last_reviewed_at") or 0.0) < self.review_cooldown:
            return False

        stable_hits = int(track.get("stable_hits") or 0)
        hits_since_review = int(track.get("hits_since_review") or 0)
        confidence = float(detection.get("confidence") or 0.0)
        risk_level = str(detection.get("risk_level") or "")
        confirmed = track.get("vlm_confirmed")

        if confirmed is None:
            if risk_level == "高":
                return True
            if stable_hits >= self.review_min_hits:
                return True
            return confidence <= self.low_confidence_threshold

        if confirmed is False:
            return hits_since_review >= self.review_retry_hits

        return False

    def _should_display(self, track: dict[str, Any], detection: dict[str, Any]) -> bool:
        if track.get("vlm_confirmed") is False and str(detection.get("risk_level") or "") != "高":
            return False
        return True

    def _is_committed(self, detection: dict[str, Any]) -> bool:
        if detection.get("vlm_confirmed") is False:
            return False
        stable_hits = int(detection.get("stable_hits") or 0)
        risk_level = str(detection.get("risk_level") or "")
        confidence = float(detection.get("confidence") or 0.0)
        if detection.get("vlm_confirmed") is True:
            return True
        if risk_level == "高" and stable_hits >= 2:
            return True
        if confidence >= 0.78 and stable_hits >= 2:
            return True
        if stable_hits >= 3 and not detection.get("review_pending"):
            return True
        return False

    def _submit_review(
        self,
        frame,
        *,
        session_key: str,
        track_id: int,
        bbox: list[int],
        risk_type: str,
        risk_level: str,
        scene_name: str,
    ) -> None:
        if frame is None or getattr(frame, "size", 0) == 0 or len(bbox) != 4:
            return
        x1, y1, x2, y2 = [int(v) for v in bbox]
        crop = frame[y1:y2, x1:x2]
        if crop is None or getattr(crop, "size", 0) == 0:
            return
        self.executor.submit(
            self._run_review_task,
            session_key,
            int(track_id),
            crop.copy(),
            risk_type,
            risk_level,
            scene_name,
        )

    def _run_review_task(
        self,
        session_key: str,
        track_id: int,
        crop,
        risk_type: str,
        risk_level: str,
        scene_name: str,
    ) -> None:
        try:
            result = self.doubao_service.review_crop(
                crop,
                risk_type=risk_type,
                risk_level=risk_level,
                scene_name=scene_name,
            )
        except Exception as exc:
            result = {
                "confirmed": None,
                "explanation": f"豆包复核任务失败：{exc}",
                "review_source": "error",
            }

        now = time.time()
        with self._lock:
            session = self._sessions.get(session_key)
            if not session:
                return
            track = session["tracks"].get(int(track_id))
            if not track:
                return

            track["review_pending"] = False
            track["review_submitted_at"] = 0.0
            track["last_reviewed_at"] = now
            track["hits_since_review"] = 0
            track["vlm_confirmed"] = result.get("confirmed")
            track["vlm_explanation"] = str(result.get("explanation") or "").strip()
            track["review_source"] = str(result.get("review_source") or "doubao")

            if track.get("last_payload"):
                payload = dict(track["last_payload"])
                payload["review_pending"] = False
                payload["vlm_confirmed"] = track.get("vlm_confirmed")
                payload["vlm_explanation"] = track.get("vlm_explanation") or payload.get("vlm_explanation") or ""
                if track.get("vlm_confirmed") is True:
                    payload["validator"] = "YOLO快速检测 + 豆包复核已确认"
                elif track.get("vlm_confirmed") is False:
                    payload["validator"] = "YOLO快速检测，豆包判为疑似误报"
                else:
                    payload["validator"] = "YOLO快速检测"
                track["last_payload"] = payload

    @staticmethod
    def _iou(box_a: list[int], box_b: list[int]) -> float:
        if len(box_a) != 4 or len(box_b) != 4:
            return 0.0
        ax1, ay1, ax2, ay2 = box_a
        bx1, by1, bx2, by2 = box_b
        inter_x1, inter_y1 = max(ax1, bx1), max(ay1, by1)
        inter_x2, inter_y2 = min(ax2, bx2), min(ay2, by2)
        inter = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
        union = max(1, (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - inter)
        return inter / union
