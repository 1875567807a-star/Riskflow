function compact(value, limit = 20) {
  const text = String(value || "").trim();
  if (!text) return "";
  return text.length > limit ? `${text.slice(0, limit)}...` : text;
}

function formatPercent(value) {
  const num = Number(value || 0);
  return `${Math.round(num * 100)}%`;
}

function normalizeRiskLevel(level) {
  const value = String(level || "").trim();
  if (value === "高" || value === "高风险" || value === "严重") return "高";
  if (value === "中" || value === "中风险" || value === "一般") return "中";
  if (value === "低" || value === "低风险" || value === "轻微") return "低";
  return value;
}

function riskMeta(level) {
  const normalized = normalizeRiskLevel(level);
  if (normalized === "高") return { label: "高风险", className: "hud-risk-high" };
  if (normalized === "中") return { label: "中风险", className: "hud-risk-medium" };
  return { label: "低风险", className: "hud-risk-low" };
}

function clamp(value, min, max) {
  return Math.max(min, Math.min(value, max));
}

function sortHazards(hazards = []) {
  return [...hazards].sort((a, b) => {
    const riskOrder = { 高: 3, 中: 2, 低: 1 };
    const riskDiff = (riskOrder[normalizeRiskLevel(b.risk_level)] || 0) - (riskOrder[normalizeRiskLevel(a.risk_level)] || 0);
    if (riskDiff !== 0) return riskDiff;
    return Number(b.confidence || 0) - Number(a.confidence || 0);
  });
}

function DetectionOverlay({ width, height, hazards = [] }) {
  if (!width || !height || !hazards.length) return null;

  const sorted = sortHazards(hazards).slice(0, 6);
  const primaryKey = `${sorted[0]?.track_id || sorted[0]?.id || sorted[0]?.boxKey || "top"}`;

  return (
    <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="xMidYMid meet">
      {sorted.map((hazard, index) => {
        const [x1, y1, x2, y2] = hazard.bbox || [0, 0, 0, 0];
        const boxWidth = Math.max(x2 - x1, 1);
        const boxHeight = Math.max(y2 - y1, 1);
        const meta = riskMeta(hazard.risk_level);
        const key = `${hazard.track_id || hazard.id || hazard.boxKey || index}`;
        const isPrimary = key === primaryKey;
        const label = `${hazard.type || hazard.hazard_type || "未知隐患"} · ${formatPercent(hazard.confidence)}`;
        const badge = `${meta.label}${hazard.review_pending ? " · 待复核" : ""}`;
        const labelWidth = clamp(250 + label.length * 2.5, 220, 360);
        const labelHeight = hazard.vlm_explanation ? 74 : 48;
        const labelX = clamp(x1, 12, Math.max(12, width - labelWidth - 12));
        const labelY = y1 > labelHeight + 18 ? y1 - labelHeight - 10 : Math.min(y2 + 12, height - labelHeight - 12);

        return (
          <g key={key} opacity={isPrimary ? 1 : 0.88}>
            <rect
              x={x1}
              y={y1}
              width={boxWidth}
              height={boxHeight}
              rx="10"
              className={`hud-bbox ${meta.className} ${isPrimary ? "hud-bbox-primary" : ""}`}
            />
            <rect
              x={labelX}
              y={labelY}
              width={labelWidth}
              height={labelHeight}
              rx="14"
              className={`hud-bbox-tag ${meta.className}`}
            />
            <text x={labelX + 14} y={labelY + 22} fill="#ffffff" fontSize="15" fontWeight="700">
              {badge}
            </text>
            <text x={labelX + 14} y={labelY + 44} fill="#dffcff" fontSize="17" fontWeight="800">
              {label}
            </text>
            {hazard.vlm_explanation ? (
              <text x={labelX + 14} y={labelY + 64} fill="#7ff6ff" fontSize="13" fontWeight="600">
                {`AI：${compact(hazard.vlm_explanation, 28)}`}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

export default function VideoMonitor({
  mediaUrl,
  showVideo = false,
  loading = false,
  hazards = [],
  width = 1280,
  height = 720,
  badge,
  updatedAt,
  location,
  pendingReviews = 0,
  liveStreamEnabled = false,
  cameraRunning = false,
  cameraBusy = false,
  cameraStatus = "",
  cameraVideoRef,
  cameraCanvasRef,
  onToggleCamera
}) {
  const sortedHazards = sortHazards(hazards);
  const primaryHazard = sortedHazards[0];
  const meta = riskMeta(primaryHazard?.risk_level);
  const highRiskCount = hazards.filter((item) => normalizeRiskLevel(item.risk_level) === "高").length;
  const buttonLabel = cameraRunning ? "关闭摄像头" : "开启摄像头";

  return (
    <section className="hud-panel hud-monitor-panel bigscreen-enter bigscreen-delay-2">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="max-w-3xl">
          <p className="hud-eyebrow">Live Detection</p>
          <h3 className="mt-2 text-[1.5rem] font-semibold tracking-[0.08em] text-white">实时视频监控</h3>
          <p className="mt-2 text-sm leading-6 text-cyan-100/55">
            这是大屏的核心工作区。实时视频、检测框、风险等级和复核状态会在同一视图持续更新。
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="hud-chip hud-chip-live">LIVE</span>
          {badge ? <span className="hud-chip">{badge}</span> : null}
          {cameraStatus ? (
            <span className={`hud-chip ${cameraRunning ? "hud-chip-safe" : "hud-chip-warning"}`}>{cameraStatus}</span>
          ) : null}
          {onToggleCamera ? (
            <button
              type="button"
              onClick={onToggleCamera}
              disabled={cameraBusy}
              className={`hud-action-button ${cameraRunning ? "hud-action-button--danger" : ""}`}
            >
              {cameraBusy ? "连接中..." : buttonLabel}
            </button>
          ) : null}
        </div>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="hud-mini-stat">
          <span>当前目标</span>
          <strong>{hazards.length}</strong>
        </div>
        <div className="hud-mini-stat">
          <span>高风险</span>
          <strong>{highRiskCount}</strong>
        </div>
        <div className="hud-mini-stat">
          <span>待复核</span>
          <strong>{pendingReviews}</strong>
        </div>
        <div className="hud-mini-stat">
          <span>监控区域</span>
          <strong className="truncate text-[1.05rem]">{location || "默认区域"}</strong>
        </div>
      </div>

      <div className="mt-5 hud-monitor-frame">
        <div className="hud-monitor-grid" />
        <div className="hud-monitor-scanline" />
        <div className="hud-monitor-particles" />

        {liveStreamEnabled ? (
          <>
            <video ref={cameraVideoRef} autoPlay muted playsInline className="hud-monitor-media" />
            <canvas ref={cameraCanvasRef} className="hidden" aria-hidden="true" />
          </>
        ) : mediaUrl ? (
          showVideo ? (
            <video src={mediaUrl} autoPlay muted loop controls className="hud-monitor-media" />
          ) : (
            <img src={mediaUrl} alt="实时监控画面" className="hud-monitor-media" />
          )
        ) : (
          <div className="hud-monitor-placeholder">
            {loading ? "视频流加载中..." : "等待实时监控画面，点击右上角按钮可开启摄像头"}
          </div>
        )}

        <DetectionOverlay width={width} height={height} hazards={hazards} />

        <div className="hud-monitor-corners">
          <span />
          <span />
          <span />
          <span />
        </div>

        <div className="hud-stream-footer">
          <div className="hud-stream-status">
            <span className={`hud-stream-dot ${cameraRunning ? "is-live" : ""}`} />
            <span>{cameraRunning ? cameraStatus || "摄像头实时监控中" : "当前显示最近一次巡检画面"}</span>
          </div>
          <div className="text-xs uppercase tracking-[0.18em] text-white/42">更新于 {updatedAt || "--:--:--"}</div>
        </div>

        {primaryHazard ? (
          <div className={`hud-alert-badge ${meta.className}`}>
            <p className="text-xs uppercase tracking-[0.26em] text-white/70">AI 检测到重点风险</p>
            <h4 className="mt-2 text-xl font-semibold text-white">{primaryHazard.type || primaryHazard.hazard_type}</h4>
            <div className="mt-3 grid grid-cols-3 gap-2 text-xs text-white/80">
              <div className="hud-alert-kv">
                <span>置信度</span>
                <strong>{formatPercent(primaryHazard.confidence)}</strong>
              </div>
              <div className="hud-alert-kv">
                <span>风险等级</span>
                <strong>{meta.label}</strong>
              </div>
              <div className="hud-alert-kv">
                <span>更新时间</span>
                <strong>{updatedAt || "-"}</strong>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </section>
  );
}
