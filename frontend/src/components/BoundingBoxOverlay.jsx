const riskColorMap = {
  高: "#ef4444",
  中: "#f59e0b",
  低: "#22c55e"
};

function formatConfidence(value) {
  const num = Number(value);
  if (Number.isNaN(num)) return "0.00";
  return num.toFixed(2);
}

function getBoxKey(item, idx) {
  return String(item.boxKey ?? item.id ?? `${item.type || item.hazard_type || "hazard"}-${idx}`);
}

function compactText(value, limit = 22) {
  const text = String(value || "").trim();
  if (!text) return "";
  if (text.length <= limit) return text;
  return `${text.slice(0, limit)}...`;
}

function clamp(value, min, max) {
  return Math.max(min, Math.min(value, max));
}

export default function BoundingBoxOverlay({ width, height, boxes = [], activeKey = null }) {
  if (!width || !height || !boxes.length) return null;

  return (
    <svg
      className="pointer-events-none absolute inset-0 h-full w-full"
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="xMidYMid meet"
    >
      {boxes.map((item, idx) => {
        const [x1, y1, x2, y2] = item.bbox || [0, 0, 0, 0];
        const key = getBoxKey(item, idx);
        const isActive = !activeKey || activeKey === key;
        const color = riskColorMap[item.risk_level] || "#189df8";
        const confidence = formatConfidence(item.confidence);
        const score = Number(item.risk_score || 0);
        const scoreText = Number.isFinite(score) && score > 0 ? ` ${Math.round(score)}分` : "";
        const label = `${item.type || item.hazard_type} ${item.risk_level}风险${scoreText} ${confidence}`;
        const explanation = compactText(item.vlm_explanation, 24);
        const boxWidth = Math.max(x2 - x1, 1);
        const boxHeight = Math.max(y2 - y1, 1);
        const labelFontSize = clamp(Math.round(width * 0.018), 18, 30);
        const explanationFontSize = clamp(labelFontSize - 2, 16, 28);
        const labelHeight = labelFontSize + 16;
        const explanationHeight = explanation ? explanationFontSize + 16 : 0;
        const labelWidth = Math.max(260, Math.round(label.length * labelFontSize * 0.95));
        const explanationWidth = explanation
          ? Math.max(300, Math.round((`AI复核：${explanation}`).length * explanationFontSize * 0.95))
          : 0;
        const labelX = clamp(x1, 8, Math.max(8, width - labelWidth - 8));
        const explanationX = clamp(x1, 8, Math.max(8, width - explanationWidth - 8));
        const labelY = y1 > labelHeight + 12 ? y1 - 10 : y1 + labelHeight + 8;
        const labelRectY = labelY - labelHeight + 2;
        const explanationRectY = labelY + 8;

        return (
          <g key={key} opacity={isActive ? 1 : 0.28}>
            <rect
              x={x1}
              y={y1}
              width={boxWidth}
              height={boxHeight}
              fill={isActive ? `${color}12` : "transparent"}
              stroke={color}
              strokeWidth={isActive ? "3" : "2"}
              strokeDasharray={isActive ? "0" : "8 6"}
              rx="6"
            />
            <rect
              x={labelX}
              y={labelRectY}
              width={labelWidth}
              height={labelHeight}
              fill={color}
              opacity="0.98"
              rx="10"
            />
            <text
              x={labelX + 12}
              y={labelY - 8}
              fill="#ffffff"
              fontSize={labelFontSize}
              fontWeight="800"
              paintOrder="stroke"
              stroke="rgba(15, 23, 42, 0.35)"
              strokeWidth="2"
            >
              {label}
            </text>
            {explanation && (
              <>
                <rect
                  x={explanationX}
                  y={explanationRectY}
                  width={explanationWidth}
                  height={explanationHeight}
                  fill="#0f172a"
                  opacity="0.96"
                  rx="10"
                />
                <text
                  x={explanationX + 12}
                  y={explanationRectY + explanationFontSize}
                  fill="#67e8f9"
                  fontSize={explanationFontSize}
                  fontWeight="700"
                  paintOrder="stroke"
                  stroke="rgba(15, 23, 42, 0.45)"
                  strokeWidth="1.8"
                >
                  {`AI复核：${explanation}`}
                </text>
              </>
            )}
          </g>
        );
      })}
    </svg>
  );
}
