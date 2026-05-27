from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import time
from typing import Any

import cv2
import requests
from requests import exceptions as request_exceptions

from .hazard_catalog import HAZARD_CATALOG


class DoubaoVisionService:
    def __init__(self) -> None:
        self.api_key = os.getenv("DOUBAO_API_KEY", "").strip()
        self.model = (
            os.getenv("DOUBAO_VLM_MODEL", "").strip()
            or os.getenv("DOUBAO_VLM_ENDPOINT_ID", "").strip()
        )
        self.endpoint = os.getenv(
            "DOUBAO_VLM_ENDPOINT",
            "https://ark.cn-beijing.volces.com/api/v3/responses",
        ).strip()
        self.timeout = max(10.0, float(os.getenv("DOUBAO_VLM_TIMEOUT", "45")))
        self.connect_timeout = max(3.0, float(os.getenv("DOUBAO_VLM_CONNECT_TIMEOUT", "8")))
        self.request_retries = max(0, int(os.getenv("DOUBAO_VLM_RETRIES", "2")))
        self.retry_backoff = max(0.2, float(os.getenv("DOUBAO_VLM_RETRY_BACKOFF", "1.5")))
        self.max_reviews = max(1, int(os.getenv("DOUBAO_VLM_MAX_REVIEWS", "4")))
        self.strict_mode = os.getenv("DOUBAO_VLM_STRICT", "1").strip() != "0"
        self.enabled = bool(self.api_key and self.model) and os.getenv("DOUBAO_VLM_ENABLED", "1").strip() != "0"
        self.sync_review_enabled = self.enabled and os.getenv("DOUBAO_SYNC_REVIEW_ENABLED", "1").strip() != "0"
        self.sync_review_conf_threshold = min(
            0.99,
            max(0.0, float(os.getenv("DOUBAO_SYNC_REVIEW_CONF_THRESHOLD", "0.74"))),
        )

        self.detection_enabled = self.enabled and os.getenv("DOUBAO_DETECTION_ENABLED", "1").strip() != "0"
        self.detection_mode = os.getenv("DOUBAO_DETECTION_MODE", "hybrid").strip().lower() or "hybrid"
        self.max_detection_items = max(1, int(os.getenv("DOUBAO_DETECTION_MAX_ITEMS", "6")))
        self.detection_max_side = max(640, int(os.getenv("DOUBAO_DETECTION_MAX_SIDE", "960")))
        self.review_max_side = max(320, int(os.getenv("DOUBAO_REVIEW_MAX_SIDE", "512")))
        self.jpeg_quality = min(95, max(55, int(os.getenv("DOUBAO_JPEG_QUALITY", "72"))))
        self.realtime_cache_ttl = max(0.0, float(os.getenv("DOUBAO_DETECTION_CACHE_TTL", "1.2")))
        self.review_cache_ttl = max(0.0, float(os.getenv("DOUBAO_REVIEW_CACHE_TTL", "15")))

        self._detection_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._review_cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def get_status(self) -> dict[str, Any]:
        if not self.api_key:
            message = "未配置 DOUBAO_API_KEY，豆包视觉不可用。"
        elif not self.model:
            message = "已读取 DOUBAO_API_KEY，但未配置 DOUBAO_VLM_MODEL。"
        else:
            message = "豆包视觉服务已启用。"
        return {
            "enabled": self.enabled,
            "model": self.model or "未配置",
            "endpoint": self.endpoint,
            "strict_mode": self.strict_mode,
            "max_reviews": self.max_reviews,
            "sync_review_enabled": self.sync_review_enabled,
            "sync_review_conf_threshold": self.sync_review_conf_threshold,
            "detection_enabled": self.detection_enabled,
            "detection_mode": self.detection_mode,
            "detection_max_side": self.detection_max_side,
            "review_max_side": self.review_max_side,
            "cache_ttl": self.realtime_cache_ttl,
            "read_timeout": self.timeout,
            "connect_timeout": self.connect_timeout,
            "retries": self.request_retries,
            "message": message,
        }

    def detect_hazards_from_frame(
        self,
        frame,
        *,
        scene_name: str = "",
    ) -> list[dict[str, Any]]:
        if frame is None or getattr(frame, "size", 0) == 0 or not self.detection_enabled:
            return []

        prepared = self._resize_frame(frame, max_side=self.detection_max_side)
        cache_key = f"detect:{scene_name}:{self._frame_signature(prepared)}"
        cached = self._get_cache(self._detection_cache, cache_key, self.realtime_cache_ttl)
        if cached is not None:
            return self._clone(cached)

        try:
            image_url = self._frame_to_data_url(prepared)
            payload = self._build_detection_payload(image_url=image_url, scene_name=scene_name)
            response = self._post_payload(payload)
            detections = self._parse_detection_response(
                response,
                prepared.shape[1],
                prepared.shape[0],
            )
            detections = self._scale_detections_to_original(
                detections,
                src_width=prepared.shape[1],
                src_height=prepared.shape[0],
                dst_width=frame.shape[1],
                dst_height=frame.shape[0],
            )
            self._set_cache(self._detection_cache, cache_key, detections)
            return self._clone(detections)
        except Exception:
            return []

    def review_detections_from_frame(
        self,
        frame,
        detections: list[dict[str, Any]],
        *,
        scene_name: str = "",
        max_reviews: int | None = None,
    ) -> list[dict[str, Any]]:
        reviewed = self._clone(detections or [])
        if not reviewed:
            return []

        if not self.enabled or not self.sync_review_enabled:
            return [self._decorate_without_review(item) for item in reviewed]

        keep_flags = [True] * len(reviewed)
        for idx, item in enumerate(reviewed):
            reviewed[idx] = self._decorate_without_review(item)

        max_count = self.max_reviews if max_reviews is None else max(0, int(max_reviews))
        if max_count <= 0:
            return reviewed

        candidate_indexes = [
            idx for idx, item in enumerate(reviewed) if self._should_sync_review(item)
        ]
        ranked_indexes = sorted(
            candidate_indexes,
            key=lambda idx: self._sync_review_rank(reviewed[idx]),
            reverse=True,
        )[:max_count]

        for idx in ranked_indexes:
            item = reviewed[idx]
            bbox = self._sanitize_bbox(item.get("bbox"), frame.shape[1], frame.shape[0])
            if not bbox:
                continue

            crop = self._crop_from_frame(frame, bbox)
            if crop is None:
                continue

            review = self.review_crop(
                crop,
                risk_type=str(item.get("type") or item.get("risk_type") or "未知隐患"),
                risk_level=str(item.get("risk_level") or "中"),
                scene_name=scene_name,
            )
            reviewed[idx]["risk_type"] = reviewed[idx].get("type") or reviewed[idx].get("risk_type")
            reviewed[idx]["vlm_confirmed"] = review.get("confirmed")
            reviewed[idx]["vlm_explanation"] = review.get("explanation", "")
            reviewed[idx]["vlm_review_source"] = review.get("review_source", "doubao")
            if self.strict_mode and review.get("confirmed") is False and str(item.get("risk_level") or "") != "高":
                keep_flags[idx] = False

        return [item for idx, item in enumerate(reviewed) if keep_flags[idx]]

    def _should_sync_review(self, item: dict[str, Any]) -> bool:
        risk_level = str(item.get("risk_level") or "")
        confidence = float(item.get("confidence") or 0.0)
        if risk_level == "高":
            return True
        return confidence < self.sync_review_conf_threshold

    @staticmethod
    def _sync_review_rank(item: dict[str, Any]) -> tuple[int, float]:
        risk_level = str(item.get("risk_level") or "")
        confidence = float(item.get("confidence") or 0.0)
        return (1 if risk_level == "高" else 0, round(1.0 - confidence, 4))

    def review_crop(
        self,
        crop,
        *,
        risk_type: str,
        risk_level: str,
        scene_name: str = "",
    ) -> dict[str, Any]:
        if crop is None or getattr(crop, "size", 0) == 0:
            return {
                "confirmed": None,
                "explanation": "裁剪区域为空，无法复核。",
                "review_source": "empty",
            }
        if not self.enabled:
            return {
                "confirmed": None,
                "explanation": "豆包视觉复核未启用，已保留原始识别结果。",
                "review_source": "disabled",
            }

        prepared = self._resize_frame(crop, max_side=self.review_max_side)
        cache_key = f"review:{risk_type}:{risk_level}:{scene_name}:{self._frame_signature(prepared)}"
        cached = self._get_cache(self._review_cache, cache_key, self.review_cache_ttl)
        if cached is not None:
            return self._clone(cached)

        try:
            image_url = self._frame_to_data_url(prepared)
            payload = self._build_review_payload(
                image_url=image_url,
                risk_type=risk_type,
                risk_level=risk_level,
                scene_name=scene_name,
            )
            response = self._post_payload(payload)
            parsed = self._parse_review_response(response)
            parsed["review_source"] = "doubao"
            self._set_cache(self._review_cache, cache_key, parsed)
            return self._clone(parsed)
        except Exception as exc:
            return self._build_review_fallback(exc)

    def _build_review_payload(
        self,
        *,
        image_url: str,
        risk_type: str,
        risk_level: str,
        scene_name: str,
    ) -> dict[str, Any]:
        prompt = (
            "你是安全巡检复核专家。"
            f" 当前候选隐患类型：{risk_type}。"
            f" 当前候选风险等级：{risk_level}。"
            f" 场景位置：{scene_name or '未标注'}。"
            " 请判断图片中是否确实存在该安全隐患，并给出一句简洁解释。"
            ' 仅输出 JSON，例如：{"confirmed": true, "explanation": "液体靠近插线板，存在短路风险"}。'
        )
        return self._build_payload(image_url=image_url, prompt=prompt)

    def _build_detection_payload(self, *, image_url: str, scene_name: str) -> dict[str, Any]:
        candidates = "\n".join(
            f"- {hazard_name}: {str(meta.get('description') or '').strip()}"
            for hazard_name, meta in HAZARD_CATALOG.items()
        )
        prompt = (
            "你是 RiskFlow 的安全巡检识别模型。"
            " 请直接分析整张图片并识别现场安全隐患，只能从候选隐患列表中选择 hazard_type。"
            ' 仅输出 JSON，格式为：{"hazards":[{"hazard_type":"候选隐患类型","confidence":0.91,"bbox_1000":[x1,y1,x2,y2],"description":"简短描述","location":"区域描述"}]}。'
            ' 如果没有识别到明确隐患，请输出 {"hazards":[]}。'
            " bbox_1000 使用整张图片的 0-1000 归一化坐标。"
            f" 最多返回 {self.max_detection_items} 项。\n\n"
            f"场景：{scene_name or '未标注场景'}\n"
            "候选隐患列表：\n"
            f"{candidates}"
        )
        return self._build_payload(image_url=image_url, prompt=prompt)

    def _build_payload(self, *, image_url: str, prompt: str) -> dict[str, Any]:
        if self.endpoint.endswith("/responses"):
            return {
                "model": self.model,
                "input": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "input_image", "image_url": image_url},
                            {"type": "input_text", "text": prompt},
                        ],
                    }
                ],
                "temperature": 0.1,
            }

        return {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": image_url}},
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
            "temperature": 0.1,
        }

    def _post_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        last_error: Exception | None = None

        for attempt in range(self.request_retries + 1):
            try:
                response = requests.post(
                    self.endpoint,
                    headers=headers,
                    json=payload,
                    timeout=(self.connect_timeout, self.timeout),
                )
                if response.status_code in {429, 500, 502, 503, 504} and attempt < self.request_retries:
                    time.sleep(self.retry_backoff * (attempt + 1))
                    continue
                response.raise_for_status()
                return response.json()
            except request_exceptions.Timeout as exc:
                last_error = exc
                if attempt >= self.request_retries:
                    raise TimeoutError(
                        f"豆包视觉复核超时（{self.timeout:.0f}s），已自动重试 {attempt} 次仍未返回。"
                    ) from exc
                time.sleep(self.retry_backoff * (attempt + 1))
            except request_exceptions.ConnectionError as exc:
                last_error = exc
                if attempt >= self.request_retries:
                    raise ConnectionError("豆包视觉服务连接失败，请检查网络或方舟服务可用性。") from exc
                time.sleep(self.retry_backoff * (attempt + 1))
            except request_exceptions.HTTPError as exc:
                last_error = exc
                status_code = exc.response.status_code if exc.response is not None else 0
                if status_code in {429, 500, 502, 503, 504} and attempt < self.request_retries:
                    time.sleep(self.retry_backoff * (attempt + 1))
                    continue
                raise RuntimeError(self._format_http_error(status_code)) from exc

        if last_error is not None:
            raise last_error
        raise RuntimeError("豆包视觉服务调用失败。")

    @staticmethod
    def _format_http_error(status_code: int) -> str:
        if status_code == 401:
            return "豆包视觉鉴权失败，请检查 DOUBAO_API_KEY 是否有效。"
        if status_code == 403:
            return "豆包视觉无权限访问当前模型或接口，请检查模型配置和账号权限。"
        if status_code == 404:
            return "豆包视觉接口地址或模型配置无效，请检查 DOUBAO_VLM_ENDPOINT / DOUBAO_VLM_MODEL。"
        if status_code == 429:
            return "豆包视觉请求过于频繁，重试后仍被限流。"
        if status_code >= 500:
            return f"豆包视觉服务端异常（HTTP {status_code}）。"
        return f"豆包视觉调用失败（HTTP {status_code}）。"

    def _build_review_fallback(self, exc: Exception) -> dict[str, Any]:
        message = str(exc).strip()
        lowered = message.lower()
        review_source = "fallback"
        if "超时" in message or "timed out" in lowered or isinstance(exc, TimeoutError):
            review_source = "timeout"
            explanation = f"豆包视觉复核超时，已保留原始识别结果，可稍后重试。原因：{message}"
        elif "鉴权" in message or "401" in lowered or "403" in lowered:
            review_source = "auth_error"
            explanation = f"豆包视觉复核未通过鉴权，已保留原始识别结果。原因：{message}"
        elif "连接失败" in message or "connection" in lowered:
            review_source = "network_error"
            explanation = f"豆包视觉复核网络不可达，已保留原始识别结果。原因：{message}"
        else:
            explanation = f"豆包视觉复核暂不可用，已保留原始识别结果。原因：{message}"
        return {
            "confirmed": None,
            "explanation": explanation,
            "review_source": review_source,
        }

    def _parse_review_response(self, response_json: dict[str, Any]) -> dict[str, Any]:
        content = self._extract_text(response_json).strip()
        if not content:
            return {"confirmed": None, "explanation": "豆包未返回有效内容。"}

        try:
            return self._normalize_review_payload(json.loads(content))
        except Exception:
            start = content.find("{")
            end = content.rfind("}")
            if start >= 0 and end > start:
                try:
                    return self._normalize_review_payload(json.loads(content[start : end + 1]))
                except Exception:
                    pass

        lowered = content.lower()
        confirmed = None
        if "true" in lowered or "存在" in content or "隐患" in content:
            confirmed = True
        if "false" in lowered or "不存在安全隐患" in content:
            confirmed = False
        return {"confirmed": confirmed, "explanation": content}

    def _parse_detection_response(
        self,
        response_json: dict[str, Any],
        width: int,
        height: int,
    ) -> list[dict[str, Any]]:
        content = self._extract_text(response_json).strip()
        if not content:
            return []

        parsed: dict[str, Any] | list[Any] | None = None
        try:
            parsed = json.loads(content)
        except Exception:
            start = content.find("{")
            end = content.rfind("}")
            if start >= 0 and end > start:
                try:
                    parsed = json.loads(content[start : end + 1])
                except Exception:
                    parsed = None
            if parsed is None:
                start = content.find("[")
                end = content.rfind("]")
                if start >= 0 and end > start:
                    try:
                        parsed = json.loads(content[start : end + 1])
                    except Exception:
                        parsed = None

        if isinstance(parsed, list):
            hazards = parsed
        elif isinstance(parsed, dict):
            hazards = parsed.get("hazards") or []
        else:
            hazards = []

        normalized: list[dict[str, Any]] = []
        for item in hazards:
            if not isinstance(item, dict):
                continue
            hazard_type = str(item.get("hazard_type") or item.get("type") or "").strip()
            if hazard_type not in HAZARD_CATALOG:
                continue

            bbox = self._normalized_bbox_to_pixels(
                item.get("bbox_1000") or item.get("bbox") or [],
                width,
                height,
            )
            try:
                confidence = float(item.get("confidence") or 0.0)
            except Exception:
                confidence = 0.0
            confidence = round(min(0.99, max(0.35, confidence if confidence > 0 else 0.72)), 2)

            meta = HAZARD_CATALOG[hazard_type]
            description = str(item.get("description") or meta.get("description") or "").strip()
            normalized.append(
                {
                    "type": hazard_type,
                    "risk_level": meta.get("risk_level") or "中",
                    "confidence": confidence,
                    "bbox": bbox,
                    "description": description,
                    "location": str(item.get("location") or meta.get("default_location") or "未知区域").strip(),
                    "validator": "豆包整图直检",
                    "evidence": f"doubao-vlm direct detection, conf={confidence:.2f}",
                    "detection_source": "Doubao-VLM",
                    "vlm_confirmed": True,
                    "vlm_explanation": description or f"豆包已直接识别到“{hazard_type}”。",
                }
            )

        return normalized[: self.max_detection_items]

    @staticmethod
    def _extract_text(response_json: dict[str, Any]) -> str:
        output_text = response_json.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text.strip()

        output = response_json.get("output") or []
        for item in output:
            if not isinstance(item, dict):
                continue
            content_list = item.get("content") or []
            for content in content_list:
                if not isinstance(content, dict):
                    continue
                text = content.get("text") or content.get("output_text")
                if isinstance(text, str) and text.strip():
                    return text.strip()

        choices = response_json.get("choices") or []
        if choices:
            message = choices[0].get("message", {}) or {}
            raw_content = message.get("content") or ""
            if isinstance(raw_content, list):
                texts = []
                for part in raw_content:
                    if not isinstance(part, dict):
                        continue
                    text = part.get("text")
                    if isinstance(text, str) and text.strip():
                        texts.append(text.strip())
                return "\n".join(texts).strip()
            return str(raw_content).strip()

        return ""

    @staticmethod
    def _decorate_without_review(item: dict[str, Any]) -> dict[str, Any]:
        decorated = dict(item)
        decorated.setdefault("risk_type", decorated.get("type") or decorated.get("risk_type"))
        decorated.setdefault("vlm_confirmed", None)
        decorated.setdefault("vlm_explanation", "")
        decorated.setdefault("vlm_review_source", "pending")
        return decorated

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

    @classmethod
    def _normalized_bbox_to_pixels(cls, raw_bbox: Any, width: int, height: int) -> list[int]:
        if not isinstance(raw_bbox, (list, tuple)) or len(raw_bbox) != 4:
            return []
        x1, y1, x2, y2 = [float(v) for v in raw_bbox]
        if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 1.0:
            return cls._sanitize_bbox([x1 * width, y1 * height, x2 * width, y2 * height], width, height)
        if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 1000.0:
            return cls._sanitize_bbox(
                [
                    x1 / 1000.0 * width,
                    y1 / 1000.0 * height,
                    x2 / 1000.0 * width,
                    y2 / 1000.0 * height,
                ],
                width,
                height,
            )
        return cls._sanitize_bbox([x1, y1, x2, y2], width, height)

    @classmethod
    def _scale_detections_to_original(
        cls,
        detections: list[dict[str, Any]],
        *,
        src_width: int,
        src_height: int,
        dst_width: int,
        dst_height: int,
    ) -> list[dict[str, Any]]:
        if src_width <= 0 or src_height <= 0 or dst_width <= 0 or dst_height <= 0:
            return detections
        if src_width == dst_width and src_height == dst_height:
            return detections

        scale_x = dst_width / src_width
        scale_y = dst_height / src_height
        scaled: list[dict[str, Any]] = []
        for item in detections:
            current = dict(item)
            bbox = current.get("bbox") or []
            if isinstance(bbox, list) and len(bbox) == 4:
                current["bbox"] = cls._sanitize_bbox(
                    [
                        bbox[0] * scale_x,
                        bbox[1] * scale_y,
                        bbox[2] * scale_x,
                        bbox[3] * scale_y,
                    ],
                    dst_width,
                    dst_height,
                )
            scaled.append(current)
        return scaled

    @staticmethod
    def _crop_from_frame(frame, bbox: list[int]):
        x1, y1, x2, y2 = bbox
        crop = frame[y1:y2, x1:x2]
        if crop is None or crop.size == 0:
            return None
        return crop

    def _frame_to_data_url(self, frame) -> str:
        ok, encoded = cv2.imencode(
            ".jpg",
            frame,
            [int(cv2.IMWRITE_JPEG_QUALITY), int(self.jpeg_quality)],
        )
        if not ok:
            raise ValueError("图像编码失败")
        image_b64 = base64.b64encode(encoded.tobytes()).decode("utf-8")
        return f"data:image/jpeg;base64,{image_b64}"

    @staticmethod
    def _resize_frame(frame, *, max_side: int):
        height, width = frame.shape[:2]
        longest = max(height, width)
        if longest <= max_side:
            return frame
        scale = max_side / float(longest)
        resized = cv2.resize(
            frame,
            (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
            interpolation=cv2.INTER_AREA,
        )
        return resized

    @staticmethod
    def _normalize_review_payload(payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "confirmed": payload.get("confirmed"),
            "explanation": str(payload.get("explanation") or "").strip(),
        }

    @staticmethod
    def _clone(value):
        return copy.deepcopy(value)

    def _frame_signature(self, frame) -> str:
        thumb = cv2.resize(frame, (96, 96), interpolation=cv2.INTER_AREA)
        ok, encoded = cv2.imencode(
            ".jpg",
            thumb,
            [int(cv2.IMWRITE_JPEG_QUALITY), 55],
        )
        if not ok:
            raise ValueError("图像签名生成失败")
        return hashlib.sha1(encoded.tobytes()).hexdigest()

    @staticmethod
    def _get_cache(cache: dict[str, tuple[float, Any]], key: str, ttl: float):
        if ttl <= 0:
            return None
        item = cache.get(key)
        if not item:
            return None
        cached_at, value = item
        if time.time() - cached_at > ttl:
            cache.pop(key, None)
            return None
        return value

    @staticmethod
    def _set_cache(cache: dict[str, tuple[float, Any]], key: str, value: Any) -> None:
        now = time.time()
        cache[key] = (now, copy.deepcopy(value))
        if len(cache) > 128:
            expired = sorted(cache.items(), key=lambda item: item[1][0])[:32]
            for stale_key, _ in expired:
                cache.pop(stale_key, None)
