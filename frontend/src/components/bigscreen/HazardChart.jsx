import EchartsPanel from "../EchartsPanel";

function cn(...tokens) {
  return tokens.filter(Boolean).join(" ");
}

export default function HazardChart({
  title,
  subtitle,
  badge,
  option,
  height = 300,
  className = ""
}) {
  return (
    <section className={cn("hud-panel bigscreen-enter", className)}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="hud-eyebrow">Data Vision</p>
          <h3 className="mt-2 text-[1.15rem] font-semibold tracking-[0.08em] text-white">{title}</h3>
          {subtitle ? <p className="mt-2 text-sm leading-6 text-cyan-100/55">{subtitle}</p> : null}
        </div>
        {badge ? <span className="hud-chip">{badge}</span> : null}
      </div>
      <div className="mt-5">
        <EchartsPanel
          option={option}
          height={height}
          panelClassName="border-cyan-400/10 bg-[radial-gradient(circle_at_top,rgba(0,229,255,0.08),transparent_55%),linear-gradient(180deg,rgba(8,23,44,0.86),rgba(5,15,30,0.96))]"
          loadingClassName="bg-[#081427]/85 text-cyan-100/65"
        />
      </div>
    </section>
  );
}
