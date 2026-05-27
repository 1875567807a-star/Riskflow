function formatScore(value) {
  const num = Number(value || 0);
  if (!Number.isFinite(num)) return "0";
  return String(Math.round(num));
}

function formatList(items = []) {
  return items.filter(Boolean).slice(0, 4);
}

function Chip({ children, tone = "slate" }) {
  const styles = {
    sky: "border-sky-200 bg-sky-50 text-sky-700",
    indigo: "border-indigo-200 bg-indigo-50 text-indigo-700",
    amber: "border-amber-200 bg-amber-50 text-amber-700",
    emerald: "border-emerald-200 bg-emerald-50 text-emerald-700",
    slate: "border-slate-200 bg-white text-slate-600"
  };

  return (
    <span className={`rounded-full border px-2.5 py-1 text-xs font-medium ${styles[tone] || styles.slate}`}>
      {children}
    </span>
  );
}

function InfoBlock({ title, description, children, tone = "white" }) {
  const toneClass =
    tone === "sky"
      ? "border-sky-200 bg-sky-50/70"
      : tone === "emerald"
        ? "border-emerald-200 bg-emerald-50/70"
        : "border-slate-200 bg-white";

  return (
    <section className={`rounded-[1.5rem] border p-4 ${toneClass}`}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.18em] text-slate-500">{title}</p>
          {description ? <p className="mt-2 text-sm leading-7 text-slate-700">{description}</p> : null}
        </div>
      </div>
      {children ? <div className="mt-4">{children}</div> : null}
    </section>
  );
}

function TextList({ items = [], prefix }) {
  const normalized = formatList(items);
  if (!normalized.length) return null;

  return (
    <div className="space-y-2">
      {normalized.map((item, idx) => (
        <p key={`${item}-${idx}`} className="text-sm leading-7 text-slate-600">
          {prefix ? `${prefix}${idx + 1}：` : `${idx + 1}. `}
          {item}
        </p>
      ))}
    </div>
  );
}

export default function HazardAgentPanel({
  hazard,
  busyKey,
  riskAssessment,
  rectificationAdvice,
  knowledgeExplanation,
  onAssessRisk,
  onRefreshSuggestion,
  onExplainRisk
}) {
  if (!hazard) {
    return (
      <div className="rounded-[1.7rem] border border-dashed border-slate-300 bg-slate-50 px-5 py-12 text-center text-sm leading-7 text-slate-500">
        选择一个隐患后，这里会展示 RiskFlow Agent 的风险量化、整改策略和证据解释。
      </div>
    );
  }

  const activeRisk = riskAssessment || {};
  const activeKnowledge = knowledgeExplanation || {};
  const activeSuggestion = rectificationAdvice || {};

  const riskLevel = activeRisk.risk_level || hazard.risk_level || "中";
  const riskScore =
    activeRisk.risk_score ??
    activeKnowledge.risk_score ??
    activeSuggestion.risk_score ??
    hazard.risk_score ??
    0;
  const priority = activeRisk.governance_priority || activeSuggestion.governance_priority || hazard.governance_priority;
  const sceneProfile =
    activeRisk.scene_profile ||
    activeSuggestion.scene_profile ||
    activeKnowledge.scene_profile ||
    hazard.scene_profile;
  const evidenceItems = activeRisk.evidence_items || activeKnowledge.evidence_items || hazard.evidence_items || [];
  const measures = activeSuggestion.measures || [];
  const consequences = activeKnowledge.possible_consequences || [];
  const preventionFocus = activeKnowledge.prevention_focus || [];

  const hazardTitle = hazard.type || hazard.hazard_type || "未知隐患";
  const sceneSummary = hazard.scene_description || hazard.location || "未提供场景描述";
  const riskReason =
    activeRisk.risk_reason ||
    hazard.governance_summary ||
    "系统已结合场景画像、置信度、证据项和闭环压力完成本次风险量化。";
  const suggestionText =
    activeSuggestion.suggestion || hazard.suggestion || "点击上方按钮后生成可执行的整改动作与责任建议。";
  const explanationText =
    activeKnowledge.risk_reason || "点击上方按钮后生成该隐患的风险成因、后果与重点关注项。";

  return (
    <div className="space-y-4">
      <section className="overflow-hidden rounded-[1.75rem] border border-slate-200 bg-[linear-gradient(180deg,rgba(255,255,255,0.98),rgba(244,248,252,0.95))] p-5 shadow-[0_22px_45px_-38px_rgba(15,23,42,0.45)]">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <Chip tone="sky">RiskFlow Agent</Chip>
              <Chip>{hazardTitle}</Chip>
              <Chip tone={riskLevel === "高" ? "amber" : riskLevel === "低" ? "emerald" : "indigo"}>
                {riskLevel}风险
              </Chip>
              {priority ? <Chip tone="indigo">{priority}</Chip> : null}
            </div>
            <p className="mt-4 text-2xl font-semibold tracking-[-0.04em] text-slate-950">
              综合风险分 {formatScore(riskScore)}
            </p>
            <p className="mt-3 text-sm leading-7 text-slate-600">{sceneSummary}</p>
            {sceneProfile?.name ? <p className="mt-2 text-xs uppercase tracking-[0.18em] text-slate-500">场景画像：{sceneProfile.name}</p> : null}
          </div>

          <div className="grid min-w-[220px] gap-3 sm:grid-cols-3 xl:grid-cols-1">
            <button
              type="button"
              onClick={onAssessRisk}
              disabled={busyKey === "risk"}
              className="rounded-[1.1rem] bg-slate-950 px-4 py-3 text-sm font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {busyKey === "risk" ? "分析中..." : "风险量化"}
            </button>
            <button
              type="button"
              onClick={onRefreshSuggestion}
              disabled={busyKey === "suggestion"}
              className="rounded-[1.1rem] bg-sky-600 px-4 py-3 text-sm font-medium text-white transition hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {busyKey === "suggestion" ? "生成中..." : "整改建议"}
            </button>
            <button
              type="button"
              onClick={onExplainRisk}
              disabled={busyKey === "knowledge"}
              className="rounded-[1.1rem] bg-emerald-600 px-4 py-3 text-sm font-medium text-white transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {busyKey === "knowledge" ? "解释中..." : "风险解释"}
            </button>
          </div>
        </div>

        <div className="mt-5 grid gap-3 md:grid-cols-3">
          <div className="rounded-[1.3rem] border border-slate-200 bg-white p-4">
            <p className="text-xs uppercase tracking-[0.16em] text-slate-500">风险等级</p>
            <p className="mt-2 text-xl font-semibold text-slate-950">{riskLevel}</p>
          </div>
          <div className="rounded-[1.3rem] border border-slate-200 bg-white p-4">
            <p className="text-xs uppercase tracking-[0.16em] text-slate-500">优先级</p>
            <p className="mt-2 text-xl font-semibold text-slate-950">{priority || "待评估"}</p>
          </div>
          <div className="rounded-[1.3rem] border border-slate-200 bg-white p-4">
            <p className="text-xs uppercase tracking-[0.16em] text-slate-500">证据项</p>
            <p className="mt-2 text-xl font-semibold text-slate-950">{evidenceItems.length}</p>
          </div>
        </div>
      </section>

      <InfoBlock title="Risk Assessment" description={riskReason} tone="sky">
        {evidenceItems.length ? (
          <div className="grid gap-3 sm:grid-cols-2">
            {formatList(evidenceItems).map((item, idx) => (
              <div key={`${item}-${idx}`} className="rounded-[1.15rem] border border-sky-200 bg-white px-4 py-3 text-sm leading-7 text-slate-700">
                <p className="text-xs uppercase tracking-[0.16em] text-slate-500">证据 {idx + 1}</p>
                <p className="mt-2">{item}</p>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm leading-7 text-slate-600">当前还没有可展示的结构化证据项。</p>
        )}
      </InfoBlock>

      <InfoBlock title="Rectification Plan" description={suggestionText}>
        {measures.length ? (
          <TextList items={measures} />
        ) : (
          <p className="text-sm leading-7 text-slate-600">暂无拆分后的执行步骤，建议先运行“整改建议”。</p>
        )}
      </InfoBlock>

      <InfoBlock title="Risk Explanation" description={explanationText} tone="emerald">
        {consequences.length ? <TextList items={consequences} prefix="后果 " /> : null}
        {preventionFocus.length ? (
          <div className={consequences.length ? "mt-4" : ""}>
            <TextList items={preventionFocus} prefix="重点 " />
          </div>
        ) : null}
        {!consequences.length && !preventionFocus.length ? (
          <p className="text-sm leading-7 text-slate-600">当前还没有更多解释内容，建议先运行“风险解释”。</p>
        ) : null}
      </InfoBlock>
    </div>
  );
}
