import { memo, useCallback, useMemo, useState } from 'react';
import { Badge, Card, Grid, Text, Title } from '@tremor/react';
import {
  Award,
  BellOff,
  Clock,
  Filter,
  FilterX,
  GitBranch,
  TimerOff,
  Zap,
} from 'lucide-react';
import {
  ContextSwitchTrendChart,
  ToolTransitionsPanel,
} from '../charts/ContextSwitchingCharts';
import {
  DailyFocusTrendChart,
  FocusDistributionChart,
} from '../charts/FocusSessionCharts';
import {
  InterruptionCategoryChart,
  InterruptionTrendChart,
} from '../charts/InterruptionAnalyticsCharts';
import MetricCard from '../components/MetricCard';
import {
  EmptyState,
  ErrorState,
  IntegrationUnavailableNotice,
  LoadingState,
  UpdatingIndicator,
} from '../components/StatusState';
import { ACTIVITY_SOURCES } from '../utils/activityFilters';
import {
  deriveContextSwitchingAnalytics,
  deriveFocusSessionAnalytics,
  deriveInterruptionAnalytics,
  deriveRecoveryAnalysis,
} from '../utils/focusInterruptionAnalytics';
import { formatCount, formatMinutes } from '../utils/formatters';

/**
 * Developer Focus, Interruption, Context Switching, and Recovery Analytics page.
 */
function FocusInterruptionPage({
  data,
  loading,
  isUpdating = false,
  error,
  onRetry,
}) {
  const [selectedSources, setSelectedSources] = useState([]);

  const toggleSource = useCallback((source) => {
    setSelectedSources((prev) =>
      prev.includes(source)
        ? prev.filter((item) => item !== source)
        : [...prev, source],
    );
  }, []);

  const clearSources = useCallback(() => setSelectedSources([]), []);

  const focusStats = useMemo(
    () =>
      deriveFocusSessionAnalytics({
        sessions: data?.recentSessions,
        dailySeries: data?.focusInterruptionSeries,
        selectedSources,
      }),
    [data?.recentSessions, data?.focusInterruptionSeries, selectedSources],
  );

  const interruptionStats = useMemo(
    () =>
      deriveInterruptionAnalytics({
        dailySeries: data?.focusInterruptionSeries,
        timelineEvents: data?.activityAnalytics?.timeline,
        selectedSources,
      }),
    [
      data?.focusInterruptionSeries,
      data?.activityAnalytics?.timeline,
      selectedSources,
    ],
  );

  const switchingStats = useMemo(
    () =>
      deriveContextSwitchingAnalytics({
        dailySeries: data?.focusInterruptionSeries,
        timelineEvents: data?.activityAnalytics?.timeline,
        sessions: data?.recentSessions,
        selectedSources,
      }),
    [
      data?.focusInterruptionSeries,
      data?.activityAnalytics?.timeline,
      data?.recentSessions,
      selectedSources,
    ],
  );

  const recoveryStatus = useMemo(() => deriveRecoveryAnalysis(data), [data]);

  if (loading) {
    return (
      <LoadingState
        title="Loading Focus & Interruption Analytics"
        message="Analyzing focus sessions, interruption sources, and tool transitions..."
        kpiCount={5}
      />
    );
  }

  if (error) {
    return (
      <ErrorState
        title="Failed to Load Focus & Interruption Analytics"
        message={error}
        onRetry={onRetry}
      />
    );
  }

  if (!data) {
    return (
      <EmptyState
        title="No Telemetry Available"
        message="Focus and interruption analytics could not be initialized."
        actionLabel="Reload"
        onAction={onRetry}
      />
    );
  }

  const {
    rangeMeta,
    dateWindowLabel,
    isSampleData,
    connectedToBackend,
    backendStatusMessage,
    hasData,
  } = data;

  const rangeLabel = rangeMeta?.label || 'Last 7 Days';
  const hasSourceFilter = selectedSources.length > 0;

  return (
    <div
      className={`space-y-6 transition-opacity duration-150 ${
        isUpdating ? 'opacity-75' : 'opacity-100'
      }`}
    >
      <div className="flex flex-col gap-3">
        <IntegrationUnavailableNotice
          connectedToBackend={connectedToBackend}
          backendStatusMessage={backendStatusMessage}
          isSampleData={isSampleData}
          rangeLabel={rangeLabel}
          dateWindowLabel={dateWindowLabel}
          onRetry={onRetry}
        />
        {isUpdating && (
          <div>
            <UpdatingIndicator visible={isUpdating} />
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800/90 bg-slate-900/70 px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-300">
            <Filter className="h-3.5 w-3.5 text-indigo-400" aria-hidden="true" />
            <span>Filter by tool:</span>
          </span>

          <div
            className="flex flex-wrap items-center gap-1.5"
            role="group"
            aria-label="Filter focus and interruption analytics by tool"
          >
            <button
              type="button"
              aria-pressed={!hasSourceFilter}
              onClick={clearSources}
              className={`rounded-md px-2.5 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                !hasSourceFilter
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'border border-slate-800 bg-slate-950 text-slate-400 hover:text-slate-200'
              }`}
            >
              All Tools
            </button>

            {ACTIVITY_SOURCES.map((source) => {
              const isSelected = selectedSources.includes(source);
              return (
                <button
                  key={source}
                  type="button"
                  aria-pressed={isSelected}
                  onClick={() => toggleSource(source)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 ${
                    isSelected
                      ? 'bg-indigo-600/25 text-indigo-200 ring-1 ring-indigo-500/50'
                      : 'border border-slate-800 bg-slate-950 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {source}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex items-center gap-2">
          {hasSourceFilter && (
            <>
              <Badge color="indigo" size="xs">
                {selectedSources.length} selected
              </Badge>
              <button
                type="button"
                onClick={clearSources}
                className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs font-medium text-slate-300 transition hover:bg-slate-800 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                <FilterX className="h-3 w-3" aria-hidden="true" />
                <span>Reset</span>
              </button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-5">
        <MetricCard
          title="Session Focus Total"
          value={formatMinutes(focusStats.totalSessionMinutes)}
          hasData={focusStats.hasSessions}
          icon={Clock}
          accentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
          subtitle={`${formatCount(focusStats.sessionCount)} sessions in ${rangeLabel}`}
        />
        <MetricCard
          title="Avg Focus Session"
          value={formatMinutes(focusStats.avgSessionMinutes)}
          hasData={focusStats.hasSessions}
          icon={Zap}
          accentClass="bg-emerald-500/15 text-emerald-400 ring-emerald-500/25"
          subtitle="Mean duration per captured session"
        />
        <MetricCard
          title="Longest Focus Session"
          value={
            focusStats.longestSession
              ? formatMinutes(focusStats.longestSession.durationMinutes)
              : '—'
          }
          hasData={Boolean(focusStats.longestSession)}
          icon={Award}
          accentClass="bg-cyan-500/15 text-cyan-400 ring-cyan-500/25"
          subtitle={
            focusStats.longestSession
              ? `${focusStats.longestSession.workspace} (${focusStats.longestSession.date})`
              : 'No session records available'
          }
        />
        <MetricCard
          title="Total Interruptions"
          value={formatCount(interruptionStats.totalInterruptions)}
          hasData={interruptionStats.hasData}
          icon={BellOff}
          accentClass="bg-rose-500/15 text-rose-400 ring-rose-500/25"
          subtitle={
            interruptionStats.topSource
              ? `Most frequent: ${interruptionStats.topSource.label} (${interruptionStats.topSource.sharePct}%)`
              : `Tracked interruptions in ${rangeLabel}`
          }
        />
        <MetricCard
          title="Context Switches"
          value={formatCount(switchingStats.totalSwitches)}
          hasData={switchingStats.hasData}
          icon={GitBranch}
          accentClass="bg-amber-500/15 text-amber-400 ring-amber-500/25"
          subtitle={`Avg ${switchingStats.avgSwitchesPerDay} / day · ${switchingStats.sameDayTransitionTotal} same-day transitions`}
        />
      </div>

      {!hasData ? (
        <EmptyState
          title="No Focus or Interruption Data"
          message={`No telemetry records were found for ${rangeLabel}.`}
          actionLabel="Refresh"
          onAction={onRetry}
        />
      ) : (
        <>
          <Grid numItemsLg={2} className="gap-6">
            <FocusDistributionChart
              distribution={focusStats.distribution}
              totalSessionMinutes={focusStats.totalSessionMinutes}
              sessionCount={focusStats.sessionCount}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
            <DailyFocusTrendChart
              data={focusStats.dailyTrends}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
          </Grid>

          <Grid numItemsLg={2} className="gap-6">
            <InterruptionTrendChart
              data={interruptionStats.dailyTrend}
              activeSources={interruptionStats.activeSources}
              totalInterruptions={interruptionStats.totalInterruptions}
              topSource={interruptionStats.topSource}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
            <InterruptionCategoryChart
              categories={interruptionStats.categories}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
          </Grid>

          <Grid numItemsLg={2} className="gap-6">
            <ContextSwitchTrendChart
              data={switchingStats.dailySwitchTrend}
              totalSwitches={switchingStats.totalSwitches}
              avgSwitchesPerDay={switchingStats.avgSwitchesPerDay}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
            <ToolTransitionsPanel
              transitions={switchingStats.transitions}
              sessionSwitchPairs={switchingStats.sessionSwitchPairs}
              sameDayTransitionTotal={switchingStats.sameDayTransitionTotal}
              rangeLabel={rangeLabel}
            />
          </Grid>

          <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-800 text-slate-300 ring-1 ring-slate-700">
                  <TimerOff className="h-4 w-4" aria-hidden="true" />
                </span>
                <div>
                  <Title className="text-base font-semibold tracking-tight text-slate-100">
                    Post-Interruption Recovery Analysis
                  </Title>
                  <Text className="mt-0.5 text-xs text-slate-400">
                    Measures elapsed time between interruption events and resumed deep flow
                  </Text>
                </div>
              </div>
              <Badge color={recoveryStatus.supported ? 'emerald' : 'slate'} size="xs">
                {recoveryStatus.supported ? 'Available' : 'Telemetry Unavailable'}
              </Badge>
            </div>

            {!recoveryStatus.supported && (
              <div className="mt-4 rounded-xl border border-dashed border-slate-800 bg-slate-950/60 p-4 text-xs text-slate-300">
                <p className="font-medium text-slate-200">
                  Recovery-time calculation is unavailable for the current dataset.
                </p>
                <p className="mt-1 leading-relaxed text-slate-400">
                  {recoveryStatus.reason}
                </p>
                <p className="mt-2 text-slate-400">
                  Required telemetry fields:{' '}
                  <span className="font-mono text-indigo-300">
                    {recoveryStatus.requiredFields.join(', ')}
                  </span>
                </p>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}

export default memo(FocusInterruptionPage);
