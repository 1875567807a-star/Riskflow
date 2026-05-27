import { useEffect, useRef } from "react";
import { toAssetUrl } from "../../api";

function formatTime(value) {
  if (!value) return "-";
  try {
    return new Date(value).toLocaleTimeString("zh-CN", { hour12: false });
  } catch {
    return String(value);
  }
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
  if (normalized === "高") return { label: "高风险", className: "hud-log-danger" };
  if (normalized === "中") return { label: "中风险", className: "hud-log-warning" };
  return { label: "低风险", className: "hud-log-safe" };
}

export default function LogPanel({ logs = [] }) {
  const wrapRef = useRef(null);

  useEffect(() => {
    if (!wrapRef.current || logs.length < 4) return undefined;
    const target = wrapRef.current;
    const timer = window.setInterval(() => {
      const maxScroll = Math.max(target.scrollHeight - target.clientHeight, 0);
      if (target.scrollTop >= maxScroll - 4) {
        target.scrollTop = 0;
      } else {
        target.scrollTop += 1;
      }
    }, 60);
    return () => window.clearInterval(timer);
  }, [logs]);

  return (
    <section className="hud-panel bigscreen-enter bigscreen-delay-3">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="hud-eyebrow">Realtime Feed</p>
          <h3 className="mt-2 text-[1.15rem] font-semibold tracking-[0.08em] text-white">实时隐患日志</h3>
          <p className="mt-2 text-sm leading-6 text-cyan-100/55">
            底部统一展示最近事件、位置与 AI 说明，方便答辩时作为动态证据流补充主监控画面。
          </p>
        </div>
        <span className="hud-chip">{logs.length} 条</span>
      </div>

      <div ref={wrapRef} className="mt-5 max-h-[420px] space-y-4 overflow-hidden pr-1 xl:max-h-[360px]">
        {logs.length ? (
          logs.map((item) => {
            const meta = riskMeta(item.risk_level);
            return (
              <article key={item.id} className={`hud-log-card ${meta.className}`}>
                <div className="flex gap-4">
                  <div className="h-[88px] w-[118px] flex-none overflow-hidden rounded-[1rem] border border-cyan-400/15 bg-[#07111f]">
                    {item.image_path ? (
                      <img src={toAssetUrl(item.image_path)} alt={item.risk_type} className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full items-center justify-center text-xs text-cyan-100/40">No Image</div>
                    )}
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="hud-log-badge">{meta.label}</span>
                      <span className="text-xs uppercase tracking-[0.2em] text-cyan-100/40">{formatTime(item.time)}</span>
                    </div>
                    <h4 className="mt-2 truncate text-base font-semibold text-white">{item.risk_type}</h4>
                    <p className="mt-1 text-sm text-cyan-100/55">位置：{item.location || "未标注"}</p>
                    <p className="mt-3 text-sm leading-6 text-cyan-50/82">
                      {item.vlm_explanation || "AI 正在结合视觉结果生成风险解释。"}
                    </p>
                  </div>
                </div>
              </article>
            );
          })
        ) : (
          <div className="rounded-[1.2rem] border border-dashed border-cyan-400/20 bg-cyan-400/5 px-4 py-10 text-center text-sm text-cyan-100/55">
            暂无实时隐患日志。
          </div>
        )}
      </div>
    </section>
  );
}
