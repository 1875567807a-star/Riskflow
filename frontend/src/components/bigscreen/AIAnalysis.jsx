function splitSuggestion(value) {
  return String(value || "")
    .split(/[;；。\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function deriveAnalysis(hazard) {
  if (!hazard) {
    return {
      objectName: "等待目标",
      reason: "实时画面中还没有稳定的高风险目标，系统会在目标持续出现后自动生成分析。",
      consequence: "当前监控画面未发现明显异常。",
      suggestions: ["保持摄像头开启", "持续采集实时帧", "等待目标稳定后触发 AI 分析"]
    };
  }

  const hazardType = String(hazard.type || hazard.hazard_type || "未知隐患");
  const suggestions = splitSuggestion(hazard.suggestion);
  let objectName = hazard.location || hazardType;
  let consequence = "可能导致设备损坏、人员受伤或现场管理风险。";

  if (hazardType.includes("液体")) {
    objectName = "液体容器";
    consequence = "可能导致设备短路、漏电或停机。";
  } else if (hazardType.includes("通道")) {
    objectName = "通道障碍物";
    consequence = "可能影响通行效率和紧急疏散。";
  } else if (hazardType.includes("电源") || hazardType.includes("电线") || hazardType.includes("配电")) {
    objectName = "电气设备";
    consequence = "可能引发短路、过热或触电事故。";
  } else if (hazardType.includes("跌倒") || hazardType.includes("积液")) {
    objectName = "地面风险源";
    consequence = "可能导致人员滑倒、跌伤或设备损坏。";
  }

  return {
    objectName,
    reason: hazard.vlm_explanation || hazard.description || "AI 正在结合视觉目标与现场上下文生成风险解释。",
    consequence,
    suggestions: suggestions.length ? suggestions : ["立即排查现场", "确认风险源位置", "按标准流程完成整改"]
  };
}

export default function AIAnalysis({ hazard, updatedAt, pendingReviews = 0 }) {
  const analysis = deriveAnalysis(hazard);
  const hazardType = hazard?.type || hazard?.hazard_type || "实时分析";
  const confidence = Number(hazard?.confidence || 0);

  return (
    <section className="hud-panel bigscreen-enter bigscreen-delay-2 h-full">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="hud-eyebrow">AI Insight</p>
          <h3 className="mt-2 text-[1.15rem] font-semibold tracking-[0.08em] text-white">AI 风险研判</h3>
          <p className="mt-2 text-sm leading-6 text-cyan-100/55">
            围绕当前主目标输出风险原因、潜在后果和建议动作，作为右侧决策支持区。
          </p>
        </div>
        <span className="hud-chip">{pendingReviews > 0 ? `复核排队 ${pendingReviews}` : "已同步"}</span>
      </div>

      <div className="mt-5 rounded-[1.35rem] border border-cyan-400/12 bg-cyan-400/5 p-4">
        <div className="flex items-center justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-[0.24em] text-cyan-100/50">Current Target</p>
            <p className="mt-2 text-2xl font-semibold text-white">{hazardType}</p>
          </div>
          <div className="text-right">
            <p className="text-xs uppercase tracking-[0.24em] text-cyan-100/50">Confidence</p>
            <p className="mt-2 text-2xl font-semibold text-[#00E5FF]">{Math.round(confidence * 100)}%</p>
          </div>
        </div>
        <p className="mt-4 text-xs text-cyan-100/50">更新时间：{updatedAt || "-"}</p>
      </div>

      <div className="mt-5 space-y-4">
        <article className="hud-analysis-block">
          <p className="hud-analysis-label">检测对象</p>
          <p className="hud-analysis-value">{analysis.objectName}</p>
        </article>
        <article className="hud-analysis-block">
          <p className="hud-analysis-label">风险原因</p>
          <p className="hud-analysis-text">{analysis.reason}</p>
        </article>
        <article className="hud-analysis-block">
          <p className="hud-analysis-label">潜在后果</p>
          <p className="hud-analysis-text">{analysis.consequence}</p>
        </article>
        <article className="hud-analysis-block">
          <p className="hud-analysis-label">建议措施</p>
          <div className="space-y-2">
            {analysis.suggestions.slice(0, 3).map((item, idx) => (
              <p key={`${item}-${idx}`} className="hud-analysis-text">
                {idx + 1}. {item}
              </p>
            ))}
          </div>
        </article>
      </div>
    </section>
  );
}
