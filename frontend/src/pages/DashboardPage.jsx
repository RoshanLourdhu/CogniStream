import { memo } from 'react';
import {
  Badge,
  Card,
  Grid,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
  Text,
  Title,
} from '@tremor/react';
import { BellOff, Clock, GitBranch, Zap } from 'lucide-react';
import ActivityDistributionChart from '../charts/ActivityDistributionChart';
import FlowTrendChart from '../charts/FlowTrendChart';
import InterruptionSourceChart from '../charts/InterruptionSourceChart';
import MetricCard from '../components/MetricCard';
import ProductivityInsightsSection from '../components/ProductivityInsightsSection';
import {
  EmptyState,
  ErrorState,
  IntegrationUnavailableNotice,
  LoadingState,
  UpdatingIndicator,
} from '../components/StatusState';
import { formatReadableDate } from '../utils/dateFilters';
import {
  formatCount,
  formatMinutes,
  formatRate,
  getCognitiveLoadStatus,
} from '../utils/formatters';

/**
 * Primary CogniStream analytics overview page.
 */
function DashboardPage({ data, loading, isUpdating = false, error, onRetry }) {
  if (loading) {
    return (
      <LoadingState
        title="Loading CogniStream Analytics"
        message="Aggregating focus sessions, context switches, and cognitive load metrics..."
        kpiCount={4}
      />
    );
  }

  if (error) {
    return (
      <ErrorState
        title="Failed to Load Dashboard Analytics"
        message={error}
        onRetry={onRetry}
      />
    );
  }

  if (!data) {
    return (
      <EmptyState
        title="No Analytics Available"
        message="Analytics data could not be initialized for this view."
        actionLabel="Reload"
        onAction={onRetry}
      />
    );
  }

  const {
    kpis,
    flowTrends,
    interruptions,
    recentSessions,
    rangeMeta,
    dateWindowLabel,
    isSampleData,
    connectedToBackend,
    backendStatusMessage,
    hasData,
  } = data;

  const rangeLabel = rangeMeta?.label || 'Last 7 Days';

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

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          title="Total Focus Time"
          value={formatMinutes(kpis.totalFocusMinutes)}
          delta={kpis.totalFocusDelta}
          hasData={kpis.hasData}
          icon={Clock}
          accentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
          subtitle={`Cumulative deep-work time across ${rangeLabel}`}
        />
        <MetricCard
          title="Average Flow Duration"
          value={formatMinutes(kpis.avgFlowDurationMinutes)}
          delta={kpis.avgFlowDelta}
          hasData={kpis.hasData}
          icon={Zap}
          accentClass="bg-emerald-500/15 text-emerald-400 ring-emerald-500/25"
          subtitle="Mean uninterrupted coding & review session"
        />
        <MetricCard
          title="Context Switches"
          value={formatCount(kpis.contextSwitches)}
          delta={kpis.contextSwitchesDelta}
          hasData={kpis.hasData}
          icon={GitBranch}
          accentClass="bg-amber-500/15 text-amber-400 ring-amber-500/25"
          subtitle={`Total tool & task transitions in ${rangeLabel}`}
        />
        <MetricCard
          title="Interruption Rate"
          value={formatRate(kpis.interruptionRate, 'day')}
          delta={kpis.interruptionRateDelta}
          hasData={kpis.hasData}
          icon={BellOff}
          accentClass="bg-rose-500/15 text-rose-400 ring-rose-500/25"
          subtitle="Avg daily interruptions across tracked tools"
        />
      </div>

      {!hasData ? (
        <EmptyState
          title="Empty Date Range"
          message={`No flow-state or interruption telemetry exists for ${rangeLabel}.`}
          actionLabel="Refresh"
          onAction={onRetry}
        />
      ) : (
        <>
          <Grid numItemsLg={2} className="gap-6">
            <FlowTrendChart
              data={flowTrends}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
            <InterruptionSourceChart
              data={interruptions}
              rangeLabel={rangeLabel}
              isSampleData={isSampleData}
            />
          </Grid>

          <ActivityDistributionChart
            overview={data.activityAnalytics?.overview}
            rangeLabel={rangeLabel}
            isSampleData={isSampleData}
          />

          <ProductivityInsightsSection data={data} rangeLabel={rangeLabel} />

          <Card className="rounded-xl border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <Title className="text-base font-semibold text-slate-100">
                  Recent Flow Sessions
                </Title>
                <Text className="mt-1 text-xs text-slate-400">
                  Sample session log for {rangeLabel} (VS Code, GitHub, Slack &amp; Jira)
                </Text>
              </div>
              <Badge color="slate" size="xs">
                {recentSessions.length} sessions
              </Badge>
            </div>

            {recentSessions.length === 0 ? (
              <div className="mt-4">
                <EmptyState
                  compact
                  title="No Flow Sessions Recorded"
                  message={`No individual flow session entries match ${rangeLabel}.`}
                />
              </div>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <Table>
                  <TableHead>
                    <TableRow className="border-slate-800">
                      <TableHeaderCell className="text-slate-400">Session</TableHeaderCell>
                      <TableHeaderCell className="text-slate-400">Date</TableHeaderCell>
                      <TableHeaderCell className="text-slate-400">Workspace</TableHeaderCell>
                      <TableHeaderCell className="text-slate-400">Sources</TableHeaderCell>
                      <TableHeaderCell className="text-slate-400">Duration</TableHeaderCell>
                      <TableHeaderCell className="text-slate-400">Switches</TableHeaderCell>
                      <TableHeaderCell className="text-slate-400">Cognitive Load</TableHeaderCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {recentSessions.map((session) => {
                      const status = getCognitiveLoadStatus(session.cognitiveLoad);
                      return (
                        <TableRow key={session.id} className="border-slate-800/70">
                          <TableCell className="font-mono text-xs text-indigo-300">
                            {session.id}
                          </TableCell>
                          <TableCell className="text-xs text-slate-400">
                            {formatReadableDate(session.date)}
                          </TableCell>
                          <TableCell className="font-medium text-slate-200">
                            {session.workspace}
                          </TableCell>
                          <TableCell className="text-slate-400">{session.source}</TableCell>
                          <TableCell className="text-slate-200">
                            {formatMinutes(session.durationMinutes)}
                          </TableCell>
                          <TableCell className="text-slate-300">{session.switches}</TableCell>
                          <TableCell>
                            {session.cognitiveLoad == null ? (
                              <Badge color="slate" size="xs">
                                Pending
                              </Badge>
                            ) : (
                              <Badge color={status.color} size="xs">
                                {session.cognitiveLoad} · {status.label}
                              </Badge>
                            )}
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}

export default memo(DashboardPage);
