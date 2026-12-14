import { Activity, Menu } from 'lucide-react';
import { Badge } from '@tremor/react';

const RANGE_OPTIONS = [
  { id: '7d', label: '7D' },
  { id: '14d', label: '14D' },
  { id: '30d', label: '30D' },
];

/**
 * Top application bar with title, time-range switcher, and API status badge.
 */
export default function Navbar({
  activeTabLabel,
  range,
  onRangeChange,
  onToggleSidebar,
  connectedToBackend,
}) {
  return (
    <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-800 bg-slate-950/90 px-4 py-3 backdrop-blur sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onToggleSidebar}
          className="rounded-lg border border-slate-800 p-2 text-slate-300 hover:bg-slate-800 lg:hidden"
          aria-label="Toggle navigation"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div>
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-indigo-400 lg:hidden" />
            <h1 className="text-base font-semibold text-slate-100 sm:text-lg">
              {activeTabLabel}
            </h1>
          </div>
          <p className="text-xs text-slate-400">
            Developer Flow-State &amp; Cognitive Load Analytics
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3">
        <div
          className="inline-flex rounded-lg border border-slate-800 bg-slate-900 p-0.5"
          role="group"
          aria-label="Time range"
        >
          {RANGE_OPTIONS.map((option) => (
            <button
              key={option.id}
              type="button"
              onClick={() => onRangeChange(option.id)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                range === option.id
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {option.label}
            </button>
          ))}
        </div>

        <Badge color={connectedToBackend ? 'emerald' : 'amber'} size="xs">
          {connectedToBackend ? 'FastAPI Live' : 'Mock Preview'}
        </Badge>
      </div>
    </header>
  );
}
