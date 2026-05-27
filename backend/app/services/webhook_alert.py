from __future__ import annotations

import hashlib
import os
from datetime import datetime, timedelta
from typing import Any

import requests


class WebhookAlertService:
    def __init__(self) -> None:
        self.enabled = os.getenv("WEBHOOK_ALERT_ENABLED", "1").strip() != "0"
        self.wecom_url = os.getenv("WECOM_WEBHOOK_URL", "").strip()
        self.dingtalk_url = os.getenv("DINGTALK_WEBHOOK_URL", "").strip()
        self.feishu_url = os.getenv("FEISHU_WEBHOOK_URL", "").strip()
        self.public_base_url = os.getenv("PUBLIC_BASE_URL", "").strip().rstrip("/")
        self.frontend_base_url = os.getenv("PUBLIC_FRONTEND_URL", "").strip().rstrip("/")
        self.timeout = float(os.getenv("WEBHOOK_ALERT_TIMEOUT", "6"))
        self.dedup_seconds = max(10, int(os.getenv("WEBHOOK_ALERT_DEDUP_SECONDS", "60")))
        self.report_enabled = os.getenv("WEBHOOK_REPORT_ENABLED", "1").strip() != "0"
        self.work_order_enabled = os.getenv("WEBHOOK_WORK_ORDER_ENABLED", "1").strip() != "0"
        self._dedup_cache: dict[str, datetime] = {}

    def get_status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "report_enabled": self.report_enabled,
            "work_order_enabled": self.work_order_enabled,
            "targets": {
                "wecom": bool(self.wecom_url),
                "dingtalk": bool(self.dingtalk_url),
                "feishu": bool(self.feishu_url),
            },
            "dedup_seconds": self.dedup_seconds,
        }

    def send_high_risk_alerts(
        self,
        detections: list[dict[str, Any]],
        *,
        image_path: str = "",
        camera: str = "实验室A",
    ) -> list[dict[str, Any]]:
        if not self.enabled:
            return []

        results: list[dict[str, Any]] = []
        for item in detections or []:
            if str(item.get("risk_level")) != "高":
                continue
            dedup_key = self._build_dedup_key(item, camera=camera)
            if self._is_duplicate(dedup_key):
                continue
            payload = self._build_alert_data(item, image_path=image_path, camera=camera)
            results.extend(self._dispatch(payload))
            self._dedup_cache[dedup_key] = datetime.utcnow()
        return results

    def send_report_created(
        self,
        *,
        report: dict[str, Any],
        inspection: dict[str, Any],
    ) -> list[dict[str, Any]]:
        if not self.enabled or not self.report_enabled:
            return []
        return self._dispatch(self._build_report_data(report=report, inspection=inspection))

    def send_work_order_update(
        self,
        *,
        work_order: dict[str, Any],
        action: str,
        review: dict[str, Any] | None = None,
        comparison: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if not self.enabled or not self.work_order_enabled:
            return []
        return self._dispatch(
            self._build_work_order_data(
                work_order=work_order,
                action=action,
                review=review,
                comparison=comparison,
            )
        )

    def _dispatch(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for platform, url in (
            ("企业微信", self.wecom_url),
            ("钉钉", self.dingtalk_url),
            ("飞书", self.feishu_url),
        ):
            if not url:
                continue
            try:
                response = requests.post(
                    url,
                    json=self._build_platform_body(platform, payload),
                    timeout=self.timeout,
                )
                results.append(
                    {
                        "platform": platform,
                        "ok": response.ok,
                        "status_code": response.status_code,
                    }
                )
            except Exception as exc:
                results.append({"platform": platform, "ok": False, "status_code": 0, "error": str(exc)})
        return results

    def _build_platform_body(self, platform: str, payload: dict[str, Any]) -> dict[str, Any]:
        content = self._format_message(payload)
        if platform == "飞书":
            return {"msg_type": "text", "content": {"text": content}}
        return {"msgtype": "markdown", "markdown": {"content": content}}

    def _format_message(self, payload: dict[str, Any]) -> str:
        kind = str(payload.get("kind") or "high_risk")
        if kind == "report":
            hazards = payload.get("top_hazards") or []
            hazard_lines = "\n".join(f"- {item}" for item in hazards) if hazards else "- 暂无隐患"
            return (
                "[RiskFlow巡检报告]\n\n"
                f"报告编号：#{payload['report_id']}\n"
                f"巡检编号：#{payload['inspection_id']}\n"
                f"巡检类型：{payload['media_type']}\n"
                f"安全评分：{payload['safety_score']} / {payload['score_level']}\n"
                f"最高风险分：{payload['highest_risk_score']}\n"
                f"隐患统计：高 {payload['high_count']}，中 {payload['medium_count']}，低 {payload['low_count']}\n"
                f"整改闭环：已整改 {payload['fixed_count']}，待处理 {payload['unfixed_count']}\n"
                f"生成时间：{payload['time']}\n"
                f"PDF报告：{payload['pdf_url'] or '未生成公开链接'}\n"
                f"报告接口：{payload['report_url'] or '未生成公开链接'}\n\n"
                f"重点隐患：\n{hazard_lines}"
            )
        if kind == "work_order":
            review_line = ""
            if payload.get("review_result"):
                review_line = (
                    f"\n复核结果：{payload['review_result']}\n"
                    f"复核说明：{payload['review_reason'] or '暂无'}"
                )
            compare_line = ""
            if payload.get("comparison_label"):
                compare_line = (
                    f"\n对比结论：{payload['comparison_label']}\n"
                    f"风险变化：整改前 {payload['before_risk_score']}，整改后 {payload['after_risk_score']}，"
                    f"下降 {payload['risk_delta']}"
                )
            return (
                "[RiskFlow整改工单]\n\n"
                f"动作：{payload['action']}\n"
                f"工单编号：#{payload['work_order_id']}\n"
                f"当前状态：{payload['status']}\n"
                f"隐患类型：{payload['hazard_type']}\n"
                f"风险等级：{payload['risk_level']}，风险分：{payload['risk_score']}\n"
                f"位置：{payload['location']}\n"
                f"治理优先级：{payload['governance_priority']}\n"
                f"建议措施：{payload['suggestion'] or '暂无'}\n"
                f"更新时间：{payload['time']}"
                f"{review_line}"
                f"{compare_line}"
            )
        return (
            "[RiskFlow高风险告警]\n\n"
            f"类型：{payload['risk']}\n"
            f"等级：{payload['risk_level']}\n"
            f"时间：{payload['time']}\n"
            f"地点：{payload['camera']}\n"
            f"AI复核：{payload['vlm_explanation'] or '暂无'}\n"
            f"截图：{payload['image'] or '未生成'}"
        )

    def _build_alert_data(self, item: dict[str, Any], *, image_path: str, camera: str) -> dict[str, Any]:
        return {
            "kind": "high_risk",
            "title": "RiskFlow安全警报",
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "camera": camera or str(item.get("location") or "未标注区域"),
            "risk": str(item.get("risk_type") or item.get("type") or "未知隐患"),
            "risk_level": str(item.get("risk_level") or "高"),
            "image": self._absolute_backend_url(image_path),
            "vlm_explanation": str(item.get("vlm_explanation") or ""),
        }

    def _build_report_data(self, *, report: dict[str, Any], inspection: dict[str, Any]) -> dict[str, Any]:
        hazards = list(inspection.get("hazards") or [])
        high_count = sum(1 for item in hazards if str(item.get("risk_level")) == "高")
        medium_count = sum(1 for item in hazards if str(item.get("risk_level")) == "中")
        low_count = sum(1 for item in hazards if str(item.get("risk_level")) == "低")
        top_hazards = []
        for item in sorted(
            hazards,
            key=lambda value: (
                int(value.get("risk_score") or 0),
                {"高": 3, "中": 2, "低": 1}.get(str(value.get("risk_level")), 0),
            ),
            reverse=True,
        )[:5]:
            top_hazards.append(
                f"{item.get('type') or '未知隐患'}，{item.get('risk_level') or '中'}风险，"
                f"风险分 {item.get('risk_score') or '-'}，工单 {item.get('work_order_status') or '待处理'}"
            )

        report_id = report.get("id")
        return {
            "kind": "report",
            "title": "RiskFlow巡检报告",
            "time": self._format_time(report.get("created_at")),
            "report_id": report_id,
            "inspection_id": inspection.get("inspection_id") or report.get("inspection_id"),
            "media_type": inspection.get("media_type") or "-",
            "safety_score": inspection.get("safety_score") or "-",
            "score_level": inspection.get("score_level") or "-",
            "highest_risk_score": inspection.get("highest_risk_score") or 0,
            "high_count": high_count,
            "medium_count": medium_count,
            "low_count": low_count,
            "fixed_count": inspection.get("fixed_count") or 0,
            "unfixed_count": inspection.get("unfixed_count") or 0,
            "top_hazards": top_hazards,
            "pdf_url": self._absolute_backend_url(report.get("pdf_path") or ""),
            "report_url": self._absolute_backend_url(f"/api/reports/{report_id}") if report_id else "",
        }

    def _build_work_order_data(
        self,
        *,
        work_order: dict[str, Any],
        action: str,
        review: dict[str, Any] | None,
        comparison: dict[str, Any] | None,
    ) -> dict[str, Any]:
        comparison = comparison or {}
        review = review or {}
        return {
            "kind": "work_order",
            "title": "RiskFlow整改工单",
            "time": self._format_time(work_order.get("updated_at") or work_order.get("created_at")),
            "action": action,
            "work_order_id": work_order.get("id"),
            "status": work_order.get("status") or "-",
            "hazard_type": work_order.get("hazard_type") or "-",
            "risk_level": work_order.get("risk_level") or "-",
            "risk_score": work_order.get("risk_score") or "-",
            "location": work_order.get("location") or "未知区域",
            "governance_priority": work_order.get("governance_priority") or "-",
            "suggestion": self._compact(str(work_order.get("suggestion") or ""), 220),
            "review_result": (
                "整改有效" if review.get("is_success") is True else "仍需整改" if review.get("is_success") is False else ""
            ),
            "review_reason": self._compact(str(review.get("reason") or ""), 240),
            "comparison_label": comparison.get("result_label") or "",
            "before_risk_score": comparison.get("before_risk_score") or "-",
            "after_risk_score": comparison.get("after_primary_risk_score") or "-",
            "risk_delta": comparison.get("risk_delta") or 0,
        }

    def _build_dedup_key(self, item: dict[str, Any], *, camera: str) -> str:
        raw = f"{camera}|{item.get('type')}|{item.get('bbox')}|{item.get('vlm_explanation', '')}"
        return hashlib.sha1(raw.encode("utf-8")).hexdigest()

    def _is_duplicate(self, dedup_key: str) -> bool:
        now = datetime.utcnow()
        expired_before = now - timedelta(seconds=self.dedup_seconds)
        self._dedup_cache = {
            key: seen_at
            for key, seen_at in self._dedup_cache.items()
            if seen_at >= expired_before
        }
        seen_at = self._dedup_cache.get(dedup_key)
        return bool(seen_at and seen_at >= expired_before)

    def _absolute_backend_url(self, path: str) -> str:
        clean = str(path or "").strip()
        if not clean:
            return ""
        if clean.startswith("http://") or clean.startswith("https://"):
            return clean
        if clean.startswith("/") and self.public_base_url:
            return f"{self.public_base_url}{clean}"
        return clean

    def _format_time(self, value: Any) -> str:
        if isinstance(value, datetime):
            return value.strftime("%Y-%m-%d %H:%M:%S")
        text = str(value or "").strip()
        return text or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _compact(self, text: str, max_len: int) -> str:
        stripped = " ".join(str(text or "").split())
        if len(stripped) <= max_len:
            return stripped
        return f"{stripped[: max(0, max_len - 3)]}..."
