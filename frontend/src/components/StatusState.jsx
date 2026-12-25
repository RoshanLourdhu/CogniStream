import { Badge, Card, Text, Title } from '@tremor/react';
import {
  AlertTriangle,
  Database,
  Info,
  Loader2,
  RefreshCw,
  WifiOff,
} from 'lucide-react';

/**
 * Subtle inline updating indicator when refreshing data in-place.
 */
export function UpdatingIndicator({ visible, label = 'Updating analytics...' }) {
  if (!visible) return null;

  return (
    <div
      className="inline-flex items-center gap-2 rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-3 py-1.5 text-xs text-indigo-200"
      role="status"
      aria-live="polite"
    >
      <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-400" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

/**
 * Reusable loading state with optional dashboard skeleton layout to prevent layout shift.
 */
export function LoadingState({
  title = 'Loading Analytics',
  message = 'Fetching developer flow-state and cognitive load metrics...',
  showSkeleton = true,
  kpiCount = 4,
}) {
  return (
    <div className="space-y-6" role="status" aria-live="polite">
      <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
        <div className="flex items-center gap-3">
          <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/30">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          </span>
          <div>
            <Title className="text-sm font-semibold text-slate-100">
              {title}
            </Title>
            <Text className="mt-0.5 text-xs text-slate-400">{message}</Text>
          </div>
        </div>
      </Card>

      {showSkeleton && (
        <>
          <div
            className={`grid grid-cols-1 gap-4 sm:grid-cols-2 ${
              kpiCount === 5 ? 'md:grid-cols-3 xl:grid-cols-5' : 'xl:grid-cols-4'
            }`}
            aria-hidden="true"
          >
            {Array.from({ length: kpiCount }).map((_, idx) => (
              <div
                key={idx}
                className="h-36 animate-pulse rounded-xl border border-slate-800/80 bg-slate-900/60 p-5"
              >
                <div className="h-4 w-28 rounded bg-slate-800" />
                <div className="mt-5 h-7 w-20 rounded bg-slate-800" />
                <div className="mt-4 h-3 w-36 rounded bg-slate-800/70" />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2" aria-hidden="true">
            <div className="h-80 animate-pulse rounded-xl border border-slate-800/80 bg-slate-900/60 p-5" />
            <div className="h-80 animate-pulse rounded-xl border border-slate-800/80 bg-slate-900/60 p-5" />
          </div>
        </>
      )}
    </div>
  );
}

/**
 * Reusable API/network error state with optional retry action.
 */
export function ErrorState({
  title = 'Unable to Load Analytics',
  message = 'An unexpected error occurred while contacting the analytics service.',
  onRetry,
}) {
  return (
    <Card
      className="rounded-xl border border-rose-500/30 bg-rose-950/20 p-8 ring-rose-500/20"
      role="alert"
    >
      <div className="flex flex-col items-center justify-center text-center">
        <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-rose-500/15 text-rose-400 ring-1 ring-rose-500/30">
          <AlertTriangle className="h-5 w-5" aria-hidden="true" />
        </span>
        <Title className="mt-4 text-base font-semibold text-slate-100">
          {title}
        </Title>
        <Text className="mt-1 max-w-md text-xs text-rose-200/80">{message}</Text>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-rose-600 px-3.5 py-2 text-xs font-medium text-white transition hover:bg-rose-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </button>
        )}
      </div>
    </Card>
  );
}

/**
 * Reusable empty-dataset state for charts, tables, or empty date windows.
 */
export function EmptyState({
  title = 'No Data Available',
  message = 'No activity records were found for the selected date range.',
  actionLabel,
  onAction,
  compact = false,
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-950/50 text-center ${
        compact ? 'px-4 py-10' : 'px-6 py-14'
      }`}
    >
      <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-slate-800/80 text-slate-400 ring-1 ring-slate-700/80">
        <Database className="h-5 w-5" aria-hidden="true" />
      </span>
      <p className="mt-3 text-sm font-medium text-slate-200">{title}</p>
      <p className="mt-1 max-w-sm text-xs leading-relaxed text-slate-400">
        {message}
      </p>
      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mt-4 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
        >
          {actionLabel}
        </button>
      )}
    </div>
  );
}

/**
 * Reusable status banner for unavailable backend/integrations or sample-data mode.
 */
export function IntegrationUnavailableNotice({
  connectedToBackend,
  backendStatusMessage,
  isSampleData,
  rangeLabel,
  dateWindowLabel,
  onRetry,
}) {
  if (!isSampleData && connectedToBackend) return null;

  const Icon = connectedToBackend ? Info : WifiOff;

  return (
    <div
      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200"
      role="status"
    >
      <div className="flex items-center gap-2">
        <Icon className="h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
        <span>
          <strong>Sample Data Mode:</strong> Showing preview analytics for{' '}
          <strong>{rangeLabel}</strong>
          {dateWindowLabel ? ` (${dateWindowLabel})` : ''}
          {connectedToBackend
            ? ' — FastAPI health reachable; analytics endpoints pending.'
            : ` — ${backendStatusMessage || 'Backend API unavailable.'}`}
        </span>
      </div>
      <div className="flex items-center gap-2">
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1 rounded-md border border-amber-500/40 bg-amber-500/15 px-2 py-0.5 text-[11px] font-medium text-amber-100 transition hover:bg-amber-500/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400"
          >
            <RefreshCw className="h-3 w-3" aria-hidden="true" />
            <span>Retry</span>
          </button>
        )}
        <Badge color="amber" size="xs" className="shrink-0">
          {connectedToBackend ? 'Endpoints Pending' : 'Backend Offline'}
        </Badge>
      </div>
    </div>
  );
}
