import EchartsPanel from "../EchartsPanel";

function riskTone(value) {
  if (value >= 70) return "危险";
  if (value >= 40) return "警告";
  return "安全";
}

export default function RiskGauge({ option, value, scoreLevel, safetyScore }) {
  const tone = riskTone(value);

  return (
    <section className="hud-panel bigscreen-enter bigscreen-delay-1">
      <div className="flex items-center justify-between gap-4">
        <div>
          <p className="hud-eyebrow">Risk Gauge</p>
          <h3 className="mt-2 text-[1.15rem] font-semibold tracking-[0.08em] text-white">AI 风险指数</h3>
        </div>
        <span className={`hud-chip ${tone === "危险" ? "hud-chip-danger" : tone === "警告" ? "hud-chip-warning" : "hud-chip-safe"}`}>
          {tone}
        </span>
      </div>

      <div className="mt-5">
        <EchartsPanel
          option={option}
          height={250}
          panelClassName="border-cyan-400/10 bg-[radial-gradient(circle_at_top,rgba(0,229,255,0.08),transparent_50%),linear-gradient(180deg,rgba(8,23,44,0.82),rgba(4,13,24,0.96))]"
          loadingClassName="bg-[#081427]/85 text-cyan-100/65"
        />
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="hud-stat-block">
          <span className="hud-stat-label">当前指数</span>
          <span className="hud-stat-value text-[#00E5FF]">{value}</span>
        </div>
        <div className="hud-stat-block">
          <span className="hud-stat-label">环境评分</span>
          <span className="hud-stat-value text-white">{safetyScore}</span>
        </div>
      </div>

      <div className="mt-3 rounded-[1.1rem] border border-cyan-400/10 bg-cyan-400/5 px-4 py-3 text-sm leading-6 text-cyan-50/80">
        当前场景状态：{scoreLevel || "安全"}。指数由安全评分、实时隐患数量和高风险占比综合计算。
      </div>
    </section>
  );
}
