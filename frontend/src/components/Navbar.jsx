import { Activity, Menu } from 'lucide-react';
import { Badge } from '@tremor/react';
import { DATE_RANGE_OPTIONS } from '../utils/dateFilters';

/**
 * Top application bar with title, functional date-range switcher, and data status badge.
 */
export default function Navbar({
  activeTabLabel,
  range,
  dateWindowLabel,
  onRangeChange,
  onToggleSidebar,
  connectedToBackend,
  isSampleData = true,
}) {
  return (
    <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-slate-950/95 px-4 py-3 backdrop-blur sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onToggleSidebar}
          className="rounded-lg border border-slate-800 p-2 text-slate-300 hover:bg-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 lg:hidden"
          aria-label="Toggle navigation"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div>
          <div className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-indigo-400 lg:hidden" aria-hidden="true" />
            <h1 className="text-base font-semibold tracking-tight text-slate-100 sm:text-lg">
              {activeTabLabel}
            </h1>
          </div>
          <p className="text-xs text-slate-400">
            Developer Flow-State &amp; Cognitive Load Analytics
            {dateWindowLabel ? (
              <span className="hidden md:inline text-slate-500">
                {' '}
                · {dateWindowLabel}
              </span>
            ) : null}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2.5 sm:gap-3">
        <div
          className="inline-flex rounded-lg border border-slate-800 bg-slate-900 p-0.5"
          role="group"
          aria-label="Date range filter"
        >
          {DATE_RANGE_OPTIONS.map((option) => {
            const isSelected = range === option.id;
            return (
              <button
                key={option.id}
                type="button"
                aria-pressed={isSelected}
                onClick={() => onRangeChange(option.id)}
                className={`rounded-md px-2.5 py-1.5 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 sm:px-3 ${
                  isSelected
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-200'
                }`}
              >
                <span className="sm:hidden">{option.shortLabel}</span>
                <span className="hidden sm:inline">{option.label}</span>
              </button>
            );
          })}
        </div>

        <Badge color={connectedToBackend && !isSampleData ? 'emerald' : 'amber'} size="xs">
          {connectedToBackend && !isSampleData ? 'Live API' : 'Sample Data'}
        </Badge>
      </div>
    </header>
  );
}
