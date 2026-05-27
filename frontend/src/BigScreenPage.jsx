import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useFullscreen } from "react-use";
import { api, toAssetUrl } from "./api";
import Dashboard from "./components/bigscreen/Dashboard";

function clamp(value, min, max) {
  return Math.max(min, Math.min(value, max));
}

function formatClock(value) {
  if (!value) return new Date().toLocaleString("zh-CN", { hour12: false });
  try {
    return new Date(value).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return String(value);
  }
}

function formatShortTime(value) {
  if (!value) return "-";
  try {
    return new Date(value).toLocaleTimeString("zh-CN", { hour12: false });
  } catch {
    return String(value);
  }
}

function withCacheBuster(path, version) {
  const assetUrl = toAssetUrl(path);
  if (!assetUrl) return "";
  if (!version) return assetUrl;
  const separator = assetUrl.includes("?") ? "&" : "?";
  return `${assetUrl}${separator}t=${encodeURIComponent(version)}`;
}

function isVideoInspection(item) {
  const imagePath = String(item?.image_path || "").toLowerCase();
  return /\.(mp4|webm|mov|avi)$/i.test(imagePath);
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

function buildBoxKey(item, index) {
  const bbox = Array.isArray(item?.bbox) ? item.bbox.join("-") : "bbox";
  return `${item?.track_id || item?.id || item?.type || item?.hazard_type || "hazard"}-${bbox}-${index}`;
}

function decorateHazards(items = []) {
  return items.map((item, index) => ({
    ...item,
    boxKey: item?.boxKey || buildBoxKey(item, index)
  }));
}

function sortHazards(hazards = []) {
  return [...hazards].sort((a, b) => {
    const riskDiff = riskWeight(b.risk_level) - riskWeight(a.risk_level);
    if (riskDiff !== 0) return riskDiff;
    return Number(b.confidence || 0) - Number(a.confidence || 0);
  });
}

function normalizeRealtimeState(data, fallback = {}) {
  if (!data) return fallback;
  return {
    ...fallback,
    ...data,
    hazards: decorateHazards(data.hazards || []),
    committed_hazards: decorateHazards(data.committed_hazards || [])
  };
}

function buildDistributionOption(distribution = []) {
  return {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "item",
      backgroundColor: "rgba(4,15,29,0.96)",
      borderColor: "rgba(0,229,255,0.18)",
      textStyle: { color: "#DFFFFF" }
    },
    series: [
      {
        type: "pie",
        roseType: "radius",
        radius: ["16%", "74%"],
        center: ["50%", "52%"],
        label: {
          color: "#D9FFFF",
          fontSize: 12
        },
        labelLine: {
          lineStyle: { color: "rgba(0,229,255,0.25)" }
        },
        itemStyle: {
          borderColor: "rgba(5,11,26,0.96)",
          borderWidth: 2,
          shadowBlur: 18,
          shadowColor: "rgba(0,229,255,0.18)"
        },
        data: distribution.map((item, index) => ({
          ...item,
          itemStyle: {
            color: ["#00E5FF", "#3AA0FF", "#00FFA6", "#FF9F1A", "#FF4D4F", "#7A5CFF"][index % 6]
          }
        }))
      }
    ]
  };
}

function buildTrendOption(trend = []) {
  return {
    backgroundColor: "transparent",
    tooltip: {
      trigger: "axis",
      backgroundColor: "rgba(4,15,29,0.96)",
      borderColor: "rgba(0,229,255,0.18)",
      textStyle: { color: "#DFFFFF" }
    },
    grid: { left: 48, right: 20, top: 28, bottom: 36 },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: trend.map((item) => item.date),
      axisLabel: { color: "rgba(217,255,255,0.72)" },
      axisLine: { lineStyle: { color: "rgba(0,229,255,0.22)" } }
    },
    yAxis: {
      type: "value",
      axisLabel: { color: "rgba(217,255,255,0.72)" },
      splitLine: { lineStyle: { color: "rgba(0,229,255,0.08)" } },
      axisLine: { show: false }
    },
    series: [
      {
        type: "line",
        smooth: true,
        symbol: "circle",
        symbolSize: 8,
        data: trend.map((item) => item.count),
        lineStyle: {
          width: 3,
          color: "#00E5FF",
          shadowBlur: 18,
          shadowColor: "rgba(0,229,255,0.28)"
        },
        itemStyle: {
          color: "#00FFA6",
          borderColor: "#0B1F3A",
          borderWidth: 2
        },
        areaStyle: {
          color: {
            type: "linear",
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: "rgba(0,229,255,0.34)" },
              { offset: 1, color: "rgba(0,229,255,0.02)" }
            ]
          }
        }
      }
    ]
  };
}

function buildRiskGaugeOption(value) {
  return {
    backgroundColor: "transparent",
    series: [
      {
        type: "gauge",
        center: ["50%", "56%"],
        radius: "92%",
        min: 0,
        max: 100,
        startAngle: 210,
        endAngle: -30,
        progress: {
          show: true,
          roundCap: true,
          width: 18,
          itemStyle: {
            color: value >= 70 ? "#FF4D4F" : value >= 40 ? "#FF9F1A" : "#00FFA6",
            shadowBlur: 18,
            shadowColor: "rgba(0,229,255,0.16)"
          }
        },
        axisLine: {
          lineStyle: {
            width: 18,
            color: [
              [0.4, "rgba(0,255,166,0.26)"],
              [0.7, "rgba(255,159,26,0.26)"],
              [1, "rgba(255,77,79,0.28)"]
            ]
          }
        },
        splitLine: { show: false },
        axisTick: { show: false },
        axisLabel: { show: false },
        pointer: { show: true, length: "58%", width: 4, itemStyle: { color: "#DFFFFF" } },
        anchor: {
          show: true,
          size: 10,
          itemStyle: { color: "#00E5FF", borderColor: "#DFFFFF", borderWidth: 2 }
        },
        title: {
          color: "rgba(217,255,255,0.68)",
          offsetCenter: [0, "70%"],
          fontSize: 13
        },
        detail: {
          valueAnimation: true,
          color: "#FFFFFF",
          offsetCenter: [0, "10%"],
          fontSize: 34,
          fontWeight: 700,
          formatter: "{value}"
        },
        data: [{ value, name: "AI 风险指数" }]
      }
    ]
  };
}

export default function BigScreenPage() {
  const rootRef = useRef(null);
  const cameraVideoRef = useRef(null);
  const cameraCanvasRef = useRef(null);
  const cameraStreamRef = useRef(null);
  const cameraTimerRef = useRef(null);
  const cameraPendingRef = useRef(false);
  const cameraSessionRef = useRef(0);
  const cameraInspectionIdRef = useRef(null);
  const touchScrollYRef = useRef(null);

  const [fullscreenEnabled, setFullscreenEnabled] = useState(false);
  const [summary, setSummary] = useState({
    header: { current_time: "", running_days: 1, temperature: 24, humidity: 48 },
    metrics: { today_frame_count: 0, current_hazard_count: 0, vlm_accuracy: 0, rectification_rate: 0 },
    distribution: [],
    trend: [],
    latest_inspection: null,
    latest_high_risk: null,
    logs: [],
    device_overview: null
  });
  const [realtimeState, setRealtimeState] = useState({
    inspection_id: null,
    image_path: "",
    updated_at: "",
    image_width: 0,
    image_height: 0,
    hazards: [],
    committed_hazards: [],
    safety_score: 100,
    score_level: "安全",
    location: "",
    pending_reviews: 0,
    pipeline_mode: "hybrid"
  });
  const [clock, setClock] = useState(new Date());
  const [loading, setLoading] = useState(true);
  const [cameraRunning, setCameraRunning] = useState(false);
  const [cameraBusy, setCameraBusy] = useState(false);
  const [cameraInspectionId, setCameraInspectionId] = useState(null);
  const [cameraHazards, setCameraHazards] = useState([]);
  const [cameraFrameSize, setCameraFrameSize] = useState({ width: 1280, height: 720 });
  const [cameraPendingReviews, setCameraPendingReviews] = useState(0);
  const [cameraStatus, setCameraStatus] = useState("未连接摄像头");

  useFullscreen(rootRef, fullscreenEnabled, {
    onClose: () => setFullscreenEnabled(false)
  });

  useEffect(() => {
    const timer = window.setInterval(() => setClock(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const stopCamera = useCallback(() => {
    cameraSessionRef.current += 1;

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
    setCameraBusy(false);
    setCameraInspectionId(null);
    setCameraHazards([]);
    setCameraFrameSize({ width: 1280, height: 720 });
    setCameraPendingReviews(0);
    setCameraStatus("未连接摄像头");
  }, []);

  useEffect(() => stopCamera, [stopCamera]);

  useEffect(() => {
    let cancelled = false;

    async function loadSummary() {
      try {
        const data = await api.getBigscreenSummary();
        if (!cancelled && data) {
          setSummary(data);
        }
      } catch {
        // Keep current screen state.
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadSummary();
    const timer = window.setInterval(loadSummary, 5000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    if (cameraRunning) return undefined;

    let cancelled = false;

    async function loadRealtimeState() {
      try {
        const data = await api.getRealtimeState();
        if (!cancelled && data) {
          setRealtimeState((current) => normalizeRealtimeState(data, current));
        }
      } catch {
        // Keep current frame.
      }
    }

    loadRealtimeState();
    const timer = window.setInterval(loadRealtimeState, 1000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [cameraRunning]);

  useEffect(() => {
    if (!cameraRunning || !cameraVideoRef.current || !cameraStreamRef.current) return;

    const videoEl = cameraVideoRef.current;
    if (videoEl.srcObject !== cameraStreamRef.current) {
      videoEl.srcObject = cameraStreamRef.current;
    }

    const playPromise = videoEl.play();
    if (playPromise?.catch) {
      playPromise.catch(() => {
        // Playback may still require a user gesture in some environments.
      });
    }
  }, [cameraRunning]);

  const startCamera = useCallback(async () => {
    if (cameraRunning || cameraBusy) return;

    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraStatus("当前环境不支持摄像头访问");
      return;
    }

    setCameraBusy(true);
    setCameraStatus("正在连接摄像头...");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: "environment"
        },
        audio: false
      });

      cameraSessionRef.current += 1;
      const sessionId = cameraSessionRef.current;
      cameraStreamRef.current = stream;
      cameraInspectionIdRef.current = null;
      setCameraInspectionId(null);
      setCameraHazards([]);
      setCameraPendingReviews(0);
      setCameraFrameSize({ width: 1280, height: 720 });
      setCameraRunning(true);
      setCameraStatus("摄像头已连接，实时巡检中");

      if (cameraTimerRef.current) {
        window.clearInterval(cameraTimerRef.current);
      }

      cameraTimerRef.current = window.setInterval(async () => {
        if (cameraPendingRef.current || cameraSessionRef.current !== sessionId) return;
        if (!cameraVideoRef.current || !cameraCanvasRef.current) return;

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
          if (!blob || cameraSessionRef.current !== sessionId) return;

          const frameFile = new File([blob], "bigscreen-realtime.jpg", { type: "image/jpeg" });
          const data = await api.detectRealtimeFrame(frameFile, {
            inspection_id: cameraInspectionIdRef.current,
            location: "智慧大屏实时监控"
          });

          if (cameraSessionRef.current !== sessionId || !data) return;

          if (data.inspection_id) {
            cameraInspectionIdRef.current = data.inspection_id;
            setCameraInspectionId(data.inspection_id);
          }

          const normalizedHazards = decorateHazards(data.hazards || []);
          const nextPendingReviews = Number(data.pending_reviews ?? 0);

          setCameraHazards(normalizedHazards);
          setCameraPendingReviews(nextPendingReviews);
          setCameraFrameSize({
            width: Number(data.image_width || canvas.width || 1280),
            height: Number(data.image_height || canvas.height || 720)
          });
          setCameraStatus(nextPendingReviews > 0 ? `实时检测中，待 AI 复核 ${nextPendingReviews}` : "实时检测稳定运行");
          setRealtimeState((current) =>
            normalizeRealtimeState(
              {
                ...current,
                ...data,
                location: data.location || "智慧大屏实时监控",
                hazards: normalizedHazards,
                updated_at: data.updated_at || new Date().toISOString()
              },
              current
            )
          );
        } catch {
          if (cameraSessionRef.current === sessionId) {
            setCameraStatus("检测服务短暂波动，正在自动重试");
          }
        } finally {
          cameraPendingRef.current = false;
        }
      }, 700);
    } catch (error) {
      setCameraStatus(error?.message || "无法打开摄像头");
      stopCamera();
    } finally {
      setCameraBusy(false);
    }
  }, [cameraBusy, cameraRunning, stopCamera]);

  const latestInspection = useMemo(() => {
    if (!summary.latest_inspection) return null;
    return {
      ...summary.latest_inspection,
      hazards: decorateHazards(summary.latest_inspection.hazards || [])
    };
  }, [summary.latest_inspection]);

  const liveStreamEnabled = cameraRunning;
  const hasRealtimeFrame = Boolean(realtimeState.image_path);
  const hazards = useMemo(() => {
    if (liveStreamEnabled) return sortHazards(cameraHazards);
    if (hasRealtimeFrame) return sortHazards(realtimeState.hazards || []);
    return sortHazards(latestInspection?.hazards || []);
  }, [cameraHazards, hasRealtimeFrame, latestInspection, liveStreamEnabled, realtimeState.hazards]);

  const mediaUrl = liveStreamEnabled
    ? ""
    : hasRealtimeFrame
      ? withCacheBuster(realtimeState.image_path, realtimeState.updated_at)
      : latestInspection?.image_path
        ? toAssetUrl(latestInspection.image_path)
        : "";
  const showVideoElement = !liveStreamEnabled && !hasRealtimeFrame && isVideoInspection(latestInspection);
  const activeWidth = liveStreamEnabled
    ? cameraFrameSize.width || 1280
    : hasRealtimeFrame
      ? realtimeState.image_width || 1280
      : latestInspection?.image_width || 1280;
  const activeHeight = liveStreamEnabled
    ? cameraFrameSize.height || 720
    : hasRealtimeFrame
      ? realtimeState.image_height || 720
      : latestInspection?.image_height || 720;
  const activePendingReviews = liveStreamEnabled
    ? cameraPendingReviews
    : Number(realtimeState.pending_reviews || 0);
  const safetyScore = Number(
    liveStreamEnabled
      ? realtimeState.safety_score ?? 100
      : hasRealtimeFrame
        ? realtimeState.safety_score ?? 100
        : latestInspection?.safety_score ?? 100
  );
  const currentHazardCount = hazards.length || Number(summary.metrics.current_hazard_count || 0);
  const highRiskCount = hazards.filter((item) => normalizeRiskLevel(item.risk_level) === "高").length;
  const riskIndex = clamp(
    Math.round((100 - safetyScore) * 0.92 + highRiskCount * 12 + Math.max(currentHazardCount - highRiskCount, 0) * 4),
    0,
    100
  );
  const averageRecognitionTime = liveStreamEnabled || realtimeState.pipeline_mode === "hybrid" ? 0.7 : 1.2;
  const primaryHazard = hazards[0] || summary.latest_high_risk || null;
  const currentTime = formatClock(summary.header.current_time || clock);
  const updatedTime = formatShortTime(realtimeState.updated_at || latestInspection?.created_at || clock);

  const kpis = useMemo(
    () => [
      {
        label: "今日巡检",
        value: Number(summary.metrics.today_frame_count || 0),
        hint: "统计今日进入系统分析流程的巡检帧数量。"
      },
      {
        label: "检测隐患",
        value: currentHazardCount,
        hint: "当前画面和最近一次巡检中识别到的风险目标数量。"
      },
      {
        label: "AI 识别准确率",
        value: Number(summary.metrics.vlm_accuracy || 0).toFixed(summary.metrics.vlm_accuracy % 1 === 0 ? 0 : 1),
        suffix: "%",
        hint: "基于历史复核结果计算的视觉复核命中率。"
      },
      {
        label: "平均识别时间",
        value: averageRecognitionTime.toFixed(1),
        suffix: "s",
        hint: "当前混合检测链路在大屏端的平均反馈时间。"
      }
    ],
    [summary.metrics, currentHazardCount, averageRecognitionTime]
  );

  const distributionOption = useMemo(() => buildDistributionOption(summary.distribution || []), [summary.distribution]);
  const trendOption = useMemo(() => buildTrendOption(summary.trend || []), [summary.trend]);
  const riskGaugeOption = useMemo(() => buildRiskGaugeOption(riskIndex), [riskIndex]);

  const videoProps = useMemo(
    () => ({
      mediaUrl,
      showVideo: showVideoElement,
      loading: loading && !liveStreamEnabled,
      hazards,
      width: activeWidth,
      height: activeHeight,
      badge: liveStreamEnabled
        ? `实时监控 #${cameraInspectionId || realtimeState.inspection_id || "-"}`
        : hasRealtimeFrame
          ? `实时巡检 #${realtimeState.inspection_id || "-"}`
          : latestInspection
            ? `${latestInspection.media_type} #${latestInspection.id}`
            : "等待数据",
      updatedAt: updatedTime,
      location: liveStreamEnabled
        ? realtimeState.location || "智慧大屏实时监控"
        : realtimeState.location || latestInspection?.source_name || "默认区域",
      pendingReviews: activePendingReviews,
      liveStreamEnabled,
      cameraRunning,
      cameraBusy,
      cameraStatus,
      cameraVideoRef,
      cameraCanvasRef,
      onToggleCamera: cameraRunning ? stopCamera : startCamera
    }),
    [
      mediaUrl,
      showVideoElement,
      loading,
      liveStreamEnabled,
      hazards,
      activeWidth,
      activeHeight,
      cameraInspectionId,
      realtimeState.inspection_id,
      realtimeState.location,
      latestInspection,
      updatedTime,
      activePendingReviews,
      cameraRunning,
      cameraBusy,
      cameraStatus,
      stopCamera,
      startCamera
    ]
  );

  const analysisProps = useMemo(
    () => ({
      hazard: primaryHazard,
      updatedAt: updatedTime,
      pendingReviews: activePendingReviews
    }),
    [primaryHazard, updatedTime, activePendingReviews]
  );

  const riskGaugeProps = useMemo(
    () => ({
      option: riskGaugeOption,
      value: riskIndex,
      scoreLevel: liveStreamEnabled
        ? realtimeState.score_level || "安全"
        : hasRealtimeFrame
          ? realtimeState.score_level || "安全"
          : latestInspection?.score_level || "安全",
      safetyScore
    }),
    [riskGaugeOption, riskIndex, liveStreamEnabled, realtimeState.score_level, hasRealtimeFrame, latestInspection, safetyScore]
  );

  const handleFullscreenWheel = useCallback(
    (event) => {
      const root = rootRef.current;
      if (!fullscreenEnabled || !root || root.scrollHeight <= root.clientHeight) return;
      event.preventDefault();
      root.scrollTop += event.deltaY;
    },
    [fullscreenEnabled]
  );

  const handleFullscreenTouchStart = useCallback(
    (event) => {
      if (!fullscreenEnabled) return;
      touchScrollYRef.current = event.touches?.[0]?.clientY ?? null;
    },
    [fullscreenEnabled]
  );

  const handleFullscreenTouchMove = useCallback(
    (event) => {
      const root = rootRef.current;
      const currentY = event.touches?.[0]?.clientY;
      if (!fullscreenEnabled || !root || touchScrollYRef.current == null || currentY == null) return;
      event.preventDefault();
      root.scrollTop += touchScrollYRef.current - currentY;
      touchScrollYRef.current = currentY;
    },
    [fullscreenEnabled]
  );

  return (
    <div
      ref={rootRef}
      className="bigscreen-fullscreen-root"
      onWheel={handleFullscreenWheel}
      onTouchStart={handleFullscreenTouchStart}
      onTouchMove={handleFullscreenTouchMove}
    >
      <Dashboard
        fullscreenEnabled={fullscreenEnabled}
        onToggleFullscreen={() => setFullscreenEnabled((prev) => !prev)}
        currentTime={currentTime}
        runningDays={Number(summary.header.running_days || 1)}
        temperature={Number(summary.header.temperature || 24)}
        humidity={Number(summary.header.humidity || 48)}
        kpis={kpis}
        distributionOption={distributionOption}
        trendOption={trendOption}
        video={videoProps}
        analysis={analysisProps}
        riskGauge={riskGaugeProps}
        rectificationRate={Number(summary.metrics.rectification_rate || 0)}
        pendingReviews={activePendingReviews}
        logs={summary.logs || []}
        deviceOverview={summary.device_overview}
      />
    </div>
  );
}
