/**
 * Reusable dark-themed Tremor custom tooltip with per-series formatting.
 */
export default function ChartTooltip({
  payload,
  active,
  label,
  colorMap = {},
  formatValue = (name, value) => String(value),
}) {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="rounded-lg border border-slate-700 bg-slate-950/95 px-3 py-2 text-xs shadow-lg">
      <p className="mb-1.5 font-semibold text-slate-100">{label}</p>
      <div className="space-y-1">
        {payload.map((entry) => (
          <div
            key={entry.name}
            className="flex items-center justify-between gap-4 text-slate-300"
          >
            <span className="flex items-center gap-1.5">
              <span
                className={`h-2 w-2 rounded-full ${colorMap[entry.name] || 'bg-indigo-400'}`}
              />
              <span>{entry.name}</span>
            </span>
            <span className="font-medium text-slate-100">
              {formatValue(entry.name, entry.value)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
