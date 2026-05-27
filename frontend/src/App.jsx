
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { api, toAssetUrl } from "./api";
import BoundingBoxOverlay from "./components/BoundingBoxOverlay";
import EchartsPanel from "./components/EchartsPanel";
import HazardAgentPanel from "./components/HazardAgentPanel";
import ReportSections from "./components/ReportSections";

const NAV_ITEMS = [
  { key: "安全总览", icon: "overview", hint: "全局态势", note: "总览指标、最近巡检与工单压力" },
  { key: "图片巡检", icon: "image", hint: "静态图像检测", note: "上传单张图片并获取隐患与证据" },
  { key: "视频巡检", icon: "video", hint: "视频与实时巡检", note: "抽样帧分析与实时巡检状态" },
  { key: "设备管控", icon: "chip", hint: "设备与传感器态势", note: "环境、门禁、温感、机器人与告警联动" },
  { key: "整改管理", icon: "workflow", hint: "整改工单闭环", note: "跟踪整改进度与复核结论" },
  { key: "风险分析", icon: "chart", hint: "趋势与分布", note: "查看风险趋势与整改走势" },
  { key: "AI智能", icon: "spark", hint: "复核、解释、预测、问答", note: "调用 Agent 能力完成分析与解释" },
  { key: "巡检报告", icon: "report", hint: "报告生成导出", note: "生成研究型巡检报告与 PDF" }
];

const PAGE_META = {
  安全总览: {
    eyebrow: "Operations",
    title: "校园安全运营总览",
    description: "把巡检批次、风险压力、整改状态和 AI 复核结果放在同一个工作视图里。"
  },
  图片巡检: {
    eyebrow: "Image Review",
    title: "图片巡检工作台",
    description: "上传场景图片后，直接查看隐患框、风险证据和整改建议。"
  },
  视频巡检: {
    eyebrow: "Video & Live",
    title: "视频与实时巡检",
    description: "用抽样帧和实时巡检把动态场景的风险变化收敛成可跟踪事件。"
  },
  设备管控: {
    eyebrow: "Device Ops",
    title: "设备与多模态感知管控",
    description: "把摄像头、环境传感器、门禁、温感摄像头和巡检机器人纳入同一套预警联动视图。"
  },
  整改管理: {
    eyebrow: "Workflow",
    title: "整改工单中心",
    description: "围绕责任、时效、复核结果和残留风险管理整改闭环。"
  },
  风险分析: {
    eyebrow: "Risk Analytics",
    title: "风险趋势分析",
    description: "用趋势、分布和预测视角判断近期安全压力和治理效果。"
  },
  AI智能: {
    eyebrow: "AI Copilot",
    title: "RiskFlow Agent",
    description: "统一调用多模态复核、风险解释、整改建议和问答能力。"
  },
  巡检报告: {
    eyebrow: "Reporting",
    title: "巡检报告输出",
    description: "把巡检记录、风险分析和整改建议整理成可提交、可归档的正式报告。"
  }
};

const RISK_LEVELS = ["全部", "高", "中", "低"];

const RISK_META = {
  全部: { label: "全部", badge: "border-slate-200 bg-slate-50 text-slate-700" },
  高: { label: "高风险", badge: "border-[#ff375b]/25 bg-[#ff375b]/10 text-[#c3251b]" },
  中: { label: "中风险", badge: "border-amber-200 bg-amber-50 text-amber-700" },
  低: { label: "低风险", badge: "border-emerald-200 bg-emerald-50 text-emerald-700" }
};

const SCORE_META = {
  安全: "border-emerald-200 bg-emerald-50 text-emerald-700",
  中风险: "border-amber-200 bg-amber-50 text-amber-700",
  高风险: "border-[#ff375b]/25 bg-[#ff375b]/10 text-[#c3251b]"
};

const WORK_ORDER_META = {
  待整改: "border-slate-200 bg-slate-100 text-slate-700",
  整改中: "border-blue-200 bg-blue-50 text-blue-700",
  已整改: "border-emerald-200 bg-emerald-50 text-emerald-700",
  未整改: "border-[#ff375b]/25 bg-[#ff375b]/10 text-[#c3251b]"
};

const MEDIA_META = {
  图片巡检: "border-sky-200 bg-sky-50 text-sky-700",
  视频巡检: "border-violet-200 bg-violet-50 text-violet-700"
};

const DEVICE_STATUS_META = {
  在线: "border-emerald-200 bg-emerald-50 text-emerald-700",
  正常: "border-emerald-200 bg-emerald-50 text-emerald-700",
  关注: "border-amber-200 bg-amber-50 text-amber-700",
  告警: "border-red-200 bg-red-50 text-red-700",
  离线: "border-slate-300 bg-slate-100 text-slate-600"
};

function cn(...tokens) {
  return tokens.filter(Boolean).join(" ");
}

function AppIcon({ name, className = "h-5 w-5" }) {
  const common = {
    fill: "none",
    stroke: "currentColor",
    strokeWidth: "1.8",
    strokeLinecap: "round",
    strokeLinejoin: "round",
    viewBox: "0 0 24 24",
    className
  };

  switch (name) {
    case "overview":
      return (
        <svg {...common}>
          <path d="M4 5h7v6H4z" />
          <path d="M13 5h7v4h-7z" />
          <path d="M13 11h7v8h-7z" />
          <path d="M4 13h7v6H4z" />
        </svg>
      );
    case "image":
      return (
        <svg {...common}>
          <rect x="3" y="5" width="18" height="14" rx="2" />
          <path d="M8 10h.01" />
          <path d="m21 15-4.5-4.5L8 19" />
        </svg>
      );
    case "video":
      return (
        <svg {...common}>
          <rect x="3" y="6" width="13" height="12" rx="2" />
          <path d="m16 10 5-3v10l-5-3z" />
        </svg>
      );
    case "upload":
      return (
        <svg {...common}>
          <path d="M12 16V4" />
          <path d="m7 9 5-5 5 5" />
          <path d="M5 20h14" />
        </svg>
      );
    case "workflow":
      return (
        <svg {...common}>
          <path d="M8 7h10" />
          <path d="M8 12h8" />
          <path d="M8 17h10" />
          <circle cx="5" cy="7" r="1.5" />
          <circle cx="5" cy="12" r="1.5" />
          <circle cx="5" cy="17" r="1.5" />
        </svg>
      );
    case "chart":
      return (
        <svg {...common}>
          <path d="M4 19V5" />
          <path d="M4 19h16" />
          <path d="m7 14 4-4 3 2 5-6" />
        </svg>
      );
    case "spark":
      return (
        <svg {...common}>
          <path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z" />
          <path d="M19 3v4" />
          <path d="M21 5h-4" />
        </svg>
      );
    case "report":
      return (
        <svg {...common}>
          <path d="M7 3h7l5 5v13H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z" />
          <path d="M14 3v5h5" />
          <path d="M9 13h6" />
          <path d="M9 17h6" />
        </svg>
      );
    case "scan":
      return (
        <svg {...common}>
          <path d="M4 7V5a1 1 0 0 1 1-1h2" />
          <path d="M17 4h2a1 1 0 0 1 1 1v2" />
          <path d="M20 17v2a1 1 0 0 1-1 1h-2" />
          <path d="M7 20H5a1 1 0 0 1-1-1v-2" />
          <path d="M4 12h16" />
        </svg>
      );
    case "alert":
      return (
        <svg {...common}>
          <path d="M12 9v4" />
          <path d="M12 17h.01" />
          <path d="M10.3 4.6 3.8 16a2 2 0 0 0 1.7 3h13a2 2 0 0 0 1.8-3L13.7 4.6a2 2 0 0 0-3.4 0z" />
        </svg>
      );
    case "check":
      return (
        <svg {...common}>
          <path d="m5 12 4.2 4.2L19 6.5" />
        </svg>
      );
    case "shield":
      return (
        <svg {...common}>
          <path d="M12 3 5 6v5c0 5 3 8 7 10 4-2 7-5 7-10V6z" />
          <path d="m9.5 12 1.8 1.8 3.7-3.8" />
        </svg>
      );
    case "voice":
      return (
        <svg {...common}>
          <path d="M12 4a2 2 0 0 1 2 2v6a2 2 0 0 1-4 0V6a2 2 0 0 1 2-2z" />
          <path d="M7 11a5 5 0 1 0 10 0" />
          <path d="M12 16v4" />
        </svg>
      );
    case "screen":
      return (
        <svg {...common}>
          <rect x="3" y="4" width="18" height="12" rx="2" />
          <path d="M8 20h8" />
          <path d="M12 16v4" />
        </svg>
      );
    case "chip":
      return (
        <svg {...common}>
          <rect x="7" y="7" width="10" height="10" rx="2" />
          <path d="M9 1v4M15 1v4M9 19v4M15 19v4M19 9h4M19 15h4M1 9h4M1 15h4" />
        </svg>
      );
    case "pulse":
      return (
        <svg {...common}>
          <path d="M3 12h4l2.5-5 4 10 2.5-5H21" />
        </svg>
      );
    default:
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="8" />
        </svg>
      );
  }
}

function AnimatedBrandMark({ collapsed = false }) {
  return (
    <span
      className={cn(
        "relative flex shrink-0 items-center justify-center",
        collapsed ? "h-12 w-12" : "h-10 w-10"
      )}
      aria-hidden="true"
    >
      <span className="absolute inset-0 rounded-2xl bg-white shadow-[0_16px_32px_-18px_rgba(255,255,255,0.8)]" />
      <span className="absolute -inset-1 rounded-[1.25rem] border border-cyan-200/55 border-b-transparent border-l-transparent animate-[spin_7s_linear_infinite]" />
      <span className="absolute -inset-2 rounded-[1.45rem] border border-blue-300/20 animate-[spin_11s_linear_infinite_reverse]" />
      <span className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full bg-emerald-300 shadow-[0_0_18px_rgba(52,211,153,0.95)] animate-[ping_2.4s_ease-out_infinite]" />
      <span className="absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full bg-emerald-300" />
      <span className="relative z-10 flex h-full w-full items-center justify-center rounded-2xl bg-white text-[#0b72ff]">
        <AppIcon
          name="shield"
          className={cn(
            "drop-shadow-[0_6px_12px_rgba(37,99,235,0.28)] animate-[pulse_2.8s_ease-in-out_infinite]",
            collapsed ? "h-7 w-7" : "h-6 w-6"
          )}
        />
      </span>
    </span>
  );
}

function HeroSecurityVisual() {
  return (
    <div className="pointer-events-none absolute right-4 top-10 hidden h-40 w-[23rem] overflow-visible opacity-95 xl:block 2xl:right-36 2xl:top-0 2xl:h-44 2xl:w-[28rem]">
      <div className="absolute right-10 top-4 h-28 w-64 rounded-full bg-[radial-gradient(ellipse_at_center,rgba(59,130,246,0.24),transparent_72%)] blur-2xl" />
      <div className="absolute right-8 top-16 h-20 w-56 rounded-[50%] border border-blue-300/25 bg-[radial-gradient(ellipse_at_center,rgba(37,99,235,0.22),rgba(255,255,255,0.05)_58%,transparent_72%)]" />
      <div className="absolute right-20 top-20 h-10 w-36 rounded-[50%] border border-cyan-300/35" />

      <div className="absolute right-40 top-2 h-16 w-28 -rotate-6 rounded-2xl border border-blue-200/70 bg-white/58 shadow-[0_18px_42px_-28px_rgba(37,99,235,0.6)] backdrop-blur">
        <div className="m-3 h-2 w-12 rounded-full bg-blue-400/35" />
        <div className="mx-3 mt-2 grid grid-cols-3 gap-1">
          <span className="h-6 rounded bg-blue-500/20" />
          <span className="h-9 rounded bg-cyan-400/25" />
          <span className="h-4 rounded bg-blue-500/20" />
        </div>
      </div>

      <div className="absolute right-0 top-6 h-16 w-28 rotate-6 rounded-2xl border border-blue-200/70 bg-white/58 shadow-[0_18px_42px_-28px_rgba(37,99,235,0.6)] backdrop-blur">
        <div className="m-3 h-2 w-14 rounded-full bg-cyan-400/35" />
        <div className="mx-3 mt-3 space-y-1.5">
          <span className="block h-1.5 rounded bg-blue-500/25" />
          <span className="block h-1.5 w-3/4 rounded bg-blue-500/20" />
          <span className="block h-1.5 w-1/2 rounded bg-cyan-400/25" />
        </div>
      </div>

      <div className="absolute right-28 top-6 flex h-28 w-28 items-center justify-center rounded-[2.2rem] border border-blue-200/70 bg-[linear-gradient(145deg,rgba(59,130,246,0.95),rgba(14,165,233,0.42)_54%,rgba(255,255,255,0.35))] shadow-[0_26px_58px_-26px_rgba(37,99,235,0.95),inset_0_1px_0_rgba(255,255,255,0.55)] animate-[pulse_3.2s_ease-in-out_infinite]">
        <div className="absolute -inset-4 rounded-[2.8rem] border border-blue-200/35" />
        <div className="absolute -inset-8 rounded-[3.5rem] border border-cyan-200/20" />
        <AppIcon name="shield" className="h-16 w-16 text-white drop-shadow-[0_12px_18px_rgba(15,23,42,0.25)]" />
      </div>

      <svg className="absolute right-0 top-4 h-32 w-[25rem] text-blue-300/50" viewBox="0 0 400 130" aria-hidden="true">
        <path d="M28 76 C88 35, 152 45, 196 72 S304 102, 366 50" fill="none" stroke="currentColor" strokeWidth="1.4" />
        <path d="M54 96 C112 64, 172 70, 214 90 S304 108, 352 76" fill="none" stroke="#67e8f9" strokeWidth="1" opacity="0.55" />
        <circle cx="46" cy="72" r="4" fill="#60a5fa" />
        <circle cx="190" cy="73" r="3" fill="#22d3ee" />
        <circle cx="362" cy="51" r="4" fill="#60a5fa" />
      </svg>
    </div>
  );
}

function isSupportedUpload(file, kind) {
  if (!file) return false;
  const type = String(file.type || "").toLowerCase();
  const name = String(file.name || "").toLowerCase();
  if (kind === "image") {
    return type.startsWith("image/") || /\.(png|jpe?g|webp|bmp|gif)$/.test(name);
  }
  if (kind === "video") {
    return type.startsWith("video/") || /\.(mp4|mov|avi|mkv|webm|m4v)$/.test(name);
  }
  return true;
}

function UploadDropzone({
  inputRef,
  kind,
  accept,
  title,
  subtitle,
  buttonText,
  selectedFileName,
  busy,
  busyText,
  tone = "sky",
  onFile
}) {
  const [dragActive, setDragActive] = useState(false);
  const inputId = useId();
  const toneClass =
    tone === "violet"
      ? {
          border: dragActive ? "border-indigo-300 bg-indigo-50/85" : "border-white/75 bg-white/75 hover:border-indigo-200 hover:bg-indigo-50/60",
          icon: "bg-[#0e1358] text-white",
          button: "bg-[#0e1358] hover:bg-[#1b2385] focus-visible:outline-indigo-200",
          chip: "border-indigo-200 bg-indigo-50 text-indigo-700"
        }
      : {
          border: dragActive ? "border-sky-300 bg-sky-50/85" : "border-white/75 bg-white/75 hover:border-sky-200 hover:bg-sky-50/60",
          icon: "bg-[#007aff] text-white",
          button: "bg-[#007aff] hover:bg-[#006bd6] focus-visible:outline-sky-200",
          chip: "border-sky-200 bg-sky-50 text-sky-700"
        };

  const selectFile = (file) => {
    if (!file || busy) return;
    void onFile(file);
  };

  const openFilePicker = () => {
    if (busy || !inputRef.current) return;
    inputRef.current.value = "";
    inputRef.current.click();
  };

  const handleKeyDown = (event) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    openFilePicker();
  };

  return (
    <div
      role="button"
      tabIndex={busy ? -1 : 0}
      aria-label={buttonText}
      aria-disabled={busy}
      onClick={openFilePicker}
      onKeyDown={handleKeyDown}
      onDragEnter={(event) => {
        event.preventDefault();
        if (!busy) setDragActive(true);
      }}
      onDragOver={(event) => {
        event.preventDefault();
        if (!busy) event.dataTransfer.dropEffect = "copy";
      }}
      onDragLeave={(event) => {
        event.preventDefault();
        if (event.currentTarget.contains(event.relatedTarget)) return;
        setDragActive(false);
      }}
      onDrop={(event) => {
        event.preventDefault();
        event.stopPropagation();
        setDragActive(false);
        selectFile(event.dataTransfer.files?.[0]);
      }}
      className={cn(
        "group relative block rounded-[1.65rem] border p-5 shadow-[0_16px_42px_-36px_rgba(15,23,42,0.35)] backdrop-blur-xl transition duration-200",
        busy ? "cursor-wait opacity-85" : "cursor-pointer",
        toneClass.border
      )}
    >
      <input
        id={inputId}
        ref={inputRef}
        type="file"
        accept={accept}
        disabled={busy}
        onChange={(event) => selectFile(event.target.files?.[0])}
        tabIndex={-1}
        className="sr-only"
      />
      <div className="relative z-10">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-4">
            <span className={cn("flex h-12 w-12 shrink-0 items-center justify-center rounded-[1.15rem] shadow-sm", toneClass.icon)}>
              <AppIcon name={kind === "video" ? "video" : "image"} className="h-5 w-5" />
            </span>
            <div className="min-w-0">
              <p className="text-sm font-semibold text-slate-950">{title}</p>
              <p className="mt-1 text-xs leading-6 text-slate-500">{subtitle}</p>
              <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                <span className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-slate-600">
                  当前文件：{selectedFileName || "未选择文件"}
                </span>
                {busy && <span className={cn("rounded-full border px-2.5 py-1", toneClass.chip)}>{busyText}</span>}
              </div>
            </div>
          </div>
          <label
            htmlFor={inputId}
            onClick={(event) => {
              event.stopPropagation();
            }}
            className={cn(
              "inline-flex cursor-pointer items-center justify-center gap-2 rounded-full px-4 py-2 text-sm font-medium text-white shadow-sm",
              busy ? "cursor-not-allowed bg-slate-300" : toneClass.button,
            )}
          >
            <AppIcon name="upload" className="h-4 w-4" />
            {busy ? busyText : buttonText}
          </label>
        </div>
        <p className="mt-4 text-xs text-slate-500">
          {dragActive ? "松开后立即开始分析。" : "也可以把文件拖到这里，系统会自动预览并启动识别。"}
        </p>
      </div>
    </div>
  );
}

function formatTime(value) {
  if (!value) return "-";
  try {
    return new Date(value).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return String(value);
  }
}

function formatPercent(value) {
  const num = Number(value || 0);
  if (!Number.isFinite(num)) return "0%";
  return `${num.toFixed(num % 1 === 0 ? 0 : 2)}%`;
}

function formatConfidence(value) {
  const num = Number(value || 0);
  if (!Number.isFinite(num)) return "0.00";
  return num.toFixed(2);
}

function formatRiskScore(value) {
  const num = Number(value || 0);
  if (!Number.isFinite(num)) return "0";
  return Math.round(num).toString();
}

function formatSensorValue(value, unit = "") {
  const num = Number(value);
  if (!Number.isFinite(num)) return `-${unit}`;
  const fractionDigits = Math.abs(num) >= 100 || Number.isInteger(num) ? 0 : 1;
  return `${num.toFixed(fractionDigits)}${unit}`;
}

function normalizeMedia(value) {
  return String(value || "").toLowerCase();
}

function isImageInspection(item) {
  const mediaType = normalizeMedia(item?.media_type);
  const imagePath = normalizeMedia(item?.image_path);
  return mediaType.includes("图片") || mediaType.includes("image") || /\.(png|jpg|jpeg|webp|bmp|gif)$/.test(imagePath);
}

function normalizeRiskLevel(level) {
  const value = String(level || "").trim();
  if (value === "高" || value === "高风险" || value === "严重") return "高";
  if (value === "中" || value === "中风险" || value === "一般") return "中";
  if (value === "低" || value === "低风险" || value === "轻微") return "低";
  return value;
}

function riskWeight(level) {
  const normalized = normalizeRiskLevel(level);
  if (normalized === "高") return 3;
  if (normalized === "中") return 2;
  if (normalized === "低") return 1;
  return 0;
}

function hazardName(item) {
  return item?.type || item?.hazard_type || "未知隐患";
}

function buildBoxKey(item, idx) {
  if (item?.boxKey) return String(item.boxKey);
  if (item?.id) return `hazard-${item.id}`;
  const bbox = Array.isArray(item?.bbox) ? item.bbox.join("-") : String(idx);
  return `${hazardName(item)}-${bbox}-${idx}`;
}

function decorateHazards(items = []) {
  return items.map((item, idx) => ({
    ...item,
    boxKey: buildBoxKey(item, idx)
  }));
}

function decorateInspection(item) {
  if (!item) return null;
  return {
    ...item,
    hazards: decorateHazards(item.hazards || [])
  };
}

function filterHazards(items = [], level = "全部") {
  if (level === "全部") return items;
  return items.filter((item) => normalizeRiskLevel(item.risk_level) === level);
}

function pickTopHazardKey(items = []) {
  if (!items.length) return null;
  const sorted = [...items].sort((a, b) => {
    const riskDiff = riskWeight(b.risk_level) - riskWeight(a.risk_level);
    if (riskDiff !== 0) return riskDiff;
    return Number(b.confidence || 0) - Number(a.confidence || 0);
  });
  return sorted[0].boxKey;
}

function findHazardsByTime(frameEvents = [], currentTime = 0) {
  if (!frameEvents.length) return [];
  let selected = [];
  for (const event of frameEvents) {
    if (Number(event.timestamp || 0) <= currentTime + 0.26) {
      selected = event.hazards || [];
    } else {
      break;
    }
  }
  return selected;
}

function mergeInspection(items = [], incoming) {
  const normalized = decorateInspection(incoming);
  if (!normalized?.id) return items;
  return [normalized, ...items.filter((item) => item.id !== normalized.id)];
}

function summarizeHazards(items = []) {
  return items.reduce(
    (acc, item) => {
      const riskLevel = normalizeRiskLevel(item.risk_level);
      acc.total += 1;
      if (riskLevel === "高") acc.high += 1;
      if (riskLevel === "中") acc.medium += 1;
      if (riskLevel === "低") acc.low += 1;
      return acc;
    },
    { total: 0, high: 0, medium: 0, low: 0 }
  );
}

function summarizeWorkOrders(items = []) {
  return items.reduce(
    (acc, item) => {
      acc.total += 1;
      if (item.status === "待整改") acc.pending += 1;
      if (item.status === "整改中") acc.inProgress += 1;
      if (item.status === "已整改") acc.completed += 1;
      if (item.status === "未整改") acc.failed += 1;
      return acc;
    },
    { total: 0, pending: 0, inProgress: 0, completed: 0, failed: 0 }
  );
}

function splitSuggestionText(value) {
  return String(value || "")
    .split(/[;\n；]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function findLatestVlmReview(inspections = [], activeHazards = []) {
  const currentHazard = (activeHazards || []).find((item) => item?.vlm_explanation || item?.vlm_confirmed !== null);
  if (currentHazard) {
    return {
      source: "当前识别",
      riskType: hazardName(currentHazard),
      confirmed: currentHazard.vlm_confirmed,
      explanation: currentHazard.vlm_explanation || "豆包已参与复核，当前未返回解释文本。"
    };
  }

  for (const inspection of inspections || []) {
    const hazard = (inspection?.hazards || []).find((item) => item?.vlm_explanation || item?.vlm_confirmed !== null);
    if (hazard) {
      return {
        source: inspection?.created_at ? `${formatTime(inspection.created_at)} 巡检` : `巡检 #${inspection?.id || "-"}`,
        riskType: hazardName(hazard),
        confirmed: hazard.vlm_confirmed,
        explanation: hazard.vlm_explanation || "豆包已参与复核，当前未返回解释文本。"
      };
    }
  }

  return null;
}

function vlmReviewStatus(review) {
  const explanation = String(review?.explanation || "").toLowerCase();
  if (review?.confirmed === false) {
    return {
      label: "疑似误报",
      className: "border border-amber-200 bg-amber-50 text-amber-700"
    };
  }
  if (review?.confirmed === true) {
    return {
      label: "已确认",
      className: "border border-emerald-200 bg-emerald-50 text-emerald-700"
    };
  }
  if (explanation.includes("超时")) {
    return {
      label: "复核超时",
      className: "border border-amber-200 bg-amber-50 text-amber-700"
    };
  }
  if (explanation.includes("鉴权") || explanation.includes("不可用") || explanation.includes("网络")) {
    return {
      label: "复核降级",
      className: "border border-slate-200 bg-slate-100 text-slate-700"
    };
  }
  return {
    label: "待确认",
    className: "border border-sky-200 bg-sky-50 text-sky-700"
  };
}

function MetricCard({ icon, label, value, hint, tone = "slate" }) {
  const toneMeta = {
    slate: {
      panel: "border-violet-200/70 bg-[linear-gradient(135deg,#ffffff_0%,#f6f3ff_100%)]",
      icon: "bg-[linear-gradient(135deg,#8b5cf6,#5b3df6)] text-white shadow-violet-300/70",
      line: "bg-[#7c3aed]",
      delta: "text-red-500"
    },
    blue: {
      panel: "border-blue-200/70 bg-[linear-gradient(135deg,#ffffff_0%,#eef6ff_100%)]",
      icon: "bg-[linear-gradient(135deg,#2f7bff,#5aa7ff)] text-white shadow-blue-300/70",
      line: "bg-[#2f7bff]",
      delta: "text-emerald-500"
    },
    amber: {
      panel: "border-orange-200/70 bg-[linear-gradient(135deg,#ffffff_0%,#fff4e7_100%)]",
      icon: "bg-[linear-gradient(135deg,#ff8a00,#ffbe55)] text-white shadow-orange-300/70",
      line: "bg-[#ff8a00]",
      delta: "text-emerald-500"
    },
    emerald: {
      panel: "border-emerald-200/70 bg-[linear-gradient(135deg,#ffffff_0%,#ecfff7_100%)]",
      icon: "bg-[linear-gradient(135deg,#09c787,#5ee6bd)] text-white shadow-emerald-300/70",
      line: "bg-[#0fcf8d]",
      delta: "text-slate-400"
    }
  };
  const currentTone = toneMeta[tone] || toneMeta.slate;

  return (
    <article className={cn("group relative overflow-hidden rounded-[1.45rem] border p-5 shadow-[0_18px_36px_-26px_rgba(35,68,155,0.35)] transition duration-300 hover:-translate-y-0.5", currentTone.panel)}>
      <div className={cn("absolute inset-y-5 left-0 w-1.5 rounded-r-full", currentTone.line)} />
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-semibold text-[#0068ff]">{label}</p>
          <p className="mt-3 text-[2.2rem] font-black leading-none text-[#07114a]">{value}</p>
        </div>
        <span className={cn("relative flex h-16 w-16 items-center justify-center rounded-full shadow-2xl ring-8 ring-white/55", currentTone.icon)}>
          <AppIcon name={icon} className="h-7 w-7" />
        </span>
      </div>
      <div className="mt-4 border-t border-white/70 pt-3">
        <p className="text-xs font-medium leading-5 text-slate-500">{hint}</p>
      </div>
    </article>
  );
}

function SectionCard({ title, subtitle, action, children, className = "" }) {
  return (
    <article
      className={cn(
        "rounded-[1.45rem] border border-blue-100/80 bg-white/90 p-5 shadow-[0_18px_42px_-30px_rgba(42,83,164,0.34)] backdrop-blur-xl xl:p-6",
        className
      )}
    >
      {(title || subtitle || action) && (
        <div className="flex flex-col gap-3 border-b border-slate-200/60 pb-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="relative pl-4">
            <span className="absolute left-0 top-1 h-9 w-1 rounded-full bg-[#0b72ff]" />
            {title && <h3 className="text-lg font-black text-[#07114a]">{title}</h3>}
            {subtitle && <p className="mt-1 max-w-3xl text-sm leading-6 text-slate-500">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      <div className={title || subtitle || action ? "mt-5" : ""}>{children}</div>
    </article>
  );
}

function HazardList({ hazards = [], activeKey, onHover, onSelect }) {
  if (!hazards.length) {
    return <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-8 text-center text-sm text-slate-500">当前没有识别到隐患。</div>;
  }

  return (
    <div className="space-y-3">
      {hazards.map((hazard) => (
        <HazardListItem
          key={hazard.boxKey}
          hazard={hazard}
          active={activeKey === hazard.boxKey}
          onHover={onHover}
          onSelect={onSelect}
        />
      ))}
    </div>
  );
}

function HazardListItem({ hazard, active, onHover, onSelect }) {
  const riskLevel = normalizeRiskLevel(hazard.risk_level) || "中";

  return (
    <article
      onMouseEnter={() => onHover?.(hazard.boxKey)}
      onClick={() => onSelect?.(hazard.boxKey)}
      className={cn(
        "rounded-[1.45rem] border p-4 transition-all duration-200",
        onSelect ? "cursor-pointer" : "",
        active
          ? "border-sky-300 bg-[linear-gradient(180deg,rgba(240,249,255,0.95),rgba(232,244,255,0.92))] shadow-[0_16px_36px_-28px_rgba(14,116,144,0.46)]"
          : "border-slate-200/80 bg-white/95 hover:border-slate-300 hover:bg-slate-50/70"
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-base font-semibold text-slate-950">{hazardName(hazard)}</p>
            <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", RISK_META[riskLevel]?.badge || RISK_META.中.badge)}>
              {RISK_META[riskLevel]?.label || "中风险"}
            </span>
            {hazard.governance_priority && (
              <span className="rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">{hazard.governance_priority}</span>
            )}
          </div>
          <p className="mt-2 text-sm leading-7 text-slate-600">{hazard.description || "暂无描述"}</p>
        </div>
        <div className="grid min-w-[140px] gap-2 text-right">
          <div className="rounded-2xl border border-slate-200 bg-slate-50 px-3 py-2">
            <p className="text-[0.68rem] uppercase text-slate-500">风险分</p>
            <p className="mt-1 text-xl font-semibold text-slate-950">{formatRiskScore(hazard.risk_score)}</p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white px-3 py-2">
            <p className="text-[0.68rem] uppercase text-slate-500">置信度</p>
            <p className="mt-1 text-sm font-medium text-slate-700">{formatConfidence(hazard.confidence)}</p>
          </div>
        </div>
      </div>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
              置信度 {formatConfidence(hazard.confidence)}
            </span>
            {hazard.risk_score !== undefined && (
              <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-xs text-slate-700">风险分 {formatRiskScore(hazard.risk_score)}</span>
            )}
            {hazard.scene_profile?.name && (
              <span className="rounded-full border border-cyan-200 bg-cyan-50 px-2 py-0.5 text-xs text-cyan-700">
                场景画像 {hazard.scene_profile.name}
              </span>
            )}
          </div>

          {hazard.governance_summary && (
            <p className="mt-3 rounded-2xl border border-indigo-100 bg-indigo-50/80 px-3 py-2 text-sm leading-7 text-indigo-950">
              {hazard.governance_summary}
            </p>
          )}
          {hazard.vlm_explanation && (
            <p className="mt-2 rounded-2xl border border-cyan-200 bg-cyan-50 px-3 py-2 text-sm leading-7 text-cyan-900">
              AI复核：{hazard.vlm_explanation}
            </p>
          )}
          {hazard.vlm_confirmed === false && (
            <p className="mt-2 text-xs leading-6 text-amber-700">豆包视觉建议：该目标疑似误报，建议人工二次确认。</p>
          )}
          {hazard.suggestion && <p className="mt-2 text-sm leading-7 text-slate-700">整改建议：{hazard.suggestion}</p>}
          {hazard.validator && <p className="mt-2 text-xs leading-6 text-slate-500">复核方式：{hazard.validator}</p>}
          {hazard.evidence && <p className="mt-1 text-xs leading-6 text-slate-500">判定依据：{hazard.evidence}</p>}
          {hazard.false_positive_hint && <p className="mt-1 text-xs leading-6 text-amber-700">误报提示：{hazard.false_positive_hint}</p>}
          {hazard.evidence_items?.length > 0 && (
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              {hazard.evidence_items.slice(0, 3).map((item, idx) => (
                <div key={`${item}-${idx}`} className="rounded-2xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs leading-6 text-slate-500">
                  <p className="text-[0.68rem] uppercase text-slate-400">证据 {idx + 1}</p>
                  <p className="mt-1 text-slate-600">{item}</p>
                </div>
              ))}
            </div>
          )}
    </article>
  );
}

function StatusBlock({ icon, label, value, hint, tone = "slate" }) {
  const toneMeta = {
    slate: "border-blue-100/80 bg-white/90 text-[#07114a]",
    cyan: "border-cyan-100 bg-cyan-50/80 text-cyan-950",
    amber: "border-red-100 bg-red-50/80 text-red-950",
    emerald: "border-emerald-100 bg-emerald-50/80 text-emerald-950"
  };
  return (
    <div className={cn("rounded-[1.35rem] border p-4 shadow-[0_16px_34px_-28px_rgba(42,83,164,0.34)] backdrop-blur-xl", toneMeta[tone] || toneMeta.slate)}>
      <div className="flex items-center gap-3">
        <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[linear-gradient(135deg,#0b72ff,#0b2fbf)] text-white shadow-[0_12px_24px_-14px_rgba(11,114,255,0.75)]">
          <AppIcon name={icon} className="h-[18px] w-[18px]" />
        </span>
        <div className="min-w-0">
          <p className="text-xs font-semibold text-slate-500">{label}</p>
          <p className="mt-1 truncate text-base font-black text-inherit">{value}</p>
        </div>
      </div>
      {hint && <p className="mt-3 text-xs leading-6 text-slate-500">{hint}</p>}
    </div>
  );
}

function OverviewInfoCard({ icon, label, value, hint, tone = "blue", children }) {
  const toneMeta = {
    blue: {
      panel: "border-blue-100 bg-[linear-gradient(135deg,#ffffff_0%,#eef6ff_100%)]",
      icon: "bg-[linear-gradient(135deg,#0b72ff,#0b2fbf)]",
      text: "text-[#0b72ff]",
      glow: "bg-blue-300/30"
    },
    red: {
      panel: "border-red-100 bg-[linear-gradient(135deg,#ffffff_0%,#fff0f3_100%)]",
      icon: "bg-[linear-gradient(135deg,#ff375b,#ff6a7f)]",
      text: "text-red-600",
      glow: "bg-red-300/30"
    },
    emerald: {
      panel: "border-emerald-100 bg-[linear-gradient(135deg,#ffffff_0%,#ecfff7_100%)]",
      icon: "bg-[linear-gradient(135deg,#04b86e,#50e6b8)]",
      text: "text-emerald-600",
      glow: "bg-emerald-300/30"
    },
    violet: {
      panel: "border-violet-100 bg-[linear-gradient(135deg,#ffffff_0%,#f4f1ff_100%)]",
      icon: "bg-[linear-gradient(135deg,#7c3aed,#8b5cf6)]",
      text: "text-violet-600",
      glow: "bg-violet-300/30"
    }
  };
  const current = toneMeta[tone] || toneMeta.blue;

  return (
    <article className={cn("relative min-h-[178px] overflow-hidden rounded-[1.35rem] border p-5 shadow-[0_18px_38px_-28px_rgba(42,83,164,0.36)]", current.panel)}>
      <div className={cn("absolute -right-8 -top-8 h-40 w-40 rounded-full blur-2xl", current.glow)} />
      <div className="relative z-10 flex items-start gap-4">
        <span className={cn("flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-white shadow-[0_14px_26px_-16px_rgba(11,47,191,0.8)]", current.icon)}>
          <AppIcon name={icon} className="h-6 w-6" />
        </span>
        <div className="min-w-0">
          <p className={cn("text-sm font-black", current.text)}>{label}</p>
          <p className="mt-2 text-2xl font-black leading-tight text-[#07114a]">{value}</p>
          {hint && <p className="mt-2 text-sm leading-6 text-slate-600">{hint}</p>}
        </div>
      </div>
      {children && <div className="relative z-10 mt-4">{children}</div>}
      <div className="absolute right-5 top-1/2 hidden -translate-y-1/2 text-blue-100/90 lg:block">
        <AppIcon name={icon} className="h-24 w-24" />
      </div>
    </article>
  );
}

function App() {
  const [activeNav, setActiveNav] = useState("安全总览");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loadingText, setLoadingText] = useState("");
  const [healthStatus, setHealthStatus] = useState(null);

  const [overview, setOverview] = useState(null);
  const [riskAnalysis, setRiskAnalysis] = useState({
    trend: [],
    risk_distribution: { 高: 0, 中: 0, 低: 0 },
    rectification: { 已整改: 0, 未整改: 0 }
  });
  const [deviceOverview, setDeviceOverview] = useState({
    updated_at: "",
    summary: {
      total_devices: 0,
      online_devices: 0,
      offline_devices: 0,
      alert_devices: 0,
      warning_devices: 0,
      active_alerts: 0,
      today_events: 0,
      open_work_orders: 0,
      coverage_score: 100
    },
    devices: [],
    sensor_readings: [],
    zones: [],
    alerts: [],
    rules: []
  });

  const [inspections, setInspections] = useState([]);
  const [workOrders, setWorkOrders] = useState([]);
  const [selectedInspectionId, setSelectedInspectionId] = useState(null);

  const [imageUploading, setImageUploading] = useState(false);
  const [imageRiskFilter, setImageRiskFilter] = useState("全部");
  const [imagePreviewUrl, setImagePreviewUrl] = useState("");
  const [imageSelectedFileName, setImageSelectedFileName] = useState("");
  const [imageActiveHazardKey, setImageActiveHazardKey] = useState(null);

  const [videoDetecting, setVideoDetecting] = useState(false);
  const [videoPreviewUrl, setVideoPreviewUrl] = useState("");
  const [videoSelectedFileName, setVideoSelectedFileName] = useState("");
  const [videoInspection, setVideoInspection] = useState(null);
  const [videoFrameEvents, setVideoFrameEvents] = useState([]);
  const [videoCurrentTime, setVideoCurrentTime] = useState(0);
  const [videoActiveHazardKey, setVideoActiveHazardKey] = useState(null);

  const [cameraRunning, setCameraRunning] = useState(false);
  const [cameraBusy, setCameraBusy] = useState(false);
  const [cameraInspectionId, setCameraInspectionId] = useState(null);
  const [cameraHazards, setCameraHazards] = useState([]);
  const [cameraScore, setCameraScore] = useState(100);
  const [cameraMessage, setCameraMessage] = useState("未启动");
  const [cameraFrameSize, setCameraFrameSize] = useState({ width: 1280, height: 720 });
  const [cameraPendingReviews, setCameraPendingReviews] = useState(0);
  const [cameraSceneSummary, setCameraSceneSummary] = useState("");
  const [cameraPriorityActions, setCameraPriorityActions] = useState([]);
  const [cameraLastUpdatedAt, setCameraLastUpdatedAt] = useState("");
  const [cameraLastError, setCameraLastError] = useState("");

  const [workOrderBusyId, setWorkOrderBusyId] = useState(null);
  const [reviewFiles, setReviewFiles] = useState({});

  const [reportLoading, setReportLoading] = useState(false);
  const [reportInspectionId, setReportInspectionId] = useState("");
  const [report, setReport] = useState(null);
  const [hazardAiBusyKey, setHazardAiBusyKey] = useState("");
  const [hazardRiskAssessment, setHazardRiskAssessment] = useState(null);
  const [hazardRectification, setHazardRectification] = useState(null);
  const [hazardKnowledge, setHazardKnowledge] = useState(null);

  const [voiceEnabled, setVoiceEnabled] = useState(true);
  const [aiBusyKey, setAiBusyKey] = useState("");
  const [aiInspectionId, setAiInspectionId] = useState("");
  const [multimodalReview, setMultimodalReview] = useState(null);
  const [sceneExplanation, setSceneExplanation] = useState(null);
  const [compareWorkOrderId, setCompareWorkOrderId] = useState("");
  const [compareResult, setCompareResult] = useState(null);
  const [riskForecast, setRiskForecast] = useState({ historical: [], forecast: [], signal: "平稳", summary: "" });
  const [assistantQuestion, setAssistantQuestion] = useState("");
  const [assistantHistory, setAssistantHistory] = useState([]);

  const imageInputRef = useRef(null);
  const videoInputRef = useRef(null);
  const cameraVideoRef = useRef(null);
  const cameraCanvasRef = useRef(null);
  const cameraStreamRef = useRef(null);
  const cameraTimerRef = useRef(null);
  const cameraInspectionIdRef = useRef(null);
  const cameraPendingRef = useRef(false);
  const spokenRef = useRef(null);
  const selectedInspection = useMemo(() => {
    if (!inspections.length) return null;
    if (selectedInspectionId) {
      const found = inspections.find((item) => item.id === selectedInspectionId);
      if (found) return found;
    }
    return inspections[0];
  }, [inspections, selectedInspectionId]);

  const aiInspection = useMemo(() => {
    if (!inspections.length) return null;
    const targetId = Number(aiInspectionId || selectedInspectionId || 0);
    if (targetId) {
      const found = inspections.find((item) => item.id === targetId);
      if (found) return found;
    }
    return inspections[0];
  }, [inspections, aiInspectionId, selectedInspectionId]);

  const compareableWorkOrders = useMemo(
    () => workOrders.filter((item) => Array.isArray(item.reviews) && item.reviews.length > 0),
    [workOrders]
  );

  const compareWorkOrder = useMemo(() => {
    if (!compareableWorkOrders.length) return null;
    const targetId = Number(compareWorkOrderId || 0);
    if (targetId) {
      const found = compareableWorkOrders.find((item) => item.id === targetId);
      if (found) return found;
    }
    return compareableWorkOrders[0];
  }, [compareableWorkOrders, compareWorkOrderId]);

  const imageInspection = useMemo(() => {
    if (!inspections.length) return null;
    if (selectedInspectionId) {
      const picked = inspections.find((item) => item.id === selectedInspectionId && isImageInspection(item));
      if (picked) return picked;
    }
    return inspections.find((item) => isImageInspection(item)) || null;
  }, [inspections, selectedInspectionId]);

  const imageHazards = useMemo(() => filterHazards(imageInspection?.hazards || [], imageRiskFilter), [imageInspection, imageRiskFilter]);
  const imageHazardSummary = useMemo(() => summarizeHazards(imageInspection?.hazards || []), [imageInspection]);
  const isImagePendingPreview = imageUploading && Boolean(imagePreviewUrl);
  const imageDisplayUrl = isImagePendingPreview
    ? imagePreviewUrl
    : imageInspection?.image_path
      ? toAssetUrl(imageInspection.image_path)
      : imagePreviewUrl;
  const imageDisplayHazards = isImagePendingPreview ? [] : imageHazards;
  const imageFocusHazard = useMemo(() => {
    const source = imageInspection?.hazards || [];
    if (!source.length) return null;
    return source.find((item) => item.boxKey === imageActiveHazardKey) || source[0];
  }, [imageInspection, imageActiveHazardKey]);

  const videoCurrentHazards = useMemo(() => {
    if (!videoInspection) return [];
    if (!videoFrameEvents.length) return videoInspection.hazards || [];
    const hazards = findHazardsByTime(videoFrameEvents, videoCurrentTime);
    return hazards.length ? hazards : videoInspection.hazards || [];
  }, [videoInspection, videoFrameEvents, videoCurrentTime]);
  const isVideoPendingPreview = videoDetecting && Boolean(videoPreviewUrl);
  const videoDisplayUrl = isVideoPendingPreview
    ? videoPreviewUrl
    : videoInspection?.image_path
      ? toAssetUrl(videoInspection.image_path)
      : videoPreviewUrl;
  const videoDisplayHazards = isVideoPendingPreview ? [] : videoCurrentHazards;

  const overviewScore = Number(overview?.environment_score ?? selectedInspection?.safety_score ?? 100);
  const averageScore = Number(overview?.average_score ?? 100).toFixed(1);

  const allHazards = useMemo(() => inspections.flatMap((item) => item.hazards || []), [inspections]);
  const allHazardSummary = useMemo(() => summarizeHazards(allHazards), [allHazards]);
  const cameraHazardSummary = useMemo(() => summarizeHazards(cameraHazards), [cameraHazards]);
  const cameraTopHazard = useMemo(() => {
    if (!cameraHazards.length) return null;
    return [...cameraHazards].sort((a, b) => {
      const riskDiff = riskWeight(b.risk_level) - riskWeight(a.risk_level);
      if (riskDiff !== 0) return riskDiff;
      const scoreDiff = Number(b.risk_score || 0) - Number(a.risk_score || 0);
      if (scoreDiff !== 0) return scoreDiff;
      return Number(b.confidence || 0) - Number(a.confidence || 0);
    })[0];
  }, [cameraHazards]);
  const workOrderSummary = useMemo(() => summarizeWorkOrders(workOrders), [workOrders]);
  const deviceSummary = deviceOverview?.summary || {};

  const alertHazards = useMemo(() => {
    if (activeNav === "视频巡检" && cameraRunning) return cameraHazards;
    if (activeNav === "视频巡检" && videoCurrentHazards.length) return videoCurrentHazards;
    if (activeNav === "图片巡检" && imageInspection?.hazards?.length) return imageInspection.hazards;
    return selectedInspection?.hazards || [];
  }, [activeNav, cameraRunning, cameraHazards, videoCurrentHazards, imageInspection, selectedInspection]);

  const hasHighRiskNow = useMemo(() => alertHazards.some((item) => normalizeRiskLevel(item.risk_level) === "高"), [alertHazards]);
  const pipelineStatus = healthStatus?.engine_status || null;
  const doubaoStatus = healthStatus?.doubao_status || null;
  const latestVlmReview = useMemo(() => findLatestVlmReview(inspections, alertHazards), [inspections, alertHazards]);
  const activeNavMeta = PAGE_META[activeNav] || PAGE_META.安全总览;
  const systemTone = error ? "amber" : loadingText ? "cyan" : hasHighRiskNow ? "amber" : "emerald";
  const systemValue = loadingText || error || message || "系统运行稳定";
  const systemHint = error
    ? "当前有流程错误，请先处理异常后继续巡检。"
    : loadingText
      ? "系统正在处理请求，状态会在完成后自动刷新。"
      : hasHighRiskNow
        ? "当前视图存在高风险隐患，建议优先推进整改闭环。"
        : "系统已完成数据同步，可以继续上传、巡检或生成报告。";
  const reviewStatus = vlmReviewStatus(latestVlmReview);

  const riskTrendOption = useMemo(() => {
    const trend = riskAnalysis?.trend || [];
    return {
      tooltip: { trigger: "axis" },
      grid: { left: 46, right: 16, top: 42, bottom: 36 },
      xAxis: {
        type: "category",
        data: trend.map((item) => item.date),
        axisLabel: { color: "#607089" }
      },
      yAxis: {
        type: "value",
        axisLabel: { color: "#607089" },
        splitLine: { lineStyle: { color: "rgba(148,163,184,0.2)" } }
      },
      series: [
        {
          type: "line",
          data: trend.map((item) => item.count),
          smooth: true,
          symbolSize: 8,
          lineStyle: { width: 3, color: "#189df8" },
          areaStyle: { color: "rgba(24,157,248,0.18)" }
        }
      ]
    };
  }, [riskAnalysis]);

  const riskPieOption = useMemo(() => {
    const dist = riskAnalysis?.risk_distribution || { 高: 0, 中: 0, 低: 0 };
    return {
      tooltip: { trigger: "item" },
      legend: { bottom: 8, textStyle: { color: "#475569" } },
      series: [
        {
          type: "pie",
          radius: ["42%", "72%"],
          center: ["50%", "46%"],
          data: [
            { value: dist.高 || 0, name: "高风险", itemStyle: { color: "#ef4444" } },
            { value: dist.中 || 0, name: "中风险", itemStyle: { color: "#f59e0b" } },
            { value: dist.低 || 0, name: "低风险", itemStyle: { color: "#22c55e" } }
          ],
          label: { color: "#334155" }
        }
      ]
    };
  }, [riskAnalysis]);

  const rectificationBarOption = useMemo(() => {
    const rect = riskAnalysis?.rectification || { 已整改: 0, 未整改: 0 };
    return {
      tooltip: { trigger: "axis" },
      grid: { left: 46, right: 16, top: 32, bottom: 32 },
      xAxis: {
        type: "category",
        data: ["已整改", "未整改"],
        axisLabel: { color: "#607089" }
      },
      yAxis: {
        type: "value",
        axisLabel: { color: "#607089" },
        splitLine: { lineStyle: { color: "rgba(148,163,184,0.2)" } }
      },
      series: [
        {
          type: "bar",
          data: [
            { value: rect.已整改 || 0, itemStyle: { color: "#22c55e" } },
            { value: rect.未整改 || 0, itemStyle: { color: "#f97316" } }
          ],
          barWidth: "44%",
          showBackground: true,
          backgroundStyle: { color: "rgba(148,163,184,0.12)" }
        }
      ]
    };
  }, [riskAnalysis]);

  const riskForecastOption = useMemo(() => {
    const historical = riskForecast?.historical || [];
    const forecast = riskForecast?.forecast || [];
    const historyDates = historical.map((item) => item.date);
    const forecastDates = forecast.map((item) => item.date);
    const dates = [...historyDates, ...forecastDates];
    const historySeries = [...historical.map((item) => item.count), ...forecastDates.map(() => null)];
    const forecastSeries = [...historyDates.map(() => null), ...forecast.map((item) => item.count)];

    return {
      tooltip: { trigger: "axis" },
      legend: { top: 8, textStyle: { color: "#475569" } },
      grid: { left: 46, right: 16, top: 52, bottom: 32 },
      xAxis: {
        type: "category",
        data: dates,
        axisLabel: { color: "#607089" }
      },
      yAxis: {
        type: "value",
        axisLabel: { color: "#607089" },
        splitLine: { lineStyle: { color: "rgba(148,163,184,0.2)" } }
      },
      series: [
        {
          name: "历史隐患数",
          type: "line",
          smooth: true,
          symbolSize: 7,
          data: historySeries,
          lineStyle: { width: 3, color: "#0f766e" },
          itemStyle: { color: "#0f766e" },
          areaStyle: { color: "rgba(15,118,110,0.12)" }
        },
        {
          name: "预测隐患数",
          type: "line",
          smooth: true,
          symbolSize: 7,
          data: forecastSeries,
          lineStyle: { width: 3, type: "dashed", color: "#f97316" },
          itemStyle: { color: "#f97316" }
        }
      ]
    };
  }, [riskForecast]);

  async function loadAllData() {
    setLoadingText("正在加载系统数据...");
    try {
      const [overviewData, riskData, inspectionsData, workOrdersData, forecastData, healthData, deviceData] = await Promise.all([
        api.getOverview(),
        api.getRiskAnalysis(7),
        api.listInspections(),
        api.listWorkOrders(),
        api.getRiskForecast(7, 3),
        api.getHealth().catch(() => null),
        api.getDeviceOverview().catch(() => null)
      ]);

      const normalizedInspections = (inspectionsData || []).map((item) => decorateInspection(item));
      setOverview(overviewData);
      setRiskAnalysis(riskData || { trend: [], risk_distribution: { 高: 0, 中: 0, 低: 0 }, rectification: { 已整改: 0, 未整改: 0 } });
      setRiskForecast(forecastData || { historical: [], forecast: [], signal: "平稳", summary: "" });
      setInspections(normalizedInspections);
      setWorkOrders(workOrdersData || []);
      setHealthStatus(healthData);
      if (deviceData) setDeviceOverview(deviceData);

      if (normalizedInspections.length) {
        setSelectedInspectionId((prev) => {
          if (prev && normalizedInspections.some((item) => item.id === prev)) return prev;
          return normalizedInspections[0].id;
        });
      } else {
        setSelectedInspectionId(null);
      }

      if (normalizedInspections.length) {
        setAiInspectionId((prev) => {
          if (prev && normalizedInspections.some((item) => item.id === Number(prev))) return prev;
          return String(normalizedInspections[0].id);
        });
      } else {
        setAiInspectionId("");
      }

      const comparableOrders = (workOrdersData || []).filter((item) => item?.reviews?.length);
      if (comparableOrders.length) {
        setCompareWorkOrderId((prev) => {
          if (prev && comparableOrders.some((item) => item.id === Number(prev))) return prev;
          return String(comparableOrders[0].id);
        });
      } else {
        setCompareWorkOrderId("");
      }

      setMessage("数据加载完成");
      setError("");
    } catch (err) {
      setError(err.message || "加载失败");
    } finally {
      setLoadingText("");
    }
  }

  async function refreshSummary() {
    try {
      const [overviewData, riskData, workOrdersData, forecastData, healthData, deviceData] = await Promise.all([
        api.getOverview(),
        api.getRiskAnalysis(7),
        api.listWorkOrders(),
        api.getRiskForecast(7, 3),
        api.getHealth().catch(() => null),
        api.getDeviceOverview().catch(() => null)
      ]);
      setOverview(overviewData);
      setRiskAnalysis(riskData || { trend: [], risk_distribution: { 高: 0, 中: 0, 低: 0 }, rectification: { 已整改: 0, 未整改: 0 } });
      setWorkOrders(workOrdersData || []);
      setRiskForecast(forecastData || { historical: [], forecast: [], signal: "平稳", summary: "" });
      setHealthStatus(healthData);
      if (deviceData) setDeviceOverview(deviceData);
    } catch {
      // 次要刷新失败不打断主流程
    }
  }

  async function refreshRecords() {
    const [inspectionsData, workOrdersData] = await Promise.all([
      api.listInspections(),
      api.listWorkOrders()
    ]);
    setInspections((inspectionsData || []).map((item) => decorateInspection(item)));
    setWorkOrders(workOrdersData || []);
  }

  useEffect(() => {
    loadAllData();
    return () => {
      stopCamera();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    return () => {
      if (imagePreviewUrl) {
        URL.revokeObjectURL(imagePreviewUrl);
      }
    };
  }, [imagePreviewUrl]);

  useEffect(() => {
    return () => {
      if (videoPreviewUrl) {
        URL.revokeObjectURL(videoPreviewUrl);
      }
    };
  }, [videoPreviewUrl]);

  useEffect(() => {
    if (!voiceEnabled || !hasHighRiskNow || !alertHazards.length) return;
    const topHazard = [...alertHazards].sort((a, b) => riskWeight(b.risk_level) - riskWeight(a.risk_level))[0];
    const speechKey = `${activeNav}-${selectedInspection?.id || "none"}-${hazardName(topHazard)}`;
    if (spokenRef.current === speechKey) return;
    spokenRef.current = speechKey;

    if (typeof window !== "undefined" && window.speechSynthesis) {
      const msg = new SpeechSynthesisUtterance("检测到高风险隐患，请及时整改。");
      msg.lang = "zh-CN";
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(msg);
    }
  }, [voiceEnabled, hasHighRiskNow, alertHazards, activeNav, selectedInspection]);

  useEffect(() => {
    if (!imageHazards.length) {
      setImageActiveHazardKey(null);
      return;
    }
    setImageActiveHazardKey((prev) => prev || pickTopHazardKey(imageHazards));
  }, [imageHazards]);

  useEffect(() => {
    if (!videoCurrentHazards.length) {
      setVideoActiveHazardKey(null);
      return;
    }
    setVideoActiveHazardKey((prev) => prev || pickTopHazardKey(videoCurrentHazards));
  }, [videoCurrentHazards]);

  useEffect(() => {
    if (!aiInspection && inspections.length) {
      setAiInspectionId(String(inspections[0].id));
    }
  }, [aiInspection, inspections]);

  useEffect(() => {
    if (!compareWorkOrder && compareableWorkOrders.length) {
      setCompareWorkOrderId(String(compareableWorkOrders[0].id));
    }
  }, [compareWorkOrder, compareableWorkOrders]);

  useEffect(() => {
    if (!imageFocusHazard) {
      setHazardRiskAssessment(null);
      setHazardRectification(null);
      setHazardKnowledge(null);
      return;
    }

    setHazardRiskAssessment((prev) =>
      prev && prev.hazard_id === imageFocusHazard.id
        ? prev
        : {
            hazard_id: imageFocusHazard.id,
            hazard_type: hazardName(imageFocusHazard),
            risk_level: imageFocusHazard.risk_level,
            risk_reason: ""
          }
    );
    setHazardRectification((prev) =>
      prev && prev.hazard_id === imageFocusHazard.id
        ? prev
        : {
            hazard_id: imageFocusHazard.id,
            hazard_type: hazardName(imageFocusHazard),
            risk_level: imageFocusHazard.risk_level,
            scene_description: imageFocusHazard.scene_description || imageFocusHazard.location || "现场区域",
            suggestion: imageFocusHazard.suggestion || "",
            measures: splitSuggestionText(imageFocusHazard.suggestion)
          }
    );
    setHazardKnowledge(null);
  }, [imageFocusHazard]);

  async function processImageFile(file) {
    if (!file) return;
    if (!isSupportedUpload(file, "image")) {
      setError("请选择 jpg / png / webp 等图片文件");
      return;
    }

    const preview = URL.createObjectURL(file);
    setImagePreviewUrl(preview);
    setImageSelectedFileName(file.name);
    setImageActiveHazardKey(null);

    setImageUploading(true);
    setLoadingText("正在执行图片巡检...");
    setError("");

    try {
      const result = decorateInspection(await api.detectImage(file));
      setInspections((prev) => mergeInspection(prev, result));
      setSelectedInspectionId(result.id);
      setImageRiskFilter("全部");
      setImageActiveHazardKey(pickTopHazardKey(result.hazards || []));
      if (result?.latest_report) {
        setReport(result.latest_report);
        setReportInspectionId(String(result.id));
      }
      setImagePreviewUrl("");
      void refreshSummary();
      setMessage(
        `图片巡检完成，共识别 ${result.hazards?.length || 0} 项隐患${
          result?.latest_report ? "，AI报告已同步生成" : "，AI报告可按需生成"
        }`
      );
    } catch (err) {
      setError(err.message || "图片巡检失败");
    } finally {
      setImageUploading(false);
      setLoadingText("");
      if (imageInputRef.current) {
        imageInputRef.current.value = "";
      }
    }
  }

  async function handleImageFileChange(event) {
    const file = event.target.files?.[0];
    await processImageFile(file);
  }

  async function processVideoFile(file) {
    if (!file) return;
    if (!isSupportedUpload(file, "video")) {
      setError("请选择 mp4 / mov / webm 等视频文件");
      return;
    }

    const preview = URL.createObjectURL(file);
    setVideoPreviewUrl(preview);
    setVideoSelectedFileName(file.name);
    setVideoInspection(null);
    setVideoFrameEvents([]);
    setVideoCurrentTime(0);
    setVideoActiveHazardKey(null);

    setVideoDetecting(true);
    setLoadingText("正在执行视频巡检...");
    setError("");

    try {
      const result = await api.detectVideo(file);
      const inspection = decorateInspection(result.inspection);
      const events = (result.video_result?.frame_events || [])
        .map((item, idx) => ({
          ...item,
          hazards: decorateHazards(item.hazards || []).map((hazard) => ({
            ...hazard,
            boxKey: `${inspection.id}-frame-${idx}-${hazard.boxKey}`
          }))
        }))
        .sort((a, b) => Number(a.timestamp || 0) - Number(b.timestamp || 0));

      setVideoInspection(inspection);
      setVideoFrameEvents(events);
      setVideoCurrentTime(0);
      setVideoActiveHazardKey(pickTopHazardKey(inspection.hazards || []));
      setVideoPreviewUrl("");
      if (result?.latest_report) {
        setReport(result.latest_report);
        setReportInspectionId(String(inspection.id));
      }

      setInspections((prev) => mergeInspection(prev, inspection));
      setSelectedInspectionId(inspection.id);
      void refreshSummary();
      setMessage(
        `视频巡检完成，共识别 ${inspection.hazards?.length || 0} 项隐患${
          result?.latest_report ? "，AI报告已同步生成" : "，AI报告可按需生成"
        }`
      );
    } catch (err) {
      setError(err.message || "视频巡检失败");
    } finally {
      setVideoDetecting(false);
      setLoadingText("");
      if (videoInputRef.current) {
        videoInputRef.current.value = "";
      }
    }
  }

  async function handleVideoFileChange(event) {
    const file = event.target.files?.[0];
    await processVideoFile(file);
  }

  async function startCamera() {
    if (cameraRunning || cameraBusy) return;

    setCameraBusy(true);
    setError("");
    setCameraMessage("正在申请摄像头权限...");
    setCameraHazards([]);
    setCameraScore(100);
    setCameraPendingReviews(0);
    setCameraSceneSummary("");
    setCameraPriorityActions([]);
    setCameraLastUpdatedAt("");
    setCameraLastError("");
    cameraInspectionIdRef.current = null;
    setCameraInspectionId(null);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      cameraStreamRef.current = stream;

      if (cameraVideoRef.current) {
        cameraVideoRef.current.srcObject = stream;
        await cameraVideoRef.current.play();
      }

      setCameraRunning(true);
      setCameraMessage("实时巡检中（YOLO快速检测 + 豆包异步复核）");

      cameraTimerRef.current = window.setInterval(async () => {
        if (cameraPendingRef.current || !cameraVideoRef.current || !cameraCanvasRef.current) return;
        const videoEl = cameraVideoRef.current;
        if (!videoEl.videoWidth || !videoEl.videoHeight) return;

        cameraPendingRef.current = true;
        try {
          const canvas = cameraCanvasRef.current;
          const maxSide = 960;
          const scale = Math.min(1, maxSide / Math.max(videoEl.videoWidth, videoEl.videoHeight));
          canvas.width = Math.max(1, Math.round(videoEl.videoWidth * scale));
          canvas.height = Math.max(1, Math.round(videoEl.videoHeight * scale));
          const ctx = canvas.getContext("2d");
          if (!ctx) return;
          ctx.drawImage(videoEl, 0, 0, canvas.width, canvas.height);

          const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.72));
          if (!blob) return;
          const frameFile = new File([blob], "realtime.jpg", { type: "image/jpeg" });
          const data = await api.detectRealtimeFrame(frameFile, {
            inspection_id: cameraInspectionIdRef.current,
            location: "摄像头巡检区域"
          });

          if (data?.inspection_id) {
            cameraInspectionIdRef.current = data.inspection_id;
            setCameraInspectionId(data.inspection_id);
          }

          const hazards = decorateHazards(data?.hazards || []);
          const summary = summarizeHazards(hazards);
          setCameraHazards(hazards);
          setCameraFrameSize({
            width: Number(data?.image_width || canvas.width || 1280),
            height: Number(data?.image_height || canvas.height || 720)
          });
          setCameraScore(Number(data?.safety_score ?? 100));
          setCameraPendingReviews(Number(data?.pending_reviews ?? 0));
          setCameraSceneSummary(data?.scene_summary || "");
          setCameraPriorityActions(Array.isArray(data?.priority_actions) ? data.priority_actions : []);
          setCameraLastUpdatedAt(data?.timestamp || new Date().toISOString());
          setCameraLastError("");
          if (hazards.length) {
            setCameraMessage(`实时发现 ${hazards.length} 项风险：高 ${summary.high} / 中 ${summary.medium} / 低 ${summary.low}`);
          } else if (Number(data?.pending_reviews ?? 0) > 0) {
            setCameraMessage(`快速检测完成，豆包复核中（待处理 ${Number(data?.pending_reviews ?? 0)}）`);
          } else {
            setCameraMessage("实时巡检中，当前未识别到明确风险");
          }

          if (data?.inspection_id) {
            setSelectedInspectionId(data.inspection_id);
          }
        } catch (err) {
          const reason = err.message || "实时帧检测失败";
          setCameraLastError(reason);
          setCameraMessage(`检测异常，正在重试：${reason}`);
        } finally {
          cameraPendingRef.current = false;
        }
      }, 500);
    } catch (err) {
      setError(err.message || "无法启动摄像头");
      setCameraMessage("摄像头启动失败");
      stopCamera();
    } finally {
      setCameraBusy(false);
    }
  }

  function stopCamera() {
    if (cameraTimerRef.current) {
      window.clearInterval(cameraTimerRef.current);
      cameraTimerRef.current = null;
    }

    if (cameraVideoRef.current) {
      cameraVideoRef.current.pause();
      cameraVideoRef.current.srcObject = null;
    }

    if (cameraStreamRef.current) {
      cameraStreamRef.current.getTracks().forEach((track) => track.stop());
      cameraStreamRef.current = null;
    }

    cameraPendingRef.current = false;
    cameraInspectionIdRef.current = null;
    setCameraRunning(false);
    setCameraInspectionId(null);
    setCameraHazards([]);
    setCameraScore(100);
    setCameraFrameSize({ width: 1280, height: 720 });
    setCameraPendingReviews(0);
    setCameraSceneSummary("");
    setCameraPriorityActions([]);
    setCameraLastUpdatedAt("");
    setCameraLastError("");
    setCameraMessage("未启动");
  }

  async function handleClearInspections() {
    const ok = window.confirm("确认清空全部巡检记录吗？该操作不可恢复。");
    if (!ok) return;

    setLoadingText("正在清空巡检记录...");
    setError("");

    try {
      const res = await api.clearInspections();
      setInspections([]);
      setWorkOrders([]);
      setSelectedInspectionId(null);
      setVideoInspection(null);
      setVideoFrameEvents([]);
      setVideoCurrentTime(0);
      setVideoPreviewUrl("");
      setVideoSelectedFileName("");
      setImagePreviewUrl("");
      setImageSelectedFileName("");
      setImageRiskFilter("全部");
      setImageActiveHazardKey(null);
      setVideoActiveHazardKey(null);
      setReport(null);
      setReportInspectionId("");
      stopCamera();
      await refreshSummary();
      setMessage(res?.message || "巡检记录已清空");
    } catch (err) {
      setError(err.message || "清空失败");
    } finally {
      setLoadingText("");
    }
  }

  async function handleStartWorkOrder(orderId) {
    setWorkOrderBusyId(orderId);
    setError("");
    try {
      await api.startWorkOrder(orderId);
      const orders = await api.listWorkOrders();
      setWorkOrders(orders || []);
      await refreshSummary();
      setMessage(`工单 #${orderId} 已标记为整改中`);
    } catch (err) {
      setError(err.message || "更新工单失败");
    } finally {
      setWorkOrderBusyId(null);
    }
  }

  function setReviewFile(orderId, file) {
    if (file && !isSupportedUpload(file, "image")) {
      setError("整改复核仅支持图片文件");
      return;
    }
    if (file) setError("");
    setReviewFiles((prev) => ({ ...prev, [orderId]: file || null }));
  }

  async function handleSubmitReview(orderId) {
    const file = reviewFiles[orderId];
    if (!file) {
      setError("请先选择整改后图片");
      return;
    }

    setWorkOrderBusyId(orderId);
    setError("");
    try {
      await api.submitReview(orderId, file);
      const [orders, inspectionsData] = await Promise.all([api.listWorkOrders(), api.listInspections()]);
      setWorkOrders(orders || []);
      setInspections((inspectionsData || []).map((item) => decorateInspection(item)));
      await refreshSummary();
      setReviewFiles((prev) => ({ ...prev, [orderId]: null }));
      setMessage(`工单 #${orderId} 复核完成`);
    } catch (err) {
      setError(err.message || "提交复核失败");
    } finally {
      setWorkOrderBusyId(null);
    }
  }

  async function handleGenerateReport() {
    const targetId = Number(reportInspectionId || selectedInspection?.id || 0);
    if (!targetId) {
      setError("请先选择巡检记录");
      return;
    }

    setReportLoading(true);
    setError("");
    try {
      const reportData = await api.generateReport(targetId);
      setReport(reportData);
      setMessage(`报告 #${reportData.id} 生成完成`);
    } catch (err) {
      setError(err.message || "生成报告失败");
    } finally {
      setReportLoading(false);
    }
  }

  async function handleAssessActiveHazardRisk() {
    if (!imageFocusHazard?.id) {
      setError("请先选择图片巡检中的隐患");
      return;
    }

    setHazardAiBusyKey("risk");
    setError("");
    try {
      const data = await api.getHazardRiskAssessment(imageFocusHazard.id);
      setHazardRiskAssessment(data);
      await Promise.all([refreshRecords(), refreshSummary()]);
      setMessage(`隐患 #${imageFocusHazard.id} 风险等级已由 AI 更新`);
    } catch (err) {
      setError(err.message || "AI风险等级判断失败");
    } finally {
      setHazardAiBusyKey("");
    }
  }

  async function handleRefreshActiveHazardSuggestion() {
    if (!imageFocusHazard?.id) {
      setError("请先选择图片巡检中的隐患");
      return;
    }

    setHazardAiBusyKey("suggestion");
    setError("");
    try {
      const data = await api.getHazardRectificationSuggestion(imageFocusHazard.id);
      setHazardRectification(data);
      await Promise.all([refreshRecords(), refreshSummary()]);
      setMessage(`隐患 #${imageFocusHazard.id} 的 AI整改建议已更新`);
    } catch (err) {
      setError(err.message || "AI整改建议生成失败");
    } finally {
      setHazardAiBusyKey("");
    }
  }

  async function handleExplainActiveHazardRisk() {
    if (!imageFocusHazard?.id) {
      setError("请先选择图片巡检中的隐患");
      return;
    }

    setHazardAiBusyKey("knowledge");
    setError("");
    try {
      const data = await api.getHazardKnowledgeExplanation(imageFocusHazard.id);
      setHazardKnowledge(data);
      setMessage(`隐患 #${imageFocusHazard.id} 的风险解释已生成`);
    } catch (err) {
      setError(err.message || "风险解释生成失败");
    } finally {
      setHazardAiBusyKey("");
    }
  }

  function speakText(text) {
    if (!voiceEnabled || !text || typeof window === "undefined" || !window.speechSynthesis) return;
    const msg = new SpeechSynthesisUtterance(text);
    msg.lang = "zh-CN";
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(msg);
  }

  async function handleRunMultimodalReview() {
    const targetId = Number(aiInspectionId || aiInspection?.id || 0);
    if (!targetId) {
      setError("请先选择巡检记录");
      return;
    }

    setAiBusyKey("multimodal");
    setError("");
    try {
      const data = await api.runMultimodalReview(targetId);
      setMultimodalReview(data);
      setMessage(`巡检 #${targetId} 的多模态复核已完成`);
    } catch (err) {
      setError(err.message || "多模态复核失败");
    } finally {
      setAiBusyKey("");
    }
  }

  async function handleGenerateSceneExplanation() {
    const targetId = Number(aiInspectionId || aiInspection?.id || 0);
    if (!targetId) {
      setError("请先选择巡检记录");
      return;
    }

    setAiBusyKey("scene");
    setError("");
    try {
      const data = await api.getSceneExplanation(targetId);
      setSceneExplanation(data);
      speakText(data?.spoken_brief);
      setMessage(`巡检 #${targetId} 的场景解释已生成`);
    } catch (err) {
      setError(err.message || "场景解释生成失败");
    } finally {
      setAiBusyKey("");
    }
  }

  async function handleCompareRectification() {
    const targetId = Number(compareWorkOrderId || compareWorkOrder?.id || 0);
    if (!targetId) {
      setError("请先选择已复核的整改工单");
      return;
    }

    setAiBusyKey("compare");
    setError("");
    try {
      const data = await api.compareRectification(targetId);
      setCompareResult(data);
      setMessage(`工单 #${targetId} 的整改前后对比已完成`);
    } catch (err) {
      setError(err.message || "整改前后对比失败");
    } finally {
      setAiBusyKey("");
    }
  }

  async function handleLoadRiskForecast() {
    setAiBusyKey("forecast");
    setError("");
    try {
      const data = await api.getRiskForecast(7, 3);
      setRiskForecast(data || { historical: [], forecast: [], signal: "平稳", summary: "" });
      setMessage("风险趋势预测已更新");
    } catch (err) {
      setError(err.message || "趋势预测失败");
    } finally {
      setAiBusyKey("");
    }
  }

  async function handleAskAssistant() {
    const question = assistantQuestion.trim();
    if (!question) {
      setError("请输入要咨询的问题");
      return;
    }

    setAiBusyKey("assistant");
    setError("");
    try {
      const data = await api.askSafetyAssistant({
        question,
        inspection_id: aiInspection?.id || undefined,
        work_order_id: compareWorkOrder?.id || undefined
      });
      setAssistantHistory((prev) => [
        {
          id: `${Date.now()}-user`,
          role: "user",
          content: question
        },
        {
          id: `${Date.now()}-assistant`,
          role: "assistant",
          content: data?.answer || "暂无回答",
          references: data?.references || [],
          followUp: data?.follow_up || []
        },
        ...prev
      ]);
      setAssistantQuestion("");
      setMessage("AI安全问答已返回结果");
    } catch (err) {
      setError(err.message || "AI问答失败");
    } finally {
      setAiBusyKey("");
    }
  }
  function renderOverviewPage() {
    return (
      <section className="space-y-6">
        <div className="grid gap-5 md:grid-cols-2 2xl:grid-cols-4">
          <MetricCard icon="scan" tone="blue" label="巡检批次数" value={overview?.today_inspection_count ?? 0} hint="当天已完成的巡检批次数量" />
          <MetricCard icon="alert" tone="amber" label="新增隐患总数" value={overview?.today_hazard_count ?? 0} hint="用于快速感知风险压力" />
          <MetricCard icon="check" tone="emerald" label="整改率" value={formatPercent(overview?.rectification_rate)} hint="已完成整改工单占比。" />
          <MetricCard icon="shield" tone="slate" label="环境安全评分" value={`${overviewScore} / 100`} hint={`均值 ${averageScore} · 总隐患 ${allHazardSummary.total}`} />
        </div>

        <div className="grid items-start gap-6 2xl:grid-cols-[minmax(0,1fr)_minmax(520px,0.95fr)]">
          <SectionCard
            title="最近巡检记录"
            subtitle={`工单总数 ${workOrderSummary.total}，已整改 ${workOrderSummary.completed}，整改中 ${workOrderSummary.inProgress}`}
            action={
              <div className="flex flex-wrap items-center gap-3">
                <span className="rounded-full border border-blue-200 bg-blue-50 px-4 py-2 text-sm font-black text-[#0b72ff]">
                  共 {inspections.length} 条记录
                </span>
                <button
                  type="button"
                  onClick={handleClearInspections}
                  className="inline-flex items-center gap-2 rounded-full border border-red-200 bg-red-50 px-4 py-2 text-sm font-black text-red-600 shadow-[0_12px_24px_-18px_rgba(239,68,68,0.8)] hover:bg-red-100"
                >
                  <AppIcon name="alert" className="h-4 w-4" />
                  清空记录
                </button>
                <button type="button" className="inline-flex items-center gap-2 rounded-full border border-blue-200 bg-white px-4 py-2 text-sm font-black text-[#0b72ff] shadow-[0_12px_24px_-18px_rgba(42,83,164,0.6)] hover:bg-blue-50">
                  查看全部记录
                  <span className="text-lg leading-none">→</span>
                </button>
              </div>
            }
          >
            {inspections.length ? (
              <div className="overflow-x-auto">
                <table className="min-w-full text-left text-sm">
                  <thead>
                    <tr className="bg-blue-50/70 text-xs font-black text-slate-500">
                      <th className="rounded-l-2xl px-6 py-4">巡检ID</th>
                      <th className="px-5 py-4">类型</th>
                      <th className="px-5 py-4">时间</th>
                      <th className="px-5 py-4">隐患数</th>
                      <th className="px-5 py-4">评分</th>
                      <th className="px-5 py-4">状态</th>
                      <th className="rounded-r-2xl px-5 py-4 text-center">操作</th>
                    </tr>
                  </thead>
                  <tbody>
                    {inspections.slice(0, 5).map((item) => {
                      const itemRisk = (item.hazards || []).some((hazard) => normalizeRiskLevel(hazard.risk_level) === "高");
                      const scoreValue = Number(item.safety_score ?? 100);
                      return (
                        <tr
                          key={item.id}
                          className={cn(
                            "cursor-pointer border-b border-slate-100 hover:bg-blue-50/50",
                            selectedInspectionId === item.id ? "bg-blue-50/70" : ""
                          )}
                          onClick={() => {
                            setSelectedInspectionId(item.id);
                            setReportInspectionId(String(item.id));
                          }}
                        >
                          <td className="border-l-4 border-[#0b72ff] px-6 py-5 text-2xl font-black text-[#07114a]">#{item.id}</td>
                          <td className="px-5 py-5">
                            <span className={cn("inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm font-black", MEDIA_META[item.media_type] || "border-slate-200 bg-slate-50 text-slate-700")}>
                              <AppIcon name={item.media_type === "视频巡检" ? "video" : "image"} className="h-4 w-4" />
                              {item.media_type}
                            </span>
                          </td>
                          <td className="px-5 py-5 text-[#07114a]">
                            <div className="flex items-center gap-3">
                              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-white text-[#0b72ff] shadow-sm">
                                <AppIcon name="pulse" className="h-4 w-4" />
                              </span>
                              <div>
                                <p className="font-semibold">{formatTime(item.created_at)}</p>
                                <p className="text-xs text-slate-500">刚刚</p>
                              </div>
                            </div>
                          </td>
                          <td className="px-5 py-5">
                            <div className="flex items-center gap-2">
                              <span className="text-2xl font-black text-[#07114a]">{item.hazards?.length || 0}</span>
                              <span className="flex items-end gap-0.5">
                                {[1, 2, 3, 4, 5].map((bar) => (
                                  <span key={bar} className="w-1.5 rounded-full bg-red-200" style={{ height: `${8 + bar * 3}px` }} />
                                ))}
                              </span>
                            </div>
                          </td>
                          <td className="px-5 py-5">
                            <div className="flex items-center gap-3">
                              <span className="text-2xl font-black text-[#07114a]">{scoreValue}</span>
                              <span
                                className="relative h-9 w-9 rounded-full"
                                style={{ background: `conic-gradient(#ff8a00 ${Math.max(0, Math.min(100, scoreValue))}%, #e5edf8 0)` }}
                              >
                                <span className="absolute inset-1.5 rounded-full bg-white" />
                              </span>
                            </div>
                          </td>
                          <td className="px-5 py-5">
                            <span className={cn("inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm font-black", itemRisk ? RISK_META.高.badge : "border-emerald-200 bg-emerald-50 text-emerald-700")}>
                              <AppIcon name={itemRisk ? "alert" : "check"} className="h-4 w-4" />
                              {itemRisk ? "高风险" : "已复核"}
                            </span>
                          </td>
                          <td className="px-5 py-5">
                            <div className="flex justify-center gap-3">
                              <button
                                type="button"
                                onClick={(event) => {
                                  event.stopPropagation();
                                  setSelectedInspectionId(item.id);
                                }}
                                className="flex h-11 w-11 items-center justify-center rounded-full border border-blue-100 bg-white text-[#0b72ff] shadow-[0_10px_20px_-14px_rgba(42,83,164,0.7)] hover:bg-blue-50"
                              >
                                <AppIcon name="screen" className="h-5 w-5" />
                              </button>
                              <button
                                type="button"
                                onClick={(event) => event.stopPropagation()}
                                className="flex h-11 w-11 items-center justify-center rounded-full border border-blue-100 bg-white text-[#0b72ff] shadow-[0_10px_20px_-14px_rgba(42,83,164,0.7)] hover:bg-blue-50"
                              >
                                <AppIcon name="upload" className="h-5 w-5" />
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
                <div className="mt-5 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-500">
                  <span>共 {Math.min(inspections.length, 5)} 条记录</span>
                  <div className="flex items-center gap-2">
                    <button type="button" className="flex h-8 w-8 items-center justify-center rounded-lg border border-blue-100 bg-white text-blue-300">‹</button>
                    <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0b72ff] font-black text-white shadow-[0_12px_20px_-14px_rgba(11,114,255,0.8)]">1</span>
                    <button type="button" className="flex h-8 w-8 items-center justify-center rounded-lg border border-blue-100 bg-white text-blue-300">›</button>
                  </div>
                  <button type="button" className="rounded-xl border border-blue-100 bg-white px-4 py-2 font-semibold text-[#07114a]">10 条/页⌄</button>
                </div>
              </div>
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-10 text-center text-sm text-slate-500">暂无巡检记录。</div>
            )}
          </SectionCard>

          <div className="grid gap-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <OverviewInfoCard
                icon="pulse"
                tone={systemTone === "amber" ? "red" : "blue"}
                label="系统状态"
                value={systemValue}
                hint={systemHint}
              >
                <div className="flex items-center gap-2 text-sm font-black text-emerald-600">
                  <AppIcon name="check" className="h-5 w-5" />
                  数据加载完成
                </div>
              </OverviewInfoCard>
              <OverviewInfoCard
                icon="chip"
                tone={doubaoStatus?.enabled ? "emerald" : "blue"}
                label="豆包视觉"
                value={doubaoStatus?.enabled ? "已启用" : "未启用"}
                hint={doubaoStatus?.model || `识别模式：${pipelineStatus?.mode || "hybrid"}`}
              />
              <OverviewInfoCard
                icon="spark"
                tone="blue"
                label="最近一次复核"
                value={latestVlmReview ? latestVlmReview.riskType : "暂无记录"}
                hint={latestVlmReview ? latestVlmReview.source : "等待复核记录"}
              >
                {latestVlmReview && (
                  <div className="inline-flex rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-sm font-black text-amber-700">
                    {reviewStatus.label}
                  </div>
                )}
              </OverviewInfoCard>
              <OverviewInfoCard
                icon="workflow"
                tone="blue"
                label="工单闭环"
                value={`${workOrderSummary.completed} / ${workOrderSummary.total}`}
                hint="已整改 / 总数"
              >
                <div className="h-3 overflow-hidden rounded-full bg-blue-100">
                  <div
                    className="h-full rounded-full bg-[linear-gradient(90deg,#5b8cff,#0b72ff)]"
                    style={{ width: `${workOrderSummary.total ? Math.round((workOrderSummary.completed / workOrderSummary.total) * 100) : 0}%` }}
                  />
                </div>
                <div className="mt-3 grid grid-cols-3 gap-3 text-sm">
                  <span className="font-black text-orange-500">待整改 {workOrderSummary.pending}</span>
                  <span className="font-black text-blue-500">整改中 {workOrderSummary.inProgress}</span>
                  <span className="font-black text-emerald-500">已整改 {workOrderSummary.completed}</span>
                </div>
              </OverviewInfoCard>
            </div>

            <div className="grid items-start gap-5 lg:grid-cols-2 2xl:grid-cols-2">
              <SectionCard title="隐患趋势（近7天）" subtitle="隐患数与高风险变化。">
                <EchartsPanel option={riskTrendOption} height={285} />
              </SectionCard>
              <SectionCard title="隐患类型分布" subtitle={`总隐患 ${allHazardSummary.total || 0}`}>
                <EchartsPanel option={riskPieOption} height={285} />
              </SectionCard>
            </div>
          </div>
        </div>
      </section>
    );
  }

  function renderImagePage() {
    const focusHazard = imageFocusHazard || imageDisplayHazards[0] || null;
    const focusRiskLevel = normalizeRiskLevel(focusHazard?.risk_level) || "中";
    const historyHazards = imageDisplayHazards.length
      ? imageDisplayHazards
      : [
          { type: "电线杂乱", risk_level: "中", risk_score: 73, created_at: selectedInspection?.created_at },
          { type: "电源裸露", risk_level: "高", risk_score: 92, created_at: selectedInspection?.created_at },
          { type: "插线板过载", risk_level: "中", risk_score: 65, created_at: selectedInspection?.created_at }
        ];
    const caseCards = [
      { title: "电线杂乱", level: "中", score: 72, action: "整改后" },
      { title: "液体靠近电源", level: "高", score: 91, action: "整改后" },
      { title: "插线板过载", level: "中", score: 65, action: "整改后" }
    ];

    return (
      <section className="space-y-6">
        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(430px,0.9fr)]">
          <div className="space-y-6">
            <SectionCard title="图片巡检" subtitle="上传环境照片，AI 自动识别隐患并标注检测框。">
              <input
                ref={imageInputRef}
                type="file"
                accept="image/*,.png,.jpg,.jpeg,.webp,.bmp,.gif"
                onChange={(event) => processImageFile(event.target.files?.[0])}
                className="sr-only"
              />
              <button
                type="button"
                onClick={() => {
                  if (!imageUploading && imageInputRef.current) {
                    imageInputRef.current.value = "";
                    imageInputRef.current.click();
                  }
                }}
                disabled={imageUploading}
                className="flex min-h-[172px] w-full flex-col items-center justify-center rounded-[1.25rem] border border-dashed border-blue-200 bg-[linear-gradient(180deg,#fbfdff,#f4f8ff)] px-6 py-8 text-center shadow-inner disabled:cursor-not-allowed disabled:opacity-70"
              >
                <span className="flex h-12 w-12 items-center justify-center rounded-full bg-blue-50 text-[#0b72ff]">
                  <AppIcon name="upload" className="h-7 w-7" />
                </span>
                <span className="mt-3 text-base font-black text-[#07114a]">{imageUploading ? "图片识别中..." : "点击或拖拽上传图片"}</span>
                <span className="mt-2 text-xs font-medium leading-5 text-slate-500">支持 jpg / png / webp，最大 10MB</span>
                <span className="mt-4 rounded-xl bg-[#0b72ff] px-5 py-2 text-sm font-black text-white shadow-[0_12px_22px_-14px_rgba(11,114,255,0.75)]">
                  选择图片
                </span>
              </button>
              <div className="mt-4 flex flex-wrap items-center gap-3 text-sm text-slate-500">
                <span>当前文件：</span>
                <span className="rounded-full border border-slate-200 bg-white px-3 py-1 font-medium text-slate-600">{imageSelectedFileName || "未选择文件"}</span>
              </div>
              <p className="mt-3 text-sm leading-6 text-slate-500">也可以通过文件拖拽到这里，系统会自动预览并启动识别。</p>
            </SectionCard>

            <SectionCard
              title={`预览图（${focusHazard ? `${hazardName(focusHazard)}_${RISK_META[focusRiskLevel]?.label || "中风险"} ${formatRiskScore(focusHazard.risk_score)}分` : "等待上传" }）`}
              action={
                <button
                  type="button"
                  onClick={() => imageInputRef.current?.click()}
                  className="rounded-full border border-blue-200 bg-blue-50 px-4 py-2 text-sm font-black text-[#0b72ff] hover:bg-blue-100"
                >
                  重新识别
                </button>
              }
            >
              {imageDisplayUrl ? (
                <div className="space-y-3">
                  <div className="relative overflow-hidden rounded-[1.15rem] border border-blue-100 bg-slate-100">
                    <img src={imageDisplayUrl} alt="巡检图片" className="block max-h-[430px] w-full object-contain" />
                    {imageInspection && !isImagePendingPreview && (
                      <BoundingBoxOverlay
                        width={imageInspection.image_width || 1280}
                        height={imageInspection.image_height || 720}
                        boxes={imageDisplayHazards}
                        activeKey={imageActiveHazardKey}
                      />
                    )}
                    {isImagePendingPreview && (
                      <div className="absolute inset-x-4 top-4 rounded-full border border-sky-200 bg-white/90 px-3 py-2 text-xs font-medium text-sky-700 shadow-sm backdrop-blur">
                        已加载本地图片，正在执行隐患识别...
                      </div>
                    )}
                  </div>

                  <div className="flex items-center gap-3 rounded-[1rem] border border-blue-100 bg-white px-3 py-2">
                    {[0, 1, 2, 3].map((idx) => (
                      <button
                        key={idx}
                        type="button"
                        className={cn(
                          "h-14 w-20 overflow-hidden rounded-lg border bg-slate-100",
                          idx === 0 ? "border-[#0b72ff] ring-2 ring-blue-100" : "border-slate-200"
                        )}
                      >
                        <img src={imageDisplayUrl} alt="" className="h-full w-full object-cover" />
                      </button>
                    ))}
                    <span className="ml-auto text-xs font-medium text-slate-500">共 5 张 | 1 / 5</span>
                  </div>
                </div>
              ) : (
                <div className="rounded-[1.15rem] border border-dashed border-blue-200 bg-blue-50/50 px-4 py-16 text-center text-sm text-slate-500">
                  上传图片后在这里显示预览图和检测框结果。
                </div>
              )}
            </SectionCard>

            <SectionCard title="相似案例参考" action={<button className="text-sm font-black text-[#0b72ff]" type="button">更多案例</button>}>
              <div className="grid gap-4 md:grid-cols-3">
                {caseCards.map((item, idx) => (
                  <article key={item.title} className="rounded-[1rem] border border-blue-100 bg-white p-3 shadow-[0_12px_24px_-22px_rgba(42,83,164,0.4)]">
                    <p className="font-black text-[#07114a]">{item.title}</p>
                    <span className={cn("mt-1 inline-flex rounded-md border px-2 py-0.5 text-xs font-semibold", RISK_META[item.level]?.badge || RISK_META.中.badge)}>
                      {RISK_META[item.level]?.label || "中风险"}
                    </span>
                    <p className="mt-1 text-xs text-slate-500">风险分 {item.score}</p>
                    <div className="mt-3 h-24 overflow-hidden rounded-lg bg-slate-100">
                      {imageDisplayUrl ? <img src={imageDisplayUrl} alt="" className="h-full w-full object-cover" /> : null}
                    </div>
                    <p className="mt-2 text-right text-xs font-black text-emerald-600">{item.action}</p>
                  </article>
                ))}
              </div>
            </SectionCard>
          </div>

          <div className="space-y-6">
            <SectionCard title="识别详情" subtitle="显示隐患类型、风险等级、置信度与AI复核依据。">
              {isImagePendingPreview ? (
                <div className="rounded-[1.2rem] border border-dashed border-sky-200 bg-sky-50/70 px-4 py-10 text-center text-sm text-sky-700">
                  图片已载入，AI 正在分析，请稍候...
                </div>
              ) : focusHazard ? (
                <article className="rounded-[1.2rem] border border-blue-100 bg-white p-5 shadow-[0_16px_30px_-26px_rgba(42,83,164,0.35)]">
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-xl font-black text-[#07114a]">{hazardName(focusHazard)}</h3>
                        <span className={cn("rounded-md border px-2 py-0.5 text-xs font-semibold", RISK_META[focusRiskLevel]?.badge || RISK_META.中.badge)}>
                          {RISK_META[focusRiskLevel]?.label || "中风险"}
                        </span>
                        {focusHazard.governance_priority && <span className="rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">{focusHazard.governance_priority}</span>}
                      </div>
                      <p className="mt-4 text-sm leading-7 text-slate-700">{focusHazard.description || "实时画面中存在多条线缆交叉或集中堆叠，可能造成绊倒、绝缘磨损或短路风险。"}</p>
                    </div>
                    <div className="grid shrink-0 gap-3">
                      <div className="w-36 rounded-2xl border border-blue-100 bg-slate-50 px-4 py-3 text-right">
                        <p className="text-xs text-slate-500">风险分</p>
                        <p className="mt-1 text-2xl font-black text-[#07114a]">{formatRiskScore(focusHazard.risk_score)}</p>
                      </div>
                      <div className="w-36 rounded-2xl border border-blue-100 bg-slate-50 px-4 py-3 text-right">
                        <p className="text-xs text-slate-500">置信度</p>
                        <p className="mt-1 text-base font-semibold text-slate-700">{formatConfidence(focusHazard.confidence)}</p>
                      </div>
                    </div>
                  </div>

                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-1 text-xs text-slate-600">置信度 {formatConfidence(focusHazard.confidence)}</span>
                    <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-1 text-xs text-slate-700">风险分 {formatRiskScore(focusHazard.risk_score)}</span>
                    <span className="rounded-full border border-cyan-200 bg-cyan-50 px-2.5 py-1 text-xs text-cyan-700">场景画像 校园通用场景</span>
                  </div>

                  <p className="mt-4 rounded-2xl border border-indigo-100 bg-indigo-50/80 px-4 py-3 text-sm font-semibold leading-7 text-indigo-950">
                    {focusHazard.governance_summary || `校园通用场景场景下，${hazardName(focusHazard)} 当前综合风险分 ${formatRiskScore(focusHazard.risk_score)}/100，建议优先推进处置。`}
                  </p>
                  <p className="mt-4 text-sm leading-7 text-slate-700">整改建议：{focusHazard.suggestion || "使用线槽或扎带规范布线；避免拖地和交叉缠绕；检查绝缘层磨损情况"}</p>
                  <p className="mt-3 text-xs leading-6 text-slate-500">复核方式：{focusHazard.validator || "YOLO快速检测"}</p>
                </article>
              ) : (
                <div className="rounded-[1.2rem] border border-dashed border-slate-300 bg-slate-50 px-4 py-10 text-center text-sm text-slate-500">
                  当前没有识别到隐患。
                </div>
              )}
            </SectionCard>

            <SectionCard title="历史识别记录">
              <div className="space-y-3">
                {historyHazards.slice(0, 3).map((item, idx) => {
                  const level = normalizeRiskLevel(item.risk_level) || "中";
                  return (
                    <div key={`${hazardName(item)}-${idx}`} className="grid grid-cols-[minmax(0,1fr)_80px_70px_150px] items-center gap-3 rounded-xl px-3 py-2 text-sm">
                      <span className="font-black text-[#07114a]">{hazardName(item)}</span>
                      <span className={cn("justify-self-start rounded-md border px-2 py-0.5 text-xs font-semibold", RISK_META[level]?.badge || RISK_META.中.badge)}>{RISK_META[level]?.label || "中风险"}</span>
                      <span className="font-semibold text-[#07114a]">{formatRiskScore(item.risk_score)}分</span>
                      <span className="text-right text-slate-500">{formatTime(item.created_at || selectedInspection?.created_at)}</span>
                    </div>
                  );
                })}
                <button type="button" className="mx-auto mt-4 block text-sm font-black text-[#0b72ff]">查看全部</button>
              </div>
            </SectionCard>

            <SectionCard title="AI 智能建议" subtitle="基于隐患类型，AI 生成个性化整改建议和预防措施。">
              <div className="grid gap-4 sm:grid-cols-3">
                {[
                  ["规范布线", "使用线槽/扎带整理线缆，避免交叉缠绕。"],
                  ["远离液体", "保持电源设备与液体容器至少 1 米距离。"],
                  ["定期检查", "每周检查一次电源设备和线路状态。"]
                ].map(([title, text]) => (
                  <div key={title} className="rounded-[1rem] border border-blue-100 bg-blue-50/60 p-4">
                    <p className="font-black text-[#0b72ff]">{title}</p>
                    <p className="mt-2 text-xs leading-6 text-slate-600">{text}</p>
                  </div>
                ))}
              </div>
            </SectionCard>
          </div>
        </div>
      </section>
    );
  }

  function renderVideoPage() {
    const cameraTopRiskLevel = normalizeRiskLevel(cameraTopHazard?.risk_level) || (cameraHazards.length ? "中" : "低");
    const cameraRiskTone =
      cameraHazardSummary.high > 0
        ? "border-red-200 bg-red-50 text-red-700"
        : cameraHazardSummary.medium > 0
          ? "border-amber-200 bg-amber-50 text-amber-700"
          : "border-emerald-200 bg-emerald-50 text-emerald-700";
    const cameraPanelTone = cameraLastError
      ? "border-amber-200 bg-amber-50/70"
      : cameraHazards.length
        ? "border-red-100 bg-gradient-to-b from-white to-red-50/35"
        : "border-white/75 bg-white/78";

    return (
      <section className="space-y-6">
        <SectionCard title="视频巡检" subtitle="支持视频文件巡检与摄像头实时巡检（2帧/秒）。">
          <div className="grid items-start gap-5 xl:grid-cols-2">
            <UploadDropzone
              inputRef={videoInputRef}
              kind="video"
              accept="video/*,.mp4,.mov,.avi,.mkv,.webm,.m4v"
              title="视频文件巡检"
              subtitle="选中视频后立即显示本地预览，后台按抽样帧快速分析并返回检测框。"
              buttonText="选择视频"
              selectedFileName={videoSelectedFileName}
              busy={videoDetecting}
              busyText="视频分析中"
              tone="violet"
              onFile={processVideoFile}
            />

            <div className={cn("rounded-2xl border p-5 shadow-[0_18px_42px_-38px_rgba(15,23,42,0.48)]", cameraPanelTone)}>
              <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
                <div>
                  <p className="text-sm font-semibold text-slate-950">摄像头实时巡检</p>
                  <p className="mt-1 text-xs leading-5 text-slate-500">
                    {cameraLastUpdatedAt ? `最近反馈：${formatTime(cameraLastUpdatedAt)}` : "等待实时风险反馈。"}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={cameraRunning ? stopCamera : startCamera}
                  disabled={cameraBusy}
                  className={cn(
                    "inline-flex shrink-0 items-center justify-center rounded-full px-4 py-2 text-sm font-medium text-white",
                    cameraRunning ? "bg-red-500 hover:bg-red-600" : "bg-emerald-600 hover:bg-emerald-700",
                    cameraBusy ? "cursor-not-allowed opacity-60" : ""
                  )}
                >
                  {cameraBusy ? "连接中..." : cameraRunning ? "停止摄像头巡检" : "启动摄像头巡检"}
                </button>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-2">
                <span className={cn("rounded-full border px-2.5 py-1 text-xs font-medium", cameraRiskTone)}>
                  实时风险：{cameraHazardSummary.total} 项
                </span>
                <span className="rounded-full border border-red-200 bg-white px-2.5 py-1 text-xs text-red-700">高 {cameraHazardSummary.high}</span>
                <span className="rounded-full border border-amber-200 bg-white px-2.5 py-1 text-xs text-amber-700">中 {cameraHazardSummary.medium}</span>
                <span className="rounded-full border border-emerald-200 bg-white px-2.5 py-1 text-xs text-emerald-700">低 {cameraHazardSummary.low}</span>
                <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-1 text-xs text-slate-600">评分 {cameraScore} / 100</span>
                <span className="rounded-full border border-slate-200 bg-slate-100 px-2.5 py-1 text-xs text-slate-600">待复核 {cameraPendingReviews}</span>
                {cameraInspectionId && (
                  <span className="rounded-full border border-sky-200 bg-sky-50 px-2.5 py-1 text-xs text-sky-700">会话 #{cameraInspectionId}</span>
                )}
              </div>

              <div className="mt-4 relative overflow-hidden rounded-2xl border border-slate-200 bg-black">
                <video ref={cameraVideoRef} className="h-[300px] w-full object-contain" autoPlay muted playsInline />
                <canvas ref={cameraCanvasRef} className="hidden" />
                {cameraHazards.length > 0 && (
                  <BoundingBoxOverlay
                    width={cameraFrameSize.width}
                    height={cameraFrameSize.height}
                    boxes={cameraHazards}
                    activeKey={cameraTopHazard?.boxKey || null}
                  />
                )}
                {!cameraRunning && (
                  <div className="absolute inset-0 flex items-center justify-center bg-slate-950/70 px-4 text-center text-sm text-white">
                    摄像头未启动
                  </div>
                )}
                {cameraRunning && !cameraHazards.length && !cameraLastError && (
                  <div className="absolute left-4 top-4 rounded-full border border-emerald-200 bg-white/90 px-3 py-1.5 text-xs font-medium text-emerald-700 shadow-sm backdrop-blur">
                    当前未识别到明确风险
                  </div>
                )}
              </div>

              <div className="mt-4 grid gap-4 lg:grid-cols-[minmax(0,1fr)_260px]">
                <div className="rounded-2xl border border-slate-200 bg-white/90 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-slate-950">实时反馈</p>
                    <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-600">
                      {cameraMessage}
                    </span>
                  </div>
                  {cameraLastError ? (
                    <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-6 text-amber-800">
                      {cameraLastError}
                    </p>
                  ) : cameraTopHazard ? (
                    <div className="mt-3 space-y-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-base font-semibold text-slate-950">{hazardName(cameraTopHazard)}</p>
                        <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", RISK_META[cameraTopRiskLevel]?.badge || RISK_META.中.badge)}>
                          {RISK_META[cameraTopRiskLevel]?.label || "中风险"}
                        </span>
                        <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-600">
                          风险分 {formatRiskScore(cameraTopHazard.risk_score)}
                        </span>
                        <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs text-slate-600">
                          置信度 {formatConfidence(cameraTopHazard.confidence)}
                        </span>
                      </div>
                      <p className="text-sm leading-6 text-slate-600">{cameraTopHazard.description || cameraSceneSummary}</p>
                      {cameraTopHazard.suggestion && (
                        <p className="rounded-xl border border-sky-100 bg-sky-50 px-3 py-2 text-xs leading-6 text-sky-900">
                          建议：{cameraTopHazard.suggestion}
                        </p>
                      )}
                    </div>
                  ) : (
                    <p className="mt-3 text-sm leading-6 text-slate-500">{cameraRunning ? cameraSceneSummary || "持续采集中，暂无明确隐患。" : "摄像头尚未启动。"}</p>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white/90 p-4">
                  <p className="text-sm font-semibold text-slate-950">处置动作</p>
                  {cameraPriorityActions.length ? (
                    <div className="mt-3 space-y-2">
                      {cameraPriorityActions.slice(0, 3).map((item, idx) => (
                        <p key={`${item}-${idx}`} className="rounded-xl bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-600">
                          {item}
                        </p>
                      ))}
                    </div>
                  ) : (
                    <p className="mt-3 text-xs leading-6 text-slate-500">暂无处置动作。</p>
                  )}
                </div>
              </div>
            </div>
          </div>
        </SectionCard>

        <div className="grid items-start gap-6 xl:grid-cols-2">
          <SectionCard title="视频检测结果" subtitle="播放视频时会根据时间轴同步显示对应检测框。">
            {videoDisplayUrl ? (
              <div className="space-y-4">
                <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-black/5">
                  <video
                    controls
                    src={videoDisplayUrl}
                    className="max-h-[560px] w-full object-contain"
                    onTimeUpdate={(event) => setVideoCurrentTime(event.currentTarget.currentTime || 0)}
                  />
                  {videoInspection && !isVideoPendingPreview && (
                    <BoundingBoxOverlay
                      width={videoInspection.image_width || 1280}
                      height={videoInspection.image_height || 720}
                      boxes={videoDisplayHazards}
                      activeKey={videoActiveHazardKey}
                    />
                  )}
                  {isVideoPendingPreview && (
                    <div className="absolute inset-x-4 top-4 rounded-full border border-violet-200 bg-white/90 px-3 py-2 text-xs font-medium text-violet-700 shadow-sm backdrop-blur">
                      已加载本地视频，正在抽样分析...
                    </div>
                  )}
                </div>
                <p className="text-xs text-slate-500">
                  当前时间：{videoCurrentTime.toFixed(2)} 秒，当前帧隐患数：{videoDisplayHazards.length}
                </p>
              </div>
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-20 text-center text-slate-500">
                上传视频后在这里显示预览和检测结果。
              </div>
            )}
          </SectionCard>

          <SectionCard title="当前隐患列表" subtitle="右侧联动显示当前帧风险信息。">
            {isVideoPendingPreview ? (
              <div className="rounded-2xl border border-dashed border-violet-200 bg-violet-50/70 px-4 py-10 text-center text-sm text-violet-700">
                视频已载入，AI 正在快速抽样分析，请稍候...
              </div>
            ) : (
              <HazardList
                hazards={videoDisplayHazards}
                activeKey={videoActiveHazardKey}
                onHover={setVideoActiveHazardKey}
                onSelect={setVideoActiveHazardKey}
              />
            )}
          </SectionCard>
        </div>
      </section>
    );
  }

  function renderDevicePage() {
    const devices = deviceOverview?.devices || [];
    const sensors = deviceOverview?.sensor_readings || [];
    const zones = deviceOverview?.zones || [];
    const alerts = deviceOverview?.alerts || [];
    const rules = deviceOverview?.rules || [];
    const capabilityBlocks = [
      {
        title: "01 环境感知",
        text: "温湿度、VOC、CO2、烟雾指数联动风险判断，适配实验室环境越限预警。",
        points: ["温湿度传感器", "气体浓度探测", "消防烟雾识别"]
      },
      {
        title: "02 设备管控",
        text: "摄像头、门禁、温感摄像头和巡检机器人统一维护在线状态、健康度和关联风险。",
        points: ["监控摄像头", "门禁系统", "巡检机器人"]
      },
      {
        title: "03 人员行为感知",
        text: "对安全着装、违规行为和设备物品错位进行实时留痕，并推送到整改闭环。",
        points: ["安全着装识别", "违规行为检测", "设备物品状态识别"]
      }
    ];

    return (
      <section className="space-y-6">
        <div className="grid gap-5 md:grid-cols-2 2xl:grid-cols-4">
          <MetricCard icon="chip" tone="slate" label="接入设备" value={`${deviceSummary.online_devices || 0} / ${deviceSummary.total_devices || 0}`} hint={`离线 ${deviceSummary.offline_devices || 0}，关注 ${deviceSummary.warning_devices || 0}`} />
          <MetricCard icon="pulse" tone={deviceSummary.alert_devices ? "amber" : "emerald"} label="当前告警" value={deviceSummary.active_alerts || 0} hint={`设备告警 ${deviceSummary.alert_devices || 0}，今日事件 ${deviceSummary.today_events || 0}`} />
          <MetricCard icon="shield" tone="blue" label="覆盖评分" value={`${deviceSummary.coverage_score ?? 100} / 100`} hint="按在线率、设备告警和关注项综合计算。" />
          <MetricCard icon="workflow" tone="emerald" label="未闭环工单" value={deviceSummary.open_work_orders || 0} hint="设备告警与视觉隐患统一进入整改闭环。" />
        </div>

        <div className="grid gap-4 xl:grid-cols-3">
          {capabilityBlocks.map((item) => (
            <article key={item.title} className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-white/92 p-5 shadow-[0_18px_40px_-36px_rgba(15,23,42,0.5)] transition duration-300 hover:-translate-y-0.5">
              <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-slate-950 via-teal-500 to-transparent" />
              <p className="text-[0.7rem] uppercase text-[#0e1358]">{item.title}</p>
              <p className="mt-3 text-sm leading-7 text-slate-700">{item.text}</p>
              <div className="mt-4 flex flex-wrap gap-2">
                {item.points.map((point) => (
                  <span key={point} className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-600 group-hover:border-teal-200 group-hover:bg-teal-50/70">
                    {point}
                  </span>
                ))}
              </div>
            </article>
          ))}
        </div>

        <div className="grid items-start gap-6 xl:grid-cols-2">
          <SectionCard title="设备在线与联动状态" subtitle={`最近更新时间：${formatTime(deviceOverview?.updated_at)}`}>
            {devices.length ? (
              <div className="grid gap-3 lg:grid-cols-2">
                {devices.map((device) => (
                  <article key={device.id} className="relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-4 transition duration-300 hover:border-teal-200 hover:shadow-[0_20px_45px_-38px_rgba(15,23,42,0.55)]">
                    <div className={cn("absolute inset-y-0 left-0 w-1", device.status === "告警" ? "bg-red-500" : device.status === "关注" ? "bg-amber-400" : device.status === "离线" ? "bg-slate-400" : "bg-emerald-500")} />
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <p className="text-base font-semibold text-slate-950">{device.name}</p>
                        <p className="mt-1 text-xs text-slate-500">{device.id} · {device.type} · {device.location}</p>
                      </div>
                      <span className={cn("shrink-0 rounded-full border px-2 py-0.5 text-xs font-medium", DEVICE_STATUS_META[device.status] || DEVICE_STATUS_META.关注)}>
                        {device.status}
                      </span>
                    </div>

                    <div className="mt-4 grid gap-2 sm:grid-cols-3">
                      <div className="rounded-xl bg-slate-50 px-3 py-2">
                        <p className="text-[0.68rem] uppercase text-slate-500">健康度</p>
                        <p className="mt-1 text-xl font-semibold text-slate-950">{device.health}%</p>
                      </div>
                      <div className="rounded-xl bg-slate-50 px-3 py-2">
                        <p className="text-[0.68rem] uppercase text-slate-500">关联风险</p>
                        <p className="mt-1 text-xl font-semibold text-slate-950">{device.linked_risk_count}</p>
                      </div>
                      <div className="rounded-xl bg-slate-50 px-3 py-2">
                        <p className="text-[0.68rem] uppercase text-slate-500">{device.primary_metric}</p>
                        <p className="mt-1 text-xl font-semibold text-slate-950">{formatSensorValue(device.primary_value, device.primary_unit)}</p>
                      </div>
                    </div>

                    <div className="mt-4 flex flex-wrap gap-2">
                      {(device.capabilities || []).map((item) => (
                        <span key={item} className="rounded-full border border-sky-100 bg-sky-50 px-2.5 py-1 text-xs text-sky-700">{item}</span>
                      ))}
                    </div>
                    <p className="mt-3 text-xs leading-6 text-slate-500">最近心跳：{formatTime(device.last_seen)}</p>
                    {device.latest_risk && (
                      <p className="mt-2 rounded-xl border border-amber-100 bg-amber-50/70 px-3 py-2 text-xs leading-6 text-amber-800">
                        最近关联：{device.latest_risk.type} · {device.latest_risk.level}风险 · {device.latest_risk.location || "未知区域"}
                      </p>
                    )}
                  </article>
                ))}
              </div>
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-12 text-center text-sm text-slate-500">暂无设备态势数据。</div>
            )}
          </SectionCard>

          <div className="space-y-6">
            <SectionCard title="传感器读数" subtitle="按实验室安全阈值标记正常、关注、告警。">
              <div className="space-y-3">
                {sensors.map((sensor) => (
                  <div key={sensor.key} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-[0_14px_30px_-28px_rgba(15,23,42,0.45)]">
                    <div className="flex items-center justify-between gap-3">
                      <div>
                        <p className="text-sm font-medium text-slate-900">{sensor.name}</p>
                        <p className="mt-1 text-xs text-slate-500">阈值 {formatSensorValue(sensor.threshold, sensor.unit)}</p>
                      </div>
                      <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", DEVICE_STATUS_META[sensor.status] || DEVICE_STATUS_META.关注)}>
                        {sensor.status}
                      </span>
                    </div>
                    <div className="mt-3 flex items-end justify-between gap-3">
                      <p className="text-3xl font-semibold text-slate-950">{formatSensorValue(sensor.value, sensor.unit)}</p>
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className={cn("h-2 rounded-full transition-all duration-700", sensor.status === "告警" ? "bg-red-500" : sensor.status === "关注" ? "bg-amber-400" : "bg-emerald-500")}
                          style={{ width: `${Math.min(100, Math.max(8, (Number(sensor.value || 0) / Math.max(Number(sensor.threshold || 1), 1)) * 72))}%` }}
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </SectionCard>

            <SectionCard title="主动告警" subtitle="由传感器越限、设备异常和视觉高风险事件汇聚。">
              {alerts.length ? (
                <div className="space-y-3">
                  {alerts.map((alert) => (
                    <article key={alert.id} className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                      <div className="flex items-center justify-between gap-3">
                        <p className="text-sm font-semibold text-slate-950">{alert.title}</p>
                        <span className={cn("rounded-full border px-2 py-0.5 text-xs", RISK_META[alert.level]?.badge || RISK_META.中.badge)}>
                          {alert.level}风险
                        </span>
                      </div>
                      <p className="mt-2 text-xs leading-6 text-slate-600">{alert.detail}</p>
                      <p className="mt-2 text-xs leading-6 text-slate-500">处置：{alert.action}</p>
                    </article>
                  ))}
                </div>
              ) : (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-10 text-center text-sm text-slate-500">当前无主动告警。</div>
              )}
            </SectionCard>
          </div>
        </div>

        <div className="grid items-start gap-6 xl:grid-cols-2">
          <SectionCard title="区域风险热区" subtitle="按区域汇总设备事件、视觉识别与整改压力。">
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {zones.map((zone) => (
                <article key={zone.name} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-base font-semibold text-slate-950">{zone.name}</p>
                      <p className="mt-1 text-xs text-slate-500">重点：{zone.focus}</p>
                    </div>
                    <span className={cn("rounded-full border px-2 py-0.5 text-xs", zone.risk_score >= 70 ? RISK_META.高.badge : zone.risk_score >= 45 ? RISK_META.中.badge : RISK_META.低.badge)}>
                      {zone.risk_score}分
                    </span>
                  </div>
                  <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
                    <div className="rounded-xl bg-slate-50 px-3 py-2">
                      <p className="text-xs text-slate-500">隐患数</p>
                      <p className="mt-1 font-semibold text-slate-900">{zone.hazard_count}</p>
                    </div>
                    <div className="rounded-xl bg-slate-50 px-3 py-2">
                      <p className="text-xs text-slate-500">高风险</p>
                      <p className="mt-1 font-semibold text-slate-900">{zone.high_count}</p>
                    </div>
                  </div>
                  <div className="mt-4 h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={cn("h-full rounded-full", zone.risk_score >= 70 ? "bg-red-500" : zone.risk_score >= 45 ? "bg-amber-400" : "bg-emerald-500")}
                      style={{ width: `${Math.max(8, Math.min(100, Number(zone.risk_score || 0)))}%` }}
                    />
                  </div>
                </article>
              ))}
            </div>
          </SectionCard>

          <SectionCard title="联动规则" subtitle="把开源 AI-CCTV 项目的实时日志、告警与快照思路落到当前闭环流程。">
            <div className="space-y-3">
              {rules.map((rule) => (
                <article key={rule.name} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <p className="text-sm font-semibold text-slate-950">{rule.name}</p>
                  <p className="mt-2 text-xs leading-6 text-slate-600">触发：{rule.condition}</p>
                  <p className="mt-1 text-xs leading-6 text-slate-500">动作：{rule.action}</p>
                </article>
              ))}
            </div>
          </SectionCard>
        </div>
      </section>
    );
  }

  function renderWorkOrderPage() {
    return (
      <section className="space-y-6">
          <SectionCard title="整改工单" subtitle="每条隐患自动创建工单，并给出量化风险、治理优先级与复核闭环证据。">
          {workOrders.length ? (
            <div className="grid gap-4 lg:grid-cols-2">
              {workOrders.map((order) => (
                <article key={order.id} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-base font-semibold text-slate-900">{order.title}</p>
                    <span className={cn("rounded-full border px-2 py-0.5 text-xs font-medium", WORK_ORDER_META[order.status] || "border-slate-200 bg-slate-100 text-slate-700")}>
                      {order.status}
                    </span>
                  </div>

                  <div className="mt-3 space-y-1 text-sm text-slate-600">
                    <p>隐患类型：{order.hazard_type}</p>
                    <p>风险等级：{order.risk_level}</p>
                    <p>风险分：{formatRiskScore(order.risk_score)}</p>
                    {order.governance_priority && <p>治理优先级：{order.governance_priority}</p>}
                    {order.scene_profile?.name && <p>场景画像：{order.scene_profile.name}</p>}
                    <p>置信度：{formatConfidence(order.confidence)}</p>
                    <p>创建时间：{formatTime(order.created_at)}</p>
                    <p>已持续：{order.elapsed_hours ?? 0} 小时</p>
                    {order.suggestion && <p className="pt-1">整改建议：{order.suggestion}</p>}
                  </div>

                  {order.evidence_items?.length > 0 && (
                    <div className="mt-3 rounded-xl border border-indigo-100 bg-indigo-50/60 p-3 text-xs text-indigo-900">
                      <p className="font-medium">量化证据</p>
                      {order.evidence_items.slice(0, 3).map((item, idx) => (
                        <p key={`${item}-${idx}`} className="mt-1">{idx + 1}. {item}</p>
                      ))}
                    </div>
                  )}

                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleStartWorkOrder(order.id)}
                      disabled={workOrderBusyId === order.id || order.status === "整改中"}
                      className="rounded-full bg-sky-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                    >
                      标记整改中
                    </button>

                    <label className="inline-flex min-w-[220px] cursor-pointer items-center justify-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:border-sky-200 hover:bg-sky-50">
                      <AppIcon name="image" className="h-3.5 w-3.5" />
                      {reviewFiles[order.id]?.name || "选择复核图片"}
                      <input
                        type="file"
                        accept="image/*,.png,.jpg,.jpeg,.webp,.bmp,.gif"
                        onChange={(event) => setReviewFile(order.id, event.target.files?.[0] || null)}
                        className="sr-only"
                      />
                    </label>

                    <button
                      type="button"
                      onClick={() => handleSubmitReview(order.id)}
                      disabled={workOrderBusyId === order.id}
                      className="rounded-full bg-[#0e1358] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1b2385] disabled:cursor-not-allowed disabled:bg-slate-300"
                    >
                      提交复核
                    </button>
                  </div>

                  {order.reviews?.length > 0 && (
                    <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
                      <p className="font-medium text-slate-700">最近复核</p>
                      <p className="mt-1">结果：{order.reviews[0].is_success ? "通过" : "未通过"}</p>
                      <p className="mt-1">说明：{order.reviews[0].reason}</p>
                      <p className="mt-1">时间：{formatTime(order.reviews[0].created_at)}</p>
                    </div>
                  )}
                </article>
              ))}
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-10 text-center text-sm text-slate-500">暂无整改工单。</div>
          )}
        </SectionCard>
      </section>
    );
  }

  function renderRiskPage() {
    return (
      <section className="space-y-6">
        <SectionCard title="风险趋势图" subtitle="最近7天隐患数量变化。">
          <EchartsPanel option={riskTrendOption} height={320} />
        </SectionCard>

        <div className="grid items-start gap-6 lg:grid-cols-2">
          <SectionCard title="风险等级分布" subtitle="高/中/低风险占比。">
            <EchartsPanel option={riskPieOption} height={320} />
          </SectionCard>

          <SectionCard title="整改率" subtitle="已整改与未整改数量对比。">
            <EchartsPanel option={rectificationBarOption} height={320} />
          </SectionCard>
        </div>
      </section>
    );
  }

  function renderAIPage() {
    return (
      <section className="space-y-6">
        <SectionCard title="AI智能中枢" subtitle="基于场景画像、关系证据和闭环数据，执行二次复核、前后量化对比和安全问答。">
          <div className="grid items-start gap-5 xl:grid-cols-2">
            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                <p className="text-sm font-medium text-slate-700">当前巡检上下文</p>
                <select
                  value={aiInspectionId || aiInspection?.id || ""}
                  onChange={(event) => setAiInspectionId(event.target.value)}
                  className="mt-3 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-sky-500"
                >
                  <option value="">请选择巡检记录</option>
                  {inspections.map((item) => (
                    <option key={item.id} value={item.id}>
                      #{item.id} · {item.media_type} · {formatTime(item.created_at)}
                    </option>
                  ))}
                </select>
                <div className="mt-3 space-y-1 text-xs text-slate-600">
                  <p>隐患数：{aiInspection?.hazards?.length || 0}</p>
                  <p>安全评分：{aiInspection?.safety_score ?? 100} / 100</p>
                  <p>总风险分：{formatRiskScore(aiInspection?.total_risk_score)}</p>
                  <p>闭环压力：{formatRiskScore(aiInspection?.closure_pressure)}</p>
                  {aiInspection?.scene_profile?.name && <p>场景画像：{aiInspection.scene_profile.name}</p>}
                  <p>场景摘要：{aiInspection?.scene_summary || "暂无"}</p>
                </div>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                <p className="text-sm font-medium text-slate-700">整改对比上下文</p>
                <select
                  value={compareWorkOrderId || compareWorkOrder?.id || ""}
                  onChange={(event) => setCompareWorkOrderId(event.target.value)}
                  className="mt-3 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-sky-500"
                >
                  <option value="">请选择已复核工单</option>
                  {compareableWorkOrders.map((item) => (
                    <option key={item.id} value={item.id}>
                      #{item.id} · {item.hazard_type} · {item.status}
                    </option>
                  ))}
                </select>
                <div className="mt-3 space-y-1 text-xs text-slate-600">
                  <p>隐患类型：{compareWorkOrder?.hazard_type || "-"}</p>
                  <p>工单状态：{compareWorkOrder?.status || "-"}</p>
                  <p>风险分：{formatRiskScore(compareWorkOrder?.risk_score)}</p>
                  {compareWorkOrder?.governance_priority && <p>治理优先级：{compareWorkOrder.governance_priority}</p>}
                  <p>复核次数：{compareWorkOrder?.reviews?.length || 0}</p>
                </div>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-1 2xl:grid-cols-2">
              <button
                type="button"
                onClick={handleRunMultimodalReview}
                disabled={aiBusyKey === "multimodal" || !aiInspection}
                className="rounded-2xl bg-[#0e1358] px-4 py-3 text-sm font-medium text-white hover:bg-[#1b2385] disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {aiBusyKey === "multimodal" ? "复核中..." : "多模态二次复核"}
              </button>
              <button
                type="button"
                onClick={handleGenerateSceneExplanation}
                disabled={aiBusyKey === "scene" || !aiInspection}
                className="rounded-2xl bg-sky-600 px-4 py-3 text-sm font-medium text-white hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {aiBusyKey === "scene" ? "解释生成中..." : "AI场景解释"}
              </button>
              <button
                type="button"
                onClick={handleCompareRectification}
                disabled={aiBusyKey === "compare" || !compareWorkOrder}
                className="rounded-2xl bg-emerald-600 px-4 py-3 text-sm font-medium text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {aiBusyKey === "compare" ? "对比中..." : "整改前后智能对比"}
              </button>
              <button
                type="button"
                onClick={handleLoadRiskForecast}
                disabled={aiBusyKey === "forecast"}
                className="rounded-2xl bg-amber-500 px-4 py-3 text-sm font-medium text-white hover:bg-amber-600 disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {aiBusyKey === "forecast" ? "预测中..." : "风险趋势预测"}
              </button>
            </div>
          </div>
        </SectionCard>

        <div className="grid items-start gap-6 xl:grid-cols-2">
          <SectionCard title="多模态二次复核" subtitle="综合图片、检测框、评分与事件记录输出复核结论。">
            {multimodalReview ? (
              <div className="space-y-4">
                <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-full border border-sky-200 bg-sky-50 px-2.5 py-1 text-xs font-medium text-sky-700">
                      可信度：{multimodalReview.confidence_level || "规则复核"}
                    </span>
                    <span className="rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-600">
                      证据源：{(multimodalReview.evidence_sources || []).join(" / ") || "检测结果"}
                    </span>
                  </div>
                  <p className="mt-3 text-sm leading-7 text-slate-700">{multimodalReview.review_summary}</p>
                </div>

                <div>
                  <p className="mb-2 text-sm font-medium text-slate-700">确认隐患</p>
                  <HazardList hazards={multimodalReview.confirmed_hazards || []} />
                </div>

                <div className="rounded-2xl border border-dashed border-amber-200 bg-amber-50/70 p-4 text-sm text-amber-800">
                  <p className="font-medium">误报排查项</p>
                  <p className="mt-2">
                    {(multimodalReview.suspicious_hazards || []).length
                      ? (multimodalReview.suspicious_hazards || []).map((item) => hazardName(item)).join("、")
                      : "当前没有明显低置信度疑似误报。"}
                  </p>
                </div>
              </div>
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-12 text-center text-sm text-slate-500">
                选择巡检记录后执行多模态复核。
              </div>
            )}
          </SectionCard>

          <SectionCard title="AI场景解释" subtitle="解释当前现场风险链路、关注区域和播报词。">
            {sceneExplanation ? (
              <div className="space-y-4">
                <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                  <p className="text-sm leading-7 text-slate-700">{sceneExplanation.scene_overview}</p>
                </div>

                <div className="grid gap-4 md:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-white p-4">
                    <p className="text-sm font-medium text-slate-700">风险链路</p>
                    <div className="mt-3 space-y-2 text-sm text-slate-600">
                      {(sceneExplanation.risk_chain || []).length ? (
                        (sceneExplanation.risk_chain || []).map((item, idx) => (
                          <p key={`${item}-${idx}`}>{idx + 1}. {item}</p>
                        ))
                      ) : (
                        <p>当前没有明显风险链路。</p>
                      )}
                    </div>
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-4">
                    <p className="text-sm font-medium text-slate-700">优先关注区域</p>
                    <div className="mt-3 space-y-2 text-sm text-slate-600">
                      {(sceneExplanation.focus_areas || []).length ? (
                        (sceneExplanation.focus_areas || []).map((item, idx) => (
                          <p key={`${item}-${idx}`}>{idx + 1}. {item}</p>
                        ))
                      ) : (
                        <p>暂无优先关注区域。</p>
                      )}
                    </div>
                  </div>
                </div>

                <div className="rounded-2xl border border-sky-200 bg-sky-50/70 p-4 text-sm text-sky-800">
                  <p className="font-medium">播报词</p>
                  <p className="mt-2">{sceneExplanation.spoken_brief || "暂无播报词"}</p>
                </div>
              </div>
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-12 text-center text-sm text-slate-500">
                选择巡检记录后生成 AI 场景解释。
              </div>
            )}
          </SectionCard>
        </div>

        <div className="grid items-start gap-6 xl:grid-cols-2">
          <SectionCard title="整改前后智能对比" subtitle="基于整改前原始隐患与整改后复核图片，判断是否真正形成闭环。">
            {compareResult ? (
              <div className="space-y-4">
                <div className="grid gap-4 md:grid-cols-3">
                  <div className="rounded-2xl border border-slate-200 bg-white p-4">
                    <p className="text-sm text-slate-500">对比结论</p>
                    <p className="mt-3 text-2xl font-semibold text-slate-900">{compareResult.result_label}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-white p-4">
                    <p className="text-sm text-slate-500">改善分</p>
                    <p className="mt-3 text-2xl font-semibold text-slate-900">{compareResult.improvement_score}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-white p-4">
                    <p className="text-sm text-slate-500">闭环状态</p>
                    <p className="mt-3 text-2xl font-semibold text-slate-900">{compareResult.resolved ? "已闭环" : "未闭环"}</p>
                  </div>
                </div>

                <div className="grid gap-4 md:grid-cols-4">
                  <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                    <p className="text-sm text-slate-500">整改前主风险分</p>
                    <p className="mt-3 text-2xl font-semibold text-slate-900">{formatRiskScore(compareResult.before_risk_score)}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                    <p className="text-sm text-slate-500">整改后同类风险分</p>
                    <p className="mt-3 text-2xl font-semibold text-slate-900">{formatRiskScore(compareResult.after_primary_risk_score)}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                    <p className="text-sm text-slate-500">风险下降值</p>
                    <p className="mt-3 text-2xl font-semibold text-slate-900">{formatRiskScore(compareResult.risk_delta)}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4">
                    <p className="text-sm text-slate-500">残留总风险分</p>
                    <p className="mt-3 text-2xl font-semibold text-slate-900">{formatRiskScore(compareResult.residual_risk_score)}</p>
                  </div>
                </div>

                <div className="grid gap-4 md:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 text-sm leading-7 text-slate-700">
                    <p className="font-medium text-slate-900">整改前</p>
                    <p className="mt-2">{compareResult.before_summary}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 text-sm leading-7 text-slate-700">
                    <p className="font-medium text-slate-900">整改后</p>
                    <p className="mt-2">{compareResult.after_summary}</p>
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-4 text-sm leading-7 text-slate-700">
                  <p className="font-medium text-slate-900">AI结论</p>
                  <p className="mt-2">{compareResult.conclusion}</p>
                  {compareResult.closure_quality && <p className="mt-3 text-slate-700">闭环质量：{compareResult.closure_quality}</p>}
                  {compareResult.evidence_summary && <p className="mt-2 text-slate-600">量化摘要：{compareResult.evidence_summary}</p>}
                  <p className="mt-3 text-slate-600">下一步：{compareResult.next_step}</p>
                </div>
              </div>
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-12 text-center text-sm text-slate-500">
                选择已完成复核的工单后执行前后对比。
              </div>
            )}
          </SectionCard>

          <SectionCard title="残留风险" subtitle="整改后仍存在的风险项会在这里提示。">
            {compareResult ? (
              <div className="space-y-4">
                <div>
                  <p className="mb-2 text-sm font-medium text-slate-700">残留隐患</p>
                  <HazardList hazards={compareResult.remaining_hazards || []} />
                </div>
                <div className="rounded-2xl border border-dashed border-amber-200 bg-amber-50/70 p-4 text-sm text-amber-800">
                  <p className="font-medium">新增风险提醒</p>
                  <p className="mt-2">
                    {(compareResult.new_risks || []).length
                      ? (compareResult.new_risks || []).map((item) => hazardName(item)).join("、")
                      : "整改后未发现新增风险。"}
                  </p>
                </div>
              </div>
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-12 text-center text-sm text-slate-500">
                暂无整改对比结果。
              </div>
            )}
          </SectionCard>
        </div>

        <div className="grid items-start gap-6 xl:grid-cols-2">
          <SectionCard title="风险趋势预测" subtitle="基于最近 7 天巡检事件进行短期预测，用于比赛展示趋势智能。">
            <EchartsPanel option={riskForecastOption} height={340} />
          </SectionCard>

          <SectionCard title="预测摘要" subtitle="输出预测信号和建议。">
            <div className="space-y-4">
              <div className={cn("rounded-2xl border px-4 py-3 text-sm font-medium", SCORE_META[riskForecast?.signal === "上升" ? "高风险" : riskForecast?.signal === "下降" ? "安全" : "中风险"])}>
                预测信号：{riskForecast?.signal || "平稳"}
              </div>
              <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 text-sm leading-7 text-slate-700">
                {riskForecast?.summary || "点击“风险趋势预测”后显示 AI 预测摘要。"}
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-600">
                <p>历史点数：{riskForecast?.historical?.length || 0}</p>
                <p className="mt-2">预测点数：{riskForecast?.forecast?.length || 0}</p>
              </div>
            </div>
          </SectionCard>
        </div>

        <SectionCard title="AI智能巡检助手" subtitle="结合当前隐患列表、风险等级和巡检记录，进行聊天式问答分析。">
          <div className="grid items-start gap-6 xl:grid-cols-2">
            <div className="space-y-4">
              <textarea
                value={assistantQuestion}
                onChange={(event) => setAssistantQuestion(event.target.value)}
                placeholder="例如：当前系统最严重的隐患是什么？为什么这次评分偏低？"
                className="min-h-[180px] w-full rounded-2xl border border-slate-300 bg-white px-4 py-3 text-sm leading-7 text-slate-700 outline-none focus:border-sky-500"
              />
              <button
                type="button"
                onClick={handleAskAssistant}
                disabled={aiBusyKey === "assistant"}
                className="w-full rounded-full bg-[#0e1358] px-4 py-3 text-sm font-medium text-white hover:bg-[#1b2385] disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                {aiBusyKey === "assistant" ? "问答生成中..." : "提交问题"}
              </button>
              <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 text-xs leading-6 text-slate-600">
                <p>当前上下文巡检：{aiInspection ? `#${aiInspection.id}` : "未选择"}</p>
                <p className="mt-1">当前上下文工单：{compareWorkOrder ? `#${compareWorkOrder.id}` : "未选择"}</p>
              </div>
            </div>

            <div className="space-y-4">
              {assistantHistory.length ? (
                assistantHistory.map((item) => (
                  <article
                    key={item.id}
                    className={cn(
                      "rounded-2xl border p-4",
                      item.role === "assistant" ? "border-sky-200 bg-sky-50/60" : "border-slate-200 bg-white"
                    )}
                  >
                    <p className="text-xs font-medium text-slate-500">{item.role === "assistant" ? "AI智能巡检助手" : "你的问题"}</p>
                    <p className="mt-2 text-sm leading-7 text-slate-700">{item.content}</p>
                    {item.references?.length > 0 && (
                      <p className="mt-3 text-xs text-slate-500">参考上下文：{item.references.join(" / ")}</p>
                    )}
                    {item.followUp?.length > 0 && (
                      <p className="mt-1 text-xs text-slate-500">可继续追问：{item.followUp.join("、")}</p>
                    )}
                  </article>
                ))
              ) : (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 px-4 py-16 text-center text-sm text-slate-500">
                  暂无问答记录，输入问题后开始交互。
                </div>
              )}
            </div>
          </div>
        </SectionCard>
      </section>
    );
  }

  function renderReportPage() {
    return (
      <section className="grid items-start gap-6 xl:grid-cols-2">
        <SectionCard title="AI巡检报告" subtitle="巡检结束后可生成豆包巡检报告，也支持手动重新生成。">
          <div className="space-y-4">
            <label className="block text-sm text-slate-600">
              选择巡检记录
              <select
                value={reportInspectionId}
                onChange={(event) => setReportInspectionId(event.target.value)}
                className="mt-2 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-sky-500"
              >
                <option value="">请选择</option>
                {inspections.map((item) => (
                  <option key={item.id} value={item.id}>
                    #{item.id} · {item.media_type} · {formatTime(item.created_at)}
                  </option>
                ))}
              </select>
            </label>

            <button
              type="button"
              onClick={handleGenerateReport}
              disabled={reportLoading || !inspections.length}
              className="w-full rounded-full bg-[#0e1358] px-4 py-3 text-sm font-medium text-white hover:bg-[#1b2385] disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {reportLoading ? "正在生成 AI巡检报告..." : "生成 AI巡检报告"}
            </button>

            {report && (
              <a
                href={api.reportPdfUrl(report.id)}
                target="_blank"
                rel="noreferrer"
                className="block w-full rounded-full border border-slate-300 px-4 py-3 text-center text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                导出 PDF
              </a>
            )}
          </div>
        </SectionCard>

        <SectionCard title="报告预览" subtitle="按巡检报告、风险分析和整改建议三个维度展示。">
          <ReportSections report={report} />
        </SectionCard>
      </section>
    );
  }

  function renderMain() {
    if (activeNav === "安全总览") return renderOverviewPage();
    if (activeNav === "图片巡检") return renderImagePage();
    if (activeNav === "视频巡检") return renderVideoPage();
    if (activeNav === "设备管控") return renderDevicePage();
    if (activeNav === "整改管理") return renderWorkOrderPage();
    if (activeNav === "风险分析") return renderRiskPage();
    if (activeNav === "AI智能") return renderAIPage();
    return renderReportPage();
  }

  return (
    <div className="relative min-h-screen overflow-x-hidden bg-[#edf5ff]">
      <div className="pointer-events-none absolute inset-0 bg-[linear-gradient(135deg,#f7fbff_0%,#edf5ff_48%,#e8f2ff_100%)]" />
      <div
        className={cn(
          "pointer-events-none fixed inset-y-0 hidden bg-[linear-gradient(180deg,#0636a7_0%,#061d6b_48%,#03124a_100%)] transition-[width] duration-300 xl:block",
          sidebarCollapsed ? "w-[84px]" : "w-[300px]"
        )}
        style={{ left: "max(0px, calc((100vw - 1800px) / 2))" }}
      />

      <div className="relative mx-auto max-w-[1800px]">
        <div
          className={cn(
            "grid gap-0 transition-[grid-template-columns] duration-300",
            sidebarCollapsed ? "xl:grid-cols-[84px_minmax(0,1fr)]" : "xl:grid-cols-[300px_minmax(0,1fr)]"
          )}
        >
          <aside
            className={cn(
              "xl:fixed xl:top-0 xl:z-20 xl:h-screen xl:self-start",
              sidebarCollapsed ? "xl:w-[84px]" : "xl:w-[300px]"
            )}
            style={{ left: "max(0px, calc((100vw - 1800px) / 2))" }}
          >
            <div
              className={cn(
                "relative flex min-h-screen flex-col overflow-hidden bg-[linear-gradient(180deg,#0636a7_0%,#061d6b_48%,#03124a_100%)] text-white shadow-[18px_0_50px_-36px_rgba(3,18,74,0.75)] transition-all duration-300 xl:h-screen xl:min-h-0",
                sidebarCollapsed ? "items-center px-3 py-4" : "p-4"
              )}
            >
              <div className="pointer-events-none absolute inset-x-0 top-0 h-48 bg-[radial-gradient(circle_at_30%_0%,rgba(66,153,255,0.5),transparent_62%)]" />
              <div className="pointer-events-none absolute inset-x-0 bottom-0 h-[26rem] bg-[radial-gradient(circle_at_50%_78%,rgba(47,123,255,0.58),transparent_66%)]" />
              <div className={cn("relative shrink-0 border-white/12 pb-3", sidebarCollapsed ? "border-b-0" : "border-b")}>
                <div className={cn("flex items-center gap-3", sidebarCollapsed ? "justify-center" : "")}>
                  <AnimatedBrandMark collapsed={sidebarCollapsed} />
                  <div className={cn("min-w-0", sidebarCollapsed ? "hidden" : "")}>
                    <h1 className="text-[1.1rem] font-black leading-tight text-white">
                      校园安全智能体平台
                    </h1>
                    <p className="mt-1 text-xs font-medium text-blue-100">AI 驱动 · 安全运营</p>
                  </div>
                </div>
              </div>

              <div
                className={cn(
                  "relative mt-3 shrink-0 overflow-hidden border border-white/18 bg-white/8 shadow-[inset_0_1px_0_rgba(255,255,255,0.12),0_24px_60px_-42px_rgba(20,184,166,0.9)]",
                  sidebarCollapsed ? "flex h-12 w-12 items-center justify-center rounded-2xl" : "rounded-[1.15rem] p-2.5"
                )}
                title={sidebarCollapsed ? "系统运行正常" : undefined}
              >
                {sidebarCollapsed ? (
                  <>
                    <span className="absolute right-2 top-2 h-2.5 w-2.5 rounded-full bg-emerald-400 shadow-[0_0_18px_rgba(52,211,153,0.85)]" />
                    <AppIcon name="pulse" className="h-5 w-5 text-cyan-200" />
                  </>
                ) : (
                  <>
                    <div className="pointer-events-none absolute right-3 top-8 flex h-16 w-16 items-center justify-center rounded-[1.15rem] border border-cyan-200/20 bg-[linear-gradient(135deg,rgba(45,212,191,0.25),rgba(14,165,233,0.08))] text-emerald-200 shadow-[0_22px_42px_-20px_rgba(45,212,191,0.65)]">
                      <AppIcon name="shield" className="h-11 w-11" />
                    </div>
                    <div className="mb-3 flex items-center gap-3">
                      <span className="h-3 w-3 rounded-full bg-emerald-400 shadow-[0_0_18px_rgba(52,211,153,0.75)]" />
                      <p className="font-black text-white">系统运行正常</p>
                      <span className="ml-auto text-xs text-blue-100">版本 2.3.1</span>
                    </div>
                    <div className="relative z-10 grid grid-cols-2 gap-3 text-xs text-blue-100">
                      <div>
                        <p className="text-blue-200/70">识别引擎</p>
                        <p className="mt-1 truncate font-black text-white">
                          {pipelineStatus?.mode || (doubaoStatus?.detection_enabled ? doubaoStatus?.detection_mode || "hybrid" : "仅复核")}
                        </p>
                      </div>
                      <div>
                        <p className="text-blue-200/70">当前用户</p>
                        <p className="mt-1 truncate font-black text-white">管理员</p>
                      </div>
                    </div>
                    <div className="relative z-10 mt-2 h-8 overflow-hidden rounded-xl border border-cyan-300/10 bg-blue-950/20">
                      <div className="absolute inset-x-0 bottom-3 h-px bg-cyan-300/20" />
                      <svg className="h-full w-full" viewBox="0 0 240 48" aria-hidden="true">
                        <polyline
                          points="0,34 18,28 35,25 52,27 70,20 82,34 96,22 110,29 126,24 142,26 158,18 174,24 190,17 206,21 222,12 240,7"
                          fill="none"
                          stroke="#22d3ee"
                          strokeWidth="3"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        />
                        <polyline
                          points="0,42 18,36 35,33 52,35 70,28 82,42 96,30 110,37 126,32 142,34 158,26 174,32 190,25 206,29 222,20 240,15 240,48 0,48"
                          fill="rgba(34,211,238,0.16)"
                        />
                      </svg>
                    </div>
                    <div className="relative z-10 mt-2 flex items-center gap-2 rounded-full border border-cyan-300/20 bg-blue-950/20 px-3 py-1 text-xs text-cyan-100">
                      <AppIcon name="pulse" className="h-4 w-4 text-cyan-300" />
                      <span>12:19:08 运行中...</span>
                    </div>
                  </>
                )}
              </div>

              <nav className={cn("relative shrink-0", sidebarCollapsed ? "mt-5 flex flex-col items-center gap-3" : "mt-3 grid gap-1")}>
                {NAV_ITEMS.map((item) => {
                  const active = activeNav === item.key;
                  return (
                    <button
                      key={item.key}
                      type="button"
                      title={sidebarCollapsed ? item.key : undefined}
                      onClick={() => setActiveNav(item.key)}
                      className={cn(
                        "group border text-left transition-all duration-200",
                        sidebarCollapsed ? "flex h-12 w-12 items-center justify-center rounded-2xl p-0" : "w-full rounded-[0.85rem] px-3 py-1",
                        active
                          ? "border-white/20 bg-[linear-gradient(135deg,#1b8dff,#0068ff)] text-white shadow-[0_20px_34px_-20px_rgba(0,104,255,0.9)]"
                          : "border-transparent bg-white/0 text-blue-100 hover:border-white/10 hover:bg-white/8"
                      )}
                    >
                      <div className={cn("flex items-center", sidebarCollapsed ? "justify-center" : "gap-3")}>
                        <span
                          className={cn(
                            "flex shrink-0 items-center justify-center rounded-xl border",
                            sidebarCollapsed ? "h-11 w-11" : "h-8 w-8",
                            active ? "border-white/25 bg-white/18 text-white" : "border-white/8 bg-white/8 text-white"
                          )}
                        >
                          <AppIcon name={item.icon} className={sidebarCollapsed ? "h-5 w-5" : "h-4 w-4"} />
                        </span>
                        <div className={cn("min-w-0 flex-1", sidebarCollapsed ? "hidden" : "")}>
                          <p className="text-sm font-black leading-5 text-white">{item.key}</p>
                          <p className={cn("text-[0.68rem] leading-4", active ? "text-blue-50" : "text-blue-200/80")}>{item.hint}</p>
                        </div>
                        {active && !sidebarCollapsed && <span className="text-xl leading-none text-white">›</span>}
                      </div>
                    </button>
                  );
                })}
              </nav>

              {!sidebarCollapsed && (
              <div className="relative mt-auto hidden min-h-[128px] shrink-0 overflow-hidden rounded-[1.25rem] xl:block">
                <div className="absolute inset-x-3 bottom-0 h-20 rounded-[50%] bg-[radial-gradient(ellipse_at_center,rgba(37,99,235,0.42),rgba(6,182,212,0.18)_42%,transparent_72%)] blur-sm" />
                <div className="absolute inset-x-0 bottom-2 h-20 bg-[linear-gradient(rgba(56,189,248,0.12)_1px,transparent_1px),linear-gradient(90deg,rgba(56,189,248,0.1)_1px,transparent_1px)] bg-[size:34px_22px] opacity-60" />
                <svg className="absolute inset-x-0 bottom-5 h-24 w-full text-cyan-200/70" viewBox="0 0 260 150" aria-hidden="true">
                  <ellipse cx="130" cy="108" rx="88" ry="28" fill="none" stroke="currentColor" strokeWidth="1.2" opacity="0.55" />
                  <ellipse cx="130" cy="106" rx="62" ry="18" fill="none" stroke="#60a5fa" strokeWidth="1.2" opacity="0.58" />
                  <path d="M36 102C72 66 177 62 226 101" fill="none" stroke="#22d3ee" strokeWidth="1.1" opacity="0.38" />
                  <circle cx="58" cy="84" r="3" fill="#22d3ee" opacity="0.85" />
                  <circle cx="208" cy="92" r="3" fill="#93c5fd" opacity="0.8" />
                  <circle cx="196" cy="57" r="2" fill="#67e8f9" opacity="0.9" />
                </svg>
                <div className="absolute left-1/2 top-3 flex h-20 w-20 -translate-x-1/2 items-center justify-center rounded-[1.7rem] border border-cyan-200/30 bg-[linear-gradient(145deg,rgba(59,130,246,0.95),rgba(14,165,233,0.45)_48%,rgba(5,18,68,0.55))] shadow-[0_0_45px_rgba(37,99,235,0.72),inset_0_1px_0_rgba(255,255,255,0.35)]">
                  <div className="absolute -inset-3 rounded-[2.4rem] border border-cyan-200/15" />
                  <AppIcon name="shield" className="h-12 w-12 text-white drop-shadow-[0_10px_18px_rgba(15,23,42,0.45)]" />
                </div>
                <div className="absolute left-5 top-8 flex h-7 w-7 items-center justify-center rounded-xl border border-cyan-200/20 bg-white/10 text-cyan-100 shadow-[0_12px_30px_-18px_rgba(34,211,238,0.9)]">
                  <AppIcon name="scan" className="h-4 w-4" />
                </div>
                <div className="absolute right-5 top-11 flex h-7 w-7 items-center justify-center rounded-xl border border-blue-200/20 bg-white/10 text-blue-100 shadow-[0_12px_30px_-18px_rgba(96,165,250,0.9)]">
                  <AppIcon name="spark" className="h-4 w-4" />
                </div>
                <p className="absolute inset-x-0 bottom-2 text-center text-[0.66rem] font-semibold text-blue-100/85">RiskFlow · 多模态安全智能体</p>
              </div>
              )}

              <button
                type="button"
                onClick={() => setSidebarCollapsed((value) => !value)}
                className={cn(
                  "absolute bottom-3 left-1/2 z-20 hidden -translate-x-1/2 items-center justify-center border border-white/15 bg-white/8 text-xs font-semibold text-blue-100 shadow-[inset_0_1px_0_rgba(255,255,255,0.1)] transition hover:bg-white/12 xl:flex",
                  sidebarCollapsed ? "h-12 w-12 rounded-2xl" : "gap-2 rounded-full px-3 py-1.5"
                )}
                aria-label={sidebarCollapsed ? "展开菜单" : "收起菜单"}
              >
                <span className="text-lg leading-none">{sidebarCollapsed ? "›" : "‹"}</span>
                {!sidebarCollapsed && <span>收起菜单</span>}
              </button>
            </div>
          </aside>

          <div className="min-w-0 space-y-6 px-5 py-4 transition-all duration-300 lg:px-8 xl:col-start-2">
            <section className="relative min-h-[150px] overflow-hidden pb-2">
              <HeroSecurityVisual />
              <div className="relative z-10 flex flex-wrap items-start justify-between gap-4">
                <div className="max-w-3xl">
                  <p className="text-[0.78rem] font-black uppercase text-[#0b72ff]">{activeNavMeta.eyebrow}</p>
                  <h2 className="mt-2 text-4xl font-black leading-tight text-[#07114a] xl:text-[2.65rem]">{activeNavMeta.title}</h2>
                  <p className="mt-2 text-base font-medium leading-7 text-slate-600">{activeNavMeta.description}</p>
                  <div className="mt-4 flex flex-wrap items-center gap-3">
                    {["React + Tailwind", "FastAPI + SQLite", "YOLO + 多模态复核"].map((item) => (
                      <span
                        key={item}
                        className="inline-flex items-center rounded-full border border-blue-100 bg-white/72 px-4 py-2 text-xs font-black text-slate-600 shadow-[0_12px_24px_-20px_rgba(42,83,164,0.45)] backdrop-blur"
                      >
                        {item}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="relative z-20 flex flex-col items-end gap-3">
                  <div className="flex flex-wrap items-center justify-end gap-3">
                    <button
                      type="button"
                      onClick={() => {
                        window.location.href = "/bigscreen";
                      }}
                      className="inline-flex items-center gap-2 rounded-full border border-[#0e3ed9]/25 bg-[#071b75] px-4 py-2 text-xs font-black text-white shadow-[0_16px_26px_-18px_rgba(7,27,117,0.9)] transition hover:-translate-y-0.5 hover:bg-[#08249b]"
                    >
                      <AppIcon name="screen" className="h-4 w-4" />
                      智慧大屏
                    </button>
                    <button
                      type="button"
                      onClick={() => setVoiceEnabled((value) => !value)}
                      className="inline-flex items-center gap-2 rounded-full border border-blue-100 bg-white/82 px-4 py-2 text-xs font-black text-[#07114a] shadow-[0_12px_24px_-20px_rgba(42,83,164,0.45)] backdrop-blur transition hover:-translate-y-0.5 hover:bg-white"
                    >
                      <AppIcon name="voice" className="h-4 w-4" />
                      语音提示：{voiceEnabled ? "开" : "关"}
                    </button>
                  </div>
                  <div className="flex items-center justify-end gap-3">
                    <div className="rounded-2xl border border-blue-100 bg-white/80 px-4 py-3 text-sm font-black text-[#07114a] shadow-[0_12px_26px_-18px_rgba(42,83,164,0.5)] backdrop-blur">
                      2026/05/26 今天
                    </div>
                    <button type="button" className="relative rounded-2xl border border-blue-100 bg-white/80 p-3 text-[#07114a] shadow-[0_12px_26px_-18px_rgba(42,83,164,0.5)] backdrop-blur">
                      <AppIcon name="alert" className="h-5 w-5" />
                    </button>
                    <div className="rounded-2xl border border-blue-100 bg-white/80 px-4 py-3 text-sm font-black text-[#07114a] shadow-[0_12px_26px_-18px_rgba(42,83,164,0.5)] backdrop-blur">
                      管理员
                    </div>
                  </div>
                </div>
              </div>
            </section>

            <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
              <StatusBlock
                icon="overview"
                label="当前页面"
                value={activeNav}
                hint={activeNavMeta.hint || activeNavMeta.description}
              />
              <StatusBlock
                icon="scan"
                label="最新巡检"
                value={selectedInspection ? `#${selectedInspection.id}` : "暂无"}
                hint={selectedInspection ? `${selectedInspection.media_type} · ${formatTime(selectedInspection.created_at)}` : "上传图片、视频或开启实时巡检后显示"}
              />
              <StatusBlock
                icon="alert"
                tone={hasHighRiskNow ? "amber" : "slate"}
                label="当前高风险"
                value={hasHighRiskNow ? "存在高风险隐患" : "未发现高风险"}
                hint={`当前视图隐患数 ${alertHazards.length || 0}，总隐患数 ${allHazardSummary.total || 0}`}
              />
              <StatusBlock
                icon="workflow"
                tone={workOrderSummary.pending || workOrderSummary.inProgress ? "cyan" : "emerald"}
                label="工单闭环"
                value={`${workOrderSummary.completed} 已整改 / ${workOrderSummary.total} 总数`}
                hint={`待整改 ${workOrderSummary.pending}，整改中 ${workOrderSummary.inProgress}`}
              />
            </section>

            {hasHighRiskNow && (
              <div className="flex items-center gap-3 rounded-[1.35rem] border border-red-200 bg-[linear-gradient(90deg,rgba(255,55,91,0.14),rgba(255,255,255,0.72))] px-5 py-4 text-sm font-black text-red-600 shadow-[0_16px_28px_-24px_rgba(255,55,91,0.85)]">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-red-500 text-white shadow-[0_12px_22px_-12px_rgba(239,68,68,0.9)]">
                  <AppIcon name="shield" className="h-5 w-5" />
                </span>
                <span>当前视图检测到高风险隐患，建议优先推进整改闭环并保留复核记录。</span>
              </div>
            )}

            <main>{renderMain()}</main>
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;
