from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

import requests

from .hazard_catalog import HAZARD_CATALOG


class AIService:
    def __init__(self) -> None:
        self.api_key = os.getenv("DOUBAO_API_KEY", "").strip()
        self.text_model = (
            os.getenv("DOUBAO_TEXT_MODEL", "").strip()
            or os.getenv("DOUBAO_MODEL", "").strip()
            or os.getenv("DOUBAO_VLM_MODEL", "").strip()
        )
        self.vision_model = os.getenv("DOUBAO_VLM_MODEL", "").strip() or self.text_model
        self.text_endpoint = (
            os.getenv("DOUBAO_TEXT_ENDPOINT", "").strip()
            or os.getenv("DOUBAO_VLM_ENDPOINT", "").strip()
            or "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
        )
        self.vision_endpoint = (
            os.getenv("DOUBAO_VLM_ENDPOINT", "").strip()
            or self.text_endpoint
            or "https://ark.cn-beijing.volces.com/api/v3/chat/completions"
        )
        self.timeout = float(
            os.getenv("DOUBAO_TEXT_TIMEOUT", "").strip()
            or os.getenv("DOUBAO_VLM_TIMEOUT", "").strip()
            or "25"
        )
        self.enabled = bool(self.api_key and (self.text_model or self.vision_model))

    def get_status(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "text_model": self.text_model or "未配置",
            "vision_model": self.vision_model or "未配置",
            "text_endpoint": self.text_endpoint,
            "vision_endpoint": self.vision_endpoint,
            "timeout": self.timeout,
        }

    def _chat_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        image_paths: list[Path] | None = None,
        force_vision: bool = False,
    ) -> str | None:
        use_vision = bool(force_vision or image_paths)
        model = self.vision_model if use_vision else (self.text_model or self.vision_model)
        endpoint = self.vision_endpoint if use_vision else self.text_endpoint
        if not (self.api_key and model and endpoint):
            return None

        user_content: list[dict[str, Any]] | str = user_prompt
        if image_paths:
            user_content = [{"type": "text", "text": user_prompt}]
            for image_path in image_paths:
                if not image_path or not image_path.exists():
                    continue
                image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")
                suffix = image_path.suffix.lower().lstrip(".") or "jpeg"
                mime = "jpeg" if suffix in {"jpg", "jpeg"} else suffix
                user_content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/{mime};base64,{image_b64}"},
                    }
                )

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ]

        try:
            if endpoint.endswith("/responses"):
                payload = {
                    "model": model,
                    "input": [self._message_to_responses_input(message) for message in messages],
                    "temperature": temperature,
                }
            else:
                payload = {
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                }

            response = requests.post(
                endpoint,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            text = self._extract_text(response.json()).strip()
            return text or None
        except Exception:
            return None

    def _chat_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        image_paths: list[Path] | None = None,
        force_vision: bool = False,
    ) -> dict[str, Any] | None:
        text = self._chat_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            image_paths=image_paths,
            force_vision=force_vision,
        )
        if not text:
            return None

        cleaned = self._strip_json_fence(text)
        try:
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass

        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
                if isinstance(parsed, dict):
                    return parsed
            except Exception:
                return None
        return None

    @staticmethod
    def _message_to_responses_input(message: dict[str, Any]) -> dict[str, Any]:
        content = message.get("content")
        if isinstance(content, str):
            parts = [{"type": "input_text", "text": content}]
        else:
            parts = []
            for item in content or []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "text":
                    parts.append({"type": "input_text", "text": str(item.get("text") or "")})
                elif item.get("type") == "image_url":
                    image_url = item.get("image_url") or {}
                    parts.append({"type": "input_image", "image_url": str(image_url.get("url") or "")})
        return {
            "role": message.get("role") or "user",
            "content": parts,
        }

    @staticmethod
    def _extract_text(response_json: dict[str, Any]) -> str:
        output_text = response_json.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text.strip()

        output = response_json.get("output") or []
        for item in output:
            if not isinstance(item, dict):
                continue
            for content in item.get("content") or []:
                if not isinstance(content, dict):
                    continue
                text = content.get("text") or content.get("output_text")
                if isinstance(text, str) and text.strip():
                    return text.strip()

        choices = response_json.get("choices") or []
        if choices:
            message = choices[0].get("message") or {}
            raw_content = message.get("content") or ""
            if isinstance(raw_content, list):
                texts: list[str] = []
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
    def _strip_json_fence(text: str) -> str:
        stripped = text.strip()
        if stripped.startswith("```json"):
            stripped = stripped[7:]
        elif stripped.startswith("```"):
            stripped = stripped[3:]
        if stripped.endswith("```"):
            stripped = stripped[:-3]
        return stripped.strip()

    @staticmethod
    def _normalize_risk_level(value: str | None) -> str:
        raw = str(value or "").strip()
        if raw in {"高", "高风险", "严重"}:
            return "高"
        if raw in {"中", "中风险", "一般"}:
            return "中"
        if raw in {"低", "低风险", "轻微"}:
            return "低"
        return raw or "中"

    @staticmethod
    def _top_hazards(hazards: list[dict[str, Any]], limit: int = 3) -> list[dict[str, Any]]:
        return sorted(
            hazards,
            key=lambda item: (
                1 if str(item.get("risk_level")) == "高" else 0,
                float(item.get("confidence") or 0.0),
            ),
            reverse=True,
        )[:limit]

    def _hazard_meta(self, hazard_type: str) -> dict[str, Any]:
        return HAZARD_CATALOG.get(hazard_type, {})

    @staticmethod
    def _string_list(value: Any, *, limit: int = 5) -> list[str]:
        if isinstance(value, str):
            candidates = value.replace("；", "\n").replace(";", "\n").splitlines()
        elif isinstance(value, list):
            candidates = value
        else:
            candidates = []
        return [str(item).strip() for item in candidates if str(item).strip()][:limit]

    def generate_rectification_advice(
        self,
        *,
        hazard_type: str,
        risk_level: str,
        scene_description: str,
        hazard_description: str = "",
    ) -> dict[str, Any]:
        payload = self._chat_json(
            system_prompt=(
                "你是 RiskFlow Agent 的安全整改专家。"
                "请基于隐患类型、风险等级和场景描述生成具体、可执行、可检查的整改建议。"
                "仅输出 JSON。"
            ),
            user_prompt=(
                "请根据以下安全隐患生成整改建议，并按 JSON 返回："
                '{"summary":"一句话总结","measures":["措施1","措施2","措施3"]}\n\n'
                f"隐患类型：{hazard_type}\n"
                f"风险等级：{risk_level}\n"
                f"场景描述：{scene_description}\n"
                f"补充描述：{hazard_description or '无'}"
            ),
            temperature=0.2,
        )
        if payload:
            measures = self._string_list(payload.get("measures", []), limit=3)
            summary = str(payload.get("summary") or "").strip()
            if measures or summary:
                if not summary and measures:
                    summary = "；".join(measures)
                return {
                    "summary": summary,
                    "measures": measures,
                }

        meta = self._hazard_meta(hazard_type)
        review_points = [str(item).strip() for item in meta.get("review_points", []) if str(item).strip()]
        measures = review_points[:3]
        if not measures:
            measures = [
                f"立即处理“{hazard_type}”相关风险源。",
                "明确整改责任人并限定整改时限。",
                "整改完成后上传现场照片并复核。",
            ]
        return {
            "summary": "；".join(measures),
            "measures": measures,
        }

    def generate_rectification_suggestion(
        self,
        hazard_type: str,
        hazard_description: str,
        risk_level: str = "中",
        scene_description: str = "现场区域",
    ) -> str:
        advice = self.generate_rectification_advice(
            hazard_type=hazard_type,
            risk_level=risk_level,
            scene_description=scene_description,
            hazard_description=hazard_description,
        )
        summary = str(advice.get("summary") or "").strip()
        if summary:
            return summary
        measures = [str(item).strip() for item in advice.get("measures", []) if str(item).strip()]
        return "；".join(measures) if measures else "请立即明确整改责任人、整改时限和复核机制，形成闭环。"

    def judge_risk_level(
        self,
        *,
        hazard_type: str,
        scene_description: str,
        current_risk_level: str = "中",
        image_path: Path | None = None,
        image_hint: str = "",
    ) -> dict[str, Any]:
        payload = self._chat_json(
            system_prompt=(
                "你是 RiskFlow Agent 的安全风险研判专家。"
                "请根据隐患类型、场景描述和图像内容判断风险等级，并说明原因。"
                "仅输出 JSON。"
            ),
            user_prompt=(
                "请根据以下安全隐患判断风险等级，并按 JSON 返回："
                '{"risk_level":"高/中/低","risk_reason":"风险原因"}\n\n'
                f"隐患类型：{hazard_type}\n"
                f"场景描述：{scene_description}\n"
                f"当前系统风险等级：{current_risk_level}\n"
                f"图像补充信息：{image_hint or '请结合图像内容自行判断'}"
            ),
            temperature=0.1,
            image_paths=[image_path] if image_path else None,
            force_vision=bool(image_path),
        )
        if payload:
            risk_level = self._normalize_risk_level(payload.get("risk_level"))
            risk_reason = str(payload.get("risk_reason") or "").strip()
            if risk_level:
                return {
                    "risk_level": risk_level,
                    "risk_reason": risk_reason or f"{hazard_type}在当前场景下具有明显安全风险。",
                }

        meta = self._hazard_meta(hazard_type)
        fallback_level = self._normalize_risk_level(meta.get("risk_level") or current_risk_level or "中")
        fallback_reason = str(meta.get("description") or "").strip() or f"{hazard_type}在当前场景下可能导致人员伤害或设备事故。"
        return {
            "risk_level": fallback_level or "中",
            "risk_reason": fallback_reason,
        }

    def generate_safety_explanation(
        self,
        *,
        hazard_type: str,
        risk_level: str,
        scene_description: str,
        image_path: Path | None = None,
    ) -> dict[str, Any]:
        payload = self._chat_json(
            system_prompt=(
                "你是 RiskFlow Agent 的安全知识讲解员。"
                "请解释当前隐患的风险原因、可能后果和预防重点。"
                "仅输出 JSON。"
            ),
            user_prompt=(
                "请解释以下安全隐患的风险，并按 JSON 返回："
                '{"risk_reason":"风险原因","possible_consequences":["后果1","后果2"],"prevention_focus":["重点1","重点2"]}\n\n'
                f"隐患类型：{hazard_type}\n"
                f"风险等级：{risk_level}\n"
                f"场景描述：{scene_description}"
            ),
            temperature=0.2,
            image_paths=[image_path] if image_path else None,
            force_vision=bool(image_path),
        )
        if payload:
            possible_consequences = self._string_list(payload.get("possible_consequences", []), limit=3)
            prevention_focus = self._string_list(payload.get("prevention_focus", []), limit=3)
            risk_reason = str(payload.get("risk_reason") or "").strip()
            if risk_reason or possible_consequences or prevention_focus:
                return {
                    "risk_reason": risk_reason or f"{hazard_type}在当前场景中存在明显风险。",
                    "possible_consequences": possible_consequences,
                    "prevention_focus": prevention_focus,
                }

        meta = self._hazard_meta(hazard_type)
        risk_reason = str(meta.get("description") or "").strip() or f"{hazard_type}可能引发安全事故。"
        review_points = [str(item).strip() for item in meta.get("review_points", []) if str(item).strip()]
        possible_consequences = [
            "可能造成人员伤害。",
            "可能引发设备损坏或停机。",
            "可能导致事故升级和责任追溯。",
        ]
        return {
            "risk_reason": risk_reason,
            "possible_consequences": possible_consequences[:2 if self._normalize_risk_level(risk_level) == "低" else 3],
            "prevention_focus": review_points[:3] or ["立即隔离风险源", "加强现场警示", "完成整改后复核"],
        }

    def _build_report_text(self, sections: dict[str, Any]) -> str:
        suggestions = [
            str(item).strip()
            for item in sections.get("rectification_suggestions", [])
            if str(item).strip()
        ]
        lines = [
            f"【{sections.get('title') or 'AI巡检报告'}】",
            "",
            "一、巡检报告",
            str(sections.get("inspection_report") or "暂无巡检总结。").strip(),
            "",
            "二、风险分析",
            str(sections.get("risk_analysis") or "暂无风险分析。").strip(),
            "",
            "三、整改建议",
        ]
        if suggestions:
            for idx, item in enumerate(suggestions, start=1):
                lines.append(f"{idx}. {item}")
        else:
            lines.append("1. 保持现有巡检频次，持续跟踪隐患闭环。")
        if sections.get("summary"):
            lines.extend(["", "四、结论摘要", str(sections.get("summary") or "").strip()])
        return "\n".join(lines)

    def generate_report_bundle(self, payload: dict[str, Any]) -> dict[str, Any]:
        result = self._chat_json(
            system_prompt=(
                "你是 RiskFlow Agent 的巡检报告生成器。"
                "请根据巡检时间、隐患列表、风险等级和整改状态生成正式中文巡检报告。"
                "仅输出 JSON。"
            ),
            user_prompt=(
                "请根据以下巡检数据生成一份安全巡检报告，并按 JSON 返回："
                '{"title":"报告标题","inspection_report":"巡检报告","risk_analysis":"风险分析","rectification_suggestions":["建议1","建议2","建议3"],"summary":"结论摘要"}\n\n'
                f"输入数据：{json.dumps(payload, ensure_ascii=False, default=str)}"
            ),
            temperature=0.2,
        )
        if result:
            sections = {
                "title": str(result.get("title") or "AI巡检报告").strip(),
                "inspection_report": str(result.get("inspection_report") or "").strip(),
                "risk_analysis": str(result.get("risk_analysis") or "").strip(),
                "rectification_suggestions": self._string_list(result.get("rectification_suggestions", []), limit=5),
                "summary": str(result.get("summary") or "").strip(),
            }
            sections["full_report"] = self._build_report_text(sections)
            return sections

        hazards = payload.get("hazards") or []
        risk_analysis = payload.get("risk_analysis") or {}
        top_hazards = self._top_hazards(hazards, limit=3)
        suggestions: list[str] = []
        for item in top_hazards:
            advice = self.generate_rectification_advice(
                hazard_type=str(item.get("type") or "未知隐患"),
                risk_level=str(item.get("risk_level") or "中"),
                scene_description=str(payload.get("media_type") or "巡检现场"),
                hazard_description=str(item.get("description") or ""),
            )
            for measure in advice.get("measures", []):
                if measure not in suggestions:
                    suggestions.append(str(measure))
                if len(suggestions) >= 5:
                    break
            if len(suggestions) >= 5:
                break

        sections = {
            "title": "AI巡检报告",
            "inspection_report": (
                f"本次巡检时间为 {payload.get('inspection_time')}，巡检类型为 {payload.get('media_type')}。"
                f" 共识别 {len(hazards)} 项隐患，安全评分 {payload.get('safety_score', 100)} 分，"
                f"整体等级为 {payload.get('score_level', '安全')}。"
            ),
            "risk_analysis": (
                f"当前高风险 {risk_analysis.get('高', 0)} 项，中风险 {risk_analysis.get('中', 0)} 项，"
                f"低风险 {risk_analysis.get('低', 0)} 项。"
                f" 已整改 {payload.get('fixed_count', 0)} 项，未整改 {payload.get('unfixed_count', 0)} 项。"
            ),
            "rectification_suggestions": suggestions or ["优先处理高风险隐患，明确责任人和整改时限。"],
            "summary": (
                "建议优先闭环高风险问题，并对未整改项持续复核，确保巡检数据与整改状态保持一致。"
            ),
        }
        sections["full_report"] = self._build_report_text(sections)
        return sections

    def generate_report(self, payload: dict[str, Any]) -> str:
        return self.generate_report_bundle(payload).get("full_report") or "【AI巡检报告】\n暂无内容。"

    def evaluate_rectification(
        self,
        hazard_type: str,
        original_description: str,
        review_image_path: Path,
    ) -> dict[str, Any]:
        payload = self._chat_json(
            system_prompt=(
                "你是 RiskFlow Agent 的整改复核员。"
                "请根据整改后图片判断是否整改成功。"
                "仅输出 JSON。"
            ),
            user_prompt=(
                '请返回 JSON：{"is_success": true/false, "reason": "复核说明"}\n\n'
                f"待复核隐患：{hazard_type}\n"
                f"原始描述：{original_description}\n"
                "请判断该隐患是否已经整改完成。"
            ),
            temperature=0.1,
            image_paths=[review_image_path] if review_image_path and review_image_path.exists() else None,
            force_vision=True,
        )
        if payload is not None:
            return {
                "is_success": bool(payload.get("is_success")),
                "reason": str(payload.get("reason") or "AI 已完成复核。").strip(),
            }

        return {
            "is_success": False,
            "reason": f"未能完成 AI 图像复核，请人工确认“{hazard_type}”是否已经整改。",
        }

    def generate_multimodal_review(
        self,
        payload: dict[str, Any],
        *,
        image_path: Path | None = None,
    ) -> dict[str, Any]:
        hazards = payload.get("hazards", [])
        top_hazards = self._top_hazards(hazards, limit=4)
        event_count = int(payload.get("event_count") or 0)
        score = int(payload.get("safety_score") or 100)
        score_level = str(payload.get("score_level") or "安全")
        scene_summary = str(payload.get("scene_summary") or "暂无场景摘要。")

        prompt_payload = {
            "inspection_id": payload.get("inspection_id"),
            "media_type": payload.get("media_type"),
            "safety_score": score,
            "score_level": score_level,
            "scene_summary": scene_summary,
            "event_count": event_count,
            "hazards": top_hazards,
            "priority_actions": payload.get("priority_actions") or [],
            "engine_status": payload.get("engine_status") or {},
        }
        llm_text = self._chat_text(
            system_prompt=(
                "你是 RiskFlow Agent 的多模态复核专家。"
                "请结合图片内容、检测结果、评分和事件记录给出简洁、正式的复核结论。"
            ),
            user_prompt=(
                "请输出以下内容：复核结论、可信度等级、重点隐患、误报排查点、处置建议。\n"
                f"输入数据：{json.dumps(prompt_payload, ensure_ascii=False, default=str)}"
            ),
            temperature=0.15,
            image_paths=[image_path] if image_path else None,
            force_vision=bool(image_path),
        )
        if llm_text:
            return {
                "review_summary": llm_text,
                "confidence_level": "豆包复核",
                "confirmed_hazards": top_hazards,
                "suspicious_hazards": [item for item in hazards if float(item.get("confidence") or 0) < 0.28],
                "evidence_sources": ["图片内容", "检测框", "安全评分", "事件记录"],
                "recommended_actions": payload.get("priority_actions") or [],
            }

        if not hazards:
            summary = (
                f"本次多模态复核未确认到明确隐患。当前安全评分 {score} 分，整体状态为 {score_level}。"
                "建议继续保持现场整洁，并保留巡检记录。"
            )
            return {
                "review_summary": summary,
                "confidence_level": "规则复核",
                "confirmed_hazards": [],
                "suspicious_hazards": [],
                "evidence_sources": ["检测结果", "安全评分", "事件记录"],
                "recommended_actions": ["保持现有巡检频次", "重点设备区域继续抽检"],
            }

        suspicious = [item for item in hazards if float(item.get("confidence") or 0) < 0.28]
        confirmed = [
            item
            for item in top_hazards
            if float(item.get("confidence") or 0) >= 0.28 or item.get("risk_level") == "高"
        ] or top_hazards[:2]
        summary = (
            f"本次二次复核确认 {len(confirmed)} 项重点风险，当前评分 {score} 分，状态为 {score_level}。"
            f" 建议优先关注 {'、'.join(str(item.get('type') or '未知隐患') for item in confirmed[:3])}。"
        )
        return {
            "review_summary": summary,
            "confidence_level": "规则复核",
            "confirmed_hazards": confirmed,
            "suspicious_hazards": suspicious,
            "evidence_sources": ["图片目标关系", "检测框置信度", "安全评分", "历史事件"],
            "recommended_actions": payload.get("priority_actions") or ["先处理高风险隐患", "复核整改闭环资料"],
        }

    def generate_scene_explanation(
        self,
        payload: dict[str, Any],
        *,
        image_path: Path | None = None,
    ) -> dict[str, Any]:
        hazards = payload.get("hazards", [])
        top_hazards = self._top_hazards(hazards, limit=3)
        risk_chain = []
        for item in top_hazards:
            hazard_type = str(item.get("type") or "未知隐患")
            description = self._hazard_meta(hazard_type).get("description", "")
            risk_chain.append(f"{hazard_type} -> {description}")

        prompt_payload = {
            "scene_summary": payload.get("scene_summary"),
            "score": payload.get("safety_score"),
            "score_level": payload.get("score_level"),
            "hazards": top_hazards,
            "risk_chain": risk_chain,
        }
        llm_text = self._chat_text(
            system_prompt="你是 RiskFlow Agent 的安全讲解员，请解释当前场景的风险结构、成因和优先处置方向。",
            user_prompt=(
                "请输出场景解释、风险链路、关注区域和一句简短播报。\n"
                f"输入：{json.dumps(prompt_payload, ensure_ascii=False, default=str)}"
            ),
            temperature=0.2,
            image_paths=[image_path] if image_path else None,
            force_vision=bool(image_path),
        )
        if llm_text:
            spoken_brief = (
                f"当前场景解释已生成，重点关注 {top_hazards[0].get('type')}。"
                if top_hazards
                else "当前场景整体较安全。"
            )
            return {
                "scene_title": "AI场景解释",
                "scene_overview": llm_text,
                "risk_chain": risk_chain,
                "focus_areas": payload.get("priority_actions") or [],
                "spoken_brief": spoken_brief,
            }

        if not top_hazards:
            return {
                "scene_title": "AI场景解释",
                "scene_overview": f"现场未识别到明确隐患，当前评分 {payload.get('safety_score', 100)} 分，建议继续保持整洁和定期点检。",
                "risk_chain": [],
                "focus_areas": ["维持现有巡检频次", "关注液体、电器、通道和消防设施"],
                "spoken_brief": "现场整体较安全，建议保持当前管理状态。",
            }

        overview = (
            f"当前场景存在 {len(top_hazards)} 项主要风险，评分为 {payload.get('safety_score', 100)} 分。"
            f" 其中最需关注的是 {top_hazards[0].get('type')}，它会直接拉低现场安全余度。"
        )
        return {
            "scene_title": "AI场景解释",
            "scene_overview": overview,
            "risk_chain": risk_chain,
            "focus_areas": payload.get("priority_actions") or [f"优先处理 {item.get('type')}" for item in top_hazards],
            "spoken_brief": f"当前场景重点风险为 {'、'.join(str(item.get('type')) for item in top_hazards[:2])}。",
        }

    def compare_before_after(
        self,
        payload: dict[str, Any],
        *,
        before_image_path: Path | None = None,
        after_image_path: Path | None = None,
    ) -> dict[str, Any]:
        before_hazard = str(payload.get("before_hazard_type") or "未知隐患")
        before_score = int(payload.get("before_score") or 70)
        after_score = int(payload.get("after_score") or 100)
        after_hazards = payload.get("after_hazards") or []
        after_types = {str(item.get("type") or item.get("hazard_type") or "") for item in after_hazards}
        after_types.discard("")
        resolved = before_hazard not in after_types
        improvement_score = max(0, min(100, after_score - max(0, before_score - 60) + (18 if resolved else -8)))
        new_risks = [item for item in after_hazards if str(item.get("type")) != before_hazard]

        prompt_payload = {
            "before_hazard_type": before_hazard,
            "before_description": payload.get("before_description"),
            "before_score": before_score,
            "after_score": after_score,
            "after_hazards": after_hazards,
            "review_reason": payload.get("review_reason"),
            "review_success": payload.get("review_success"),
        }
        llm_text = self._chat_text(
            system_prompt="你是 RiskFlow Agent 的整改对比分析员，请比较整改前后的风险变化，并给出结论。",
            user_prompt=(
                "请输出：整改变化总结、是否完成闭环、残留风险、下一步建议。\n"
                f"输入：{json.dumps(prompt_payload, ensure_ascii=False, default=str)}"
            ),
            temperature=0.15,
            image_paths=[path for path in [before_image_path, after_image_path] if path and path.exists()],
            force_vision=bool(before_image_path or after_image_path),
        )
        conclusion = llm_text or (
            f"整改前重点隐患为“{before_hazard}”。整改后评分为 {after_score} 分，"
            + ("原始隐患已明显缓解。" if resolved else "原始隐患仍有残留，需要继续整改。")
        )
        return {
            "result_label": "整改有效" if resolved and not new_risks else "仍需整改",
            "improvement_score": improvement_score,
            "before_summary": f"整改前：{before_hazard}，风险基准评分约 {before_score} 分。",
            "after_summary": f"整改后：识别到 {len(after_hazards)} 项风险，评分 {after_score} 分。",
            "resolved": resolved,
            "remaining_hazards": after_hazards,
            "new_risks": new_risks,
            "conclusion": conclusion,
            "next_step": "安排责任人二次确认并保留前后对比截图。" if not resolved or new_risks else "建议归档本次整改并纳入优秀案例。",
        }

    def answer_safety_question(self, question: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        question = (question or "").strip()
        context = context or {}
        if not question:
            return {
                "answer": "请输入需要咨询的安全问题。",
                "analysis_result": "请输入需要咨询的安全问题。",
                "references": [],
                "follow_up": [],
            }

        context_text = json.dumps(context, ensure_ascii=False, default=str)
        llm_text = self._chat_text(
            system_prompt="你是 RiskFlow Agent 的智能巡检助手，请基于给定巡检上下文输出准确、简洁、可执行的中文回答。",
            user_prompt=f"问题：{question}\n上下文：{context_text}",
            temperature=0.2,
        )
        if llm_text:
            references = [
                ref
                for ref in [
                    f"巡检 #{context.get('inspection_id')}" if context.get("inspection_id") else "",
                    f"工单 #{context.get('work_order_id')}" if context.get("work_order_id") else "",
                ]
                if ref
            ]
            return {
                "answer": llm_text,
                "analysis_result": llm_text,
                "references": references,
                "follow_up": ["是否需要我生成整改建议？", "是否需要我解释当前风险等级？"],
            }

        hazards = context.get("hazards") or []
        high_risks = [item for item in hazards if str(item.get("risk_level")) == "高"]
        answer = "该问题暂无特定上下文，建议先查看当前巡检中的高风险隐患和整改状态。"
        if "最高" in question or "最严重" in question:
            if high_risks:
                top = high_risks[0]
                answer = f"当前最严重的隐患是“{top.get('type')}”，风险等级为高，建议立即处置。"
            elif hazards:
                top = self._top_hazards(hazards, limit=1)[0]
                answer = f"当前最需关注的隐患是“{top.get('type')}”，风险等级为 {top.get('risk_level')}。"
        elif "评分" in question:
            answer = "系统评分规则为：高风险扣 30 分，中风险扣 15 分，低风险扣 5 分，最终分数下限为 0 分。"
        elif "整改" in question:
            answer = "建议优先处理高风险项，再核对整改图片、复核结果和责任人闭环记录。"
        elif hazards:
            answer = (
                f"当前上下文共有 {len(hazards)} 项隐患，评分 {context.get('safety_score', 100)} 分。"
                " 如果你继续追问风险最高项、整改优先级或报告摘要，我可以继续细化。"
            )

        references = [
            ref
            for ref in [
                f"巡检 #{context.get('inspection_id')}" if context.get("inspection_id") else "",
                f"工单 #{context.get('work_order_id')}" if context.get("work_order_id") else "",
            ]
            if ref
        ]
        return {
            "answer": answer,
            "analysis_result": answer,
            "references": references,
            "follow_up": ["解释当前风险趋势", "总结整改优先级", "生成现场讲解词"],
        }
