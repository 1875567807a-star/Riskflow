function formatTime(value) {
  if (!value) return "-";
  try {
    return new Date(value).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return String(value);
  }
}

function ReportCard({ title, children }) {
  return (
    <section className="rounded-[1.5rem] border border-slate-200 bg-white p-5 shadow-[0_18px_35px_-32px_rgba(15,23,42,0.32)]">
      <p className="text-xs uppercase tracking-[0.18em] text-slate-500">{title}</p>
      <div className="mt-3 text-sm leading-7 text-slate-700">{children}</div>
    </section>
  );
}

export default function ReportSections({ report }) {
  const sections = report?.sections || {};
  const suggestions = sections.rectification_suggestions || [];

  if (!report) {
    return (
      <div className="rounded-[1.7rem] border border-dashed border-slate-300 bg-slate-50 px-6 py-20 text-center text-sm leading-7 text-slate-500">
        还没有生成报告。选择巡检记录并点击“生成 AI 巡检报告”后，这里会显示可提交的正式内容。
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <section className="rounded-[1.6rem] border border-slate-200 bg-[linear-gradient(180deg,rgba(248,251,255,0.98),rgba(241,246,252,0.94))] p-5">
        <p className="text-xs uppercase tracking-[0.24em] text-slate-500">{sections.title || "AI 巡检报告"}</p>
        <p className="mt-3 text-sm text-slate-600">生成时间：{formatTime(report.created_at)}</p>
      </section>

      <div className="grid gap-4 xl:grid-cols-3">
        <ReportCard title="Inspection Report">
          {sections.inspection_report || "暂无巡检摘要。"}
        </ReportCard>
        <ReportCard title="Risk Analysis">
          {sections.risk_analysis || "暂无风险分析内容。"}
        </ReportCard>
        <ReportCard title="Rectification Suggestions">
          {suggestions.length ? (
            <div className="space-y-2">
              {suggestions.map((item, idx) => (
                <p key={`${item}-${idx}`}>{idx + 1}. {item}</p>
              ))}
            </div>
          ) : (
            <p>暂无整改建议摘要。</p>
          )}
        </ReportCard>
      </div>

      {sections.summary ? (
        <section className="rounded-[1.5rem] border border-sky-200 bg-sky-50/80 p-5 text-sm leading-7 text-sky-900">
          <p className="text-xs uppercase tracking-[0.18em] text-sky-700">Summary</p>
          <p className="mt-3">{sections.summary}</p>
        </section>
      ) : null}

      <section className="rounded-[1.6rem] border border-slate-200 bg-white p-6">
        <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Full Report</p>
        <pre className="mt-4 whitespace-pre-wrap text-sm leading-8 text-slate-700">{report.content}</pre>
      </section>
    </div>
  );
}
