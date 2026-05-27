import AIAnalysis from "./AIAnalysis";
import HazardChart from "./HazardChart";
import LogPanel from "./LogPanel";
import RiskGauge from "./RiskGauge";
import VideoMonitor from "./VideoMonitor";

function cn(...tokens) {
  return tokens.filter(Boolean).join(" ");
}

function RectificationPanel({ value, pendingReviews }) {
  const percent = Math.max(0, Math.min(100, Number(value || 0)));

  return (
    <section className="hud-panel bigscreen-enter bigscreen-delay-2">
      <div className="flex items-center justify-between gap-4">
        <div>
          <p className="hud-eyebrow">Closed Loop</p>
          <h3 className="mt-2 text-[1.15rem] font-semibold tracking-[0.08em] text-white">整改闭环效率</h3>
        </div>
        <span className={cn("hud-chip", percent >= 85 ? "hud-chip-safe" : percent >= 60 ? "hud-chip-warning" : "hud-chip-danger")}>
          {percent >= 85 ? "高效" : percent >= 60 ? "跟进中" : "待提升"}
        </span>
      </div>

      <div className="mt-5 grid gap-5 md:grid-cols-[160px_minmax(0,1fr)]">
        <div
          className="relative mx-auto flex h-36 w-36 items-center justify-center rounded-full"
          style={{
            background: `conic-gradient(#00FFA6 ${percent * 3.6}deg, rgba(0,229,255,0.12) 0deg)`
          }}
        >
          <div className="absolute inset-[12px] rounded-full bg-[#07111f]" />
          <div className="relative text-center">
            <p className="text-[38px] font-black leading-none text-[#00E5FF]">{percent}%</p>
            <p className="mt-2 text-xs uppercase tracking-[0.22em] text-cyan-100/50">Closed Loop</p>
          </div>
        </div>

        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="hud-stat-block">
              <span className="hud-stat-label">整改闭环率</span>
              <span className="hud-stat-value text-white">{percent}%</span>
            </div>
            <div className="hud-stat-block">
              <span className="hud-stat-label">待 AI 复核</span>
              <span className="hud-stat-value text-[#00E5FF]">{pendingReviews}</span>
            </div>
          </div>

          <p className="text-sm leading-6 text-cyan-100/60">
            这里突出发现问题、推动整改、复核留痕的闭环执行能力，适合答辩时说明治理价值。
          </p>
        </div>
      </div>
    </section>
  );
}

function DeviceOpsPanel({ deviceOverview }) {
  const summary = deviceOverview?.summary || {};
  const devices = deviceOverview?.devices || [];
  const sensors = deviceOverview?.sensor_readings || [];
  const alerts = deviceOverview?.alerts || [];
  const alertDevices = devices.filter((item) => item.status === "告警" || item.status === "关注").slice(0, 3);
  const abnormalSensors = sensors.filter((item) => item.status !== "正常").slice(0, 3);
  const rows = [...alertDevices, ...abnormalSensors].slice(0, 4);

  return (
    <section className="hud-panel bigscreen-enter bigscreen-delay-4">
      <div className="flex items-center justify-between gap-4">
        <div>
          <p className="hud-eyebrow">Device Ops</p>
          <h3 className="mt-2 text-[1.15rem] font-semibold tracking-[0.08em] text-white">设备与传感器管控</h3>
        </div>
        <span className={cn("hud-chip", summary.alert_devices ? "hud-chip-danger" : summary.warning_devices ? "hud-chip-warning" : "hud-chip-safe")}>
          {summary.alert_devices ? "告警" : summary.warning_devices ? "关注" : "在线"}
        </span>
      </div>

      <div className="mt-5 grid grid-cols-3 gap-3">
        <div className="hud-stat-block">
          <span className="hud-stat-label">在线设备</span>
          <span className="hud-stat-value text-white">{summary.online_devices || 0}/{summary.total_devices || 0}</span>
        </div>
        <div className="hud-stat-block">
          <span className="hud-stat-label">主动告警</span>
          <span className="hud-stat-value text-[#FF4D4F]">{summary.active_alerts || 0}</span>
        </div>
        <div className="hud-stat-block">
          <span className="hud-stat-label">覆盖评分</span>
          <span className="hud-stat-value text-[#00FFA6]">{summary.coverage_score ?? 100}</span>
        </div>
      </div>

      <div className="mt-4 space-y-2">
        {rows.length ? (
          rows.map((item, idx) => (
            <div key={`${item.id || item.key}-${idx}`} className="rounded-2xl border border-cyan-300/10 bg-white/[0.04] px-3 py-2">
              <div className="flex items-center justify-between gap-3">
                <span className="min-w-0 truncate text-xs text-cyan-50/78">{item.name}</span>
                <span className={cn("rounded-full px-2 py-0.5 text-[0.65rem]", item.status === "告警" ? "bg-red-500/15 text-red-100" : "bg-amber-400/15 text-amber-100")}>
                  {item.status}
                </span>
              </div>
              <p className="mt-1 truncate text-[0.68rem] text-cyan-100/42">
                {"location" in item ? item.location : `${item.value}${item.unit || ""} / 阈值 ${item.threshold}${item.unit || ""}`}
              </p>
            </div>
          ))
        ) : (
          <div className="rounded-2xl border border-cyan-300/10 bg-white/[0.04] px-3 py-4 text-center text-xs text-cyan-100/48">
            设备与传感器状态稳定
          </div>
        )}
      </div>

      {alerts[0] && <p className="mt-3 text-xs leading-6 text-cyan-100/58">最新联动：{alerts[0].title}</p>}
    </section>
  );
}

function KpiCard({ label, value, suffix, hint }) {
  return (
    <article className="hud-kpi-card">
      <p className="hud-kpi-label">{label}</p>
      <div className="mt-4 flex items-end gap-2">
        <p className="hud-kpi-value">{value}</p>
        {suffix ? <span className="pb-2 text-sm text-cyan-100/55">{suffix}</span> : null}
      </div>
      <p className="mt-3 text-xs leading-6 text-cyan-100/45">{hint}</p>
    </article>
  );
}

function DashboardHeader({
  currentTime,
  runningDays,
  temperature,
  humidity,
  fullscreenEnabled,
  onToggleFullscreen
}) {
  return (
    <header className="hud-header bigscreen-enter">
      <div className="max-w-4xl">
        <p className="hud-system-tag">RISKFLOW SAFETY COMMAND CENTER</p>
        <h1 className="mt-3 text-[2.5rem] font-semibold tracking-[0.12em] text-white">校园安全智能巡检指挥大屏</h1>
        <p className="mt-2 text-base tracking-[0.16em] text-cyan-100/78">RiskFlow AI Safety Operations Console</p>
        <p className="mt-4 text-sm leading-7 text-cyan-50/62">
          聚焦实时监控、环境感知、设备管控、风险研判和整改闭环，把视频巡检能力放在视觉中心，其余模块围绕它提供摘要与决策支持。
        </p>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-3">
        <div className="hud-info-chip">
          <span>当前时间</span>
          <strong>{currentTime}</strong>
        </div>
        <div className="hud-info-chip">
          <span>运行环境</span>
          <strong>{runningDays} 天 · {temperature}℃ · {humidity}%</strong>
        </div>
        <button type="button" onClick={onToggleFullscreen} className="hud-action-button">
          {fullscreenEnabled ? "退出全屏" : "进入全屏"}
        </button>
        <a href="/" className="hud-secondary-button">
          返回控制台
        </a>
      </div>
    </header>
  );
}

export default function Dashboard({
  fullscreenEnabled,
  onToggleFullscreen,
  currentTime,
  runningDays,
  temperature,
  humidity,
  kpis,
  distributionOption,
  trendOption,
  video,
  analysis,
  riskGauge,
  rectificationRate,
  pendingReviews,
  logs,
  deviceOverview
}) {
  const particles = new Array(18).fill(null);

  return (
    <div className="hud-screen">
      <div className="hud-screen__grid" />
      <div className="hud-screen__glow" />
      <div className="hud-particle-layer" aria-hidden="true">
        {particles.map((_, idx) => (
          <span
            key={`particle-${idx}`}
            className="hud-particle"
            style={{
              left: `${(idx * 13) % 100}%`,
              animationDelay: `${(idx % 6) * 0.8}s`,
              animationDuration: `${10 + (idx % 5) * 2}s`
            }}
          />
        ))}
      </div>

      <div className="relative mx-auto flex min-h-screen max-w-[1920px] flex-col px-5 py-5 xl:px-7">
        <DashboardHeader
          currentTime={currentTime}
          runningDays={runningDays}
          temperature={temperature}
          humidity={humidity}
          fullscreenEnabled={fullscreenEnabled}
          onToggleFullscreen={onToggleFullscreen}
        />

        <main className="mt-5 flex-1 space-y-5">
          <section className="grid gap-5 xl:grid-cols-[320px_minmax(0,1.6fr)_360px] 2xl:grid-cols-[340px_minmax(0,1.78fr)_380px]">
            <aside className="space-y-5">
              <section className="hud-panel bigscreen-enter bigscreen-delay-1">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="hud-eyebrow">Inspection KPI</p>
                    <h3 className="mt-2 text-[1.2rem] font-semibold tracking-[0.08em] text-white">AI 巡检概况</h3>
                  </div>
                  <span className="hud-chip">24H</span>
                </div>

                <div className="mt-5 grid gap-4 sm:grid-cols-2 xl:grid-cols-1 2xl:grid-cols-2">
                  {kpis.map((item) => (
                    <KpiCard key={item.label} {...item} />
                  ))}
                </div>
              </section>

              <HazardChart
                title="隐患类型分布"
                subtitle="用类型占比快速说明当前治理重点。"
                badge="Distribution"
                option={distributionOption}
                height={300}
                className="bigscreen-delay-2"
              />
            </aside>

            <section className="min-w-0">
              <VideoMonitor {...video} />
            </section>

            <aside className="space-y-5">
              <AIAnalysis {...analysis} />
              <RiskGauge {...riskGauge} />
            </aside>
          </section>

          <section className="grid gap-5 xl:grid-cols-[minmax(0,1.05fr)_340px_340px] 2xl:grid-cols-[minmax(0,1.12fr)_380px_380px]">
            <HazardChart
              title="今日隐患趋势"
              subtitle="按时间轴追踪波动，用于说明实时风险变化与治理效果。"
              badge="Trend"
              option={trendOption}
              height={300}
              className="bigscreen-delay-3"
            />
            <RectificationPanel value={rectificationRate} pendingReviews={pendingReviews} />
            <DeviceOpsPanel deviceOverview={deviceOverview} />
          </section>

          <LogPanel logs={logs} />
        </main>
      </div>
    </div>
  );
}
