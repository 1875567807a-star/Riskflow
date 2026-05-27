import { useEffect, useRef } from "react";
import { toAssetUrl } from "../api";

function formatLogTime(value) {
  if (!value) return "-";
  try {
    return new Date(value).toLocaleString("zh-CN", { hour12: false });
  } catch {
    return String(value);
  }
}

export default function RealtimeHazardLog({ logs = [] }) {
  const wrapRef = useRef(null);

  useEffect(() => {
    if (!wrapRef.current || logs.length <= 3) return undefined;
    const target = wrapRef.current;
    const timer = window.setInterval(() => {
      if (!target) return;
      const maxScroll = Math.max(target.scrollHeight - target.clientHeight, 0);
      if (target.scrollTop >= maxScroll - 4) {
        target.scrollTop = 0;
      } else {
        target.scrollTop += 1;
      }
    }, 60);
    return () => window.clearInterval(timer);
  }, [logs]);

  if (!logs.length) {
    return (
      <div className="rounded-[1.25rem] border border-cyan-500/20 bg-[#091120] px-4 py-10 text-center text-sm leading-7 text-cyan-100/65">
        当前还没有实时隐患日志。
      </div>
    );
  }

  return (
    <div ref={wrapRef} className="max-h-[480px] overflow-hidden rounded-[1.25rem] border border-cyan-500/20 bg-[#091120] p-3">
      <div className="space-y-3">
        {logs.map((item) => (
          <article key={item.id} className="rounded-[1rem] border border-cyan-400/10 bg-[#0c1628] p-3 text-cyan-50/88">
            <div className="flex gap-3">
              <div className="h-16 w-24 flex-none overflow-hidden rounded-xl border border-cyan-500/10 bg-[#050a14]">
                {item.image_path ? (
                  <img src={toAssetUrl(item.image_path)} alt={item.risk_type} className="h-full w-full object-cover" />
                ) : (
                  <div className="flex h-full items-center justify-center text-[11px] text-cyan-100/40">无抓拍图</div>
                )}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <p className="truncate text-sm font-semibold text-white">{item.risk_type}</p>
                  <span className="rounded-full border border-red-500/30 bg-red-500/10 px-2 py-0.5 text-[11px] text-red-300">
                    {item.risk_level}风险
                  </span>
                </div>
                <p className="mt-1 text-[12px] text-cyan-100/60">{formatLogTime(item.time)} · {item.location || "未标注区域"}</p>
                <p className="mt-2 max-h-10 overflow-hidden text-[12px] leading-5 text-cyan-100/78">
                  {item.vlm_explanation || "等待 AI 输出复核解释。"}
                </p>
              </div>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
