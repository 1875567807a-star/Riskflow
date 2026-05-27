import { useEffect, useRef, useState } from "react";

let echartsLoader;

function cn(...tokens) {
  return tokens.filter(Boolean).join(" ");
}

function loadEcharts() {
  if (!echartsLoader) {
    echartsLoader = Promise.all([
      import("echarts/core"),
      import("echarts/charts"),
      import("echarts/components"),
      import("echarts/renderers")
    ]).then(([core, charts, components, renderers]) => {
      const { use } = core;
      const { LineChart, PieChart, BarChart, GaugeChart } = charts;
      const {
        TitleComponent,
        TooltipComponent,
        GridComponent,
        LegendComponent,
        DatasetComponent,
        TransformComponent
      } = components;
      const { CanvasRenderer } = renderers;

      use([
        TitleComponent,
        TooltipComponent,
        GridComponent,
        LegendComponent,
        DatasetComponent,
        TransformComponent,
        LineChart,
        PieChart,
        BarChart,
        GaugeChart,
        CanvasRenderer
      ]);

      return core;
    });
  }

  return echartsLoader;
}

export default function EchartsPanel({
  option,
  height = 320,
  panelClassName = "",
  loadingClassName = "",
  chartClassName = ""
}) {
  const chartRef = useRef(null);
  const chartInstanceRef = useRef(null);
  const [state, setState] = useState("loading");

  useEffect(() => {
    let disposed = false;
    let resize;

    loadEcharts()
      .then((echarts) => {
        if (disposed || !chartRef.current) return;

        if (!chartInstanceRef.current) {
          chartInstanceRef.current = echarts.init(chartRef.current);
        }

        chartInstanceRef.current.setOption(option, true);
        setState("ready");

        resize = () => chartInstanceRef.current?.resize();
        window.addEventListener("resize", resize);
      })
      .catch(() => {
        if (!disposed) {
          setState("error");
        }
      });

    return () => {
      disposed = true;
      if (resize) {
        window.removeEventListener("resize", resize);
      }
    };
  }, [option]);

  useEffect(() => {
    return () => {
      chartInstanceRef.current?.dispose();
      chartInstanceRef.current = null;
    };
  }, []);

  return (
    <div
      className={cn(
        "relative w-full overflow-hidden rounded-[1.6rem] border border-slate-200/80 bg-[linear-gradient(180deg,rgba(255,255,255,0.98),rgba(245,249,252,0.94))] shadow-[0_20px_40px_-34px_rgba(15,23,42,0.28)]",
        panelClassName
      )}
      style={{ height }}
    >
      {state !== "ready" && (
        <div
          className={cn(
            "absolute inset-0 flex items-center justify-center bg-white/82 text-sm text-slate-500 backdrop-blur-sm",
            loadingClassName
          )}
        >
          {state === "error" ? "图表加载失败" : "图表加载中..."}
        </div>
      )}
      <div ref={chartRef} style={{ height }} className={cn("w-full", chartClassName)} />
    </div>
  );
}
