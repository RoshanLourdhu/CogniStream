import { memo } from 'react';

/**
 * Reusable dark-themed Tremor custom tooltip with per-series formatting.
 */
function ChartTooltip({
  payload,
  active,
  label,
  colorMap = {},
  formatValue = (_name, value) => String(value),
}) {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="max-w-xs rounded-lg border border-slate-700 bg-slate-950/95 px-3 py-2 text-xs shadow-lg">
      <p className="mb-1.5 truncate font-semibold text-slate-100">{label}</p>
      <div className="space-y-1">
        {payload.map((entry) => (
          <div
            key={entry.name}
            className="flex items-center justify-between gap-4 text-slate-300"
          >
            <span className="flex min-w-0 items-center gap-1.5">
              <span
                className={`h-2 w-2 shrink-0 rounded-full ${colorMap[entry.name] || 'bg-indigo-400'}`}
              />
              <span className="truncate">{entry.name}</span>
            </span>
            <span className="shrink-0 font-medium tabular-nums text-slate-100">
              {formatValue(entry.name, entry.value)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default memo(ChartTooltip);
