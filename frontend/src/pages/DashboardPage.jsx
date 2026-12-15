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
import { BellOff, Clock, GitBranch, Info, Zap } from 'lucide-react';
import FlowTrendChart from '../charts/FlowTrendChart';
import InterruptionSourceChart from '../charts/InterruptionSourceChart';
import MetricCard from '../components/MetricCard';
import { formatReadableDate } from '../utils/dateFilters';
import { formatMinutes, getCognitiveLoadStatus } from '../utils/formatters';

/**
 * Primary CogniStream analytics overview page.
 */
export default function DashboardPage({ data, loading }) {
  if (loading || !data) {
    return (
      <Card className="border border-slate-800/90 bg-slate-900/90 p-6 ring-slate-800">
        <Text className="text-slate-400">Loading CogniStream analytics...</Text>
      </Card>
    );
  }

  const {
    kpis,
    flowTrends,
    interruptions,
    recentSessions,
    rangeMeta,
    isSampleData,
    connectedToBackend,
  } = data;

  const rangeLabel = rangeMeta?.label || 'Last 7 Days';

  return (
    <div className="space-y-6">
      {isSampleData && (
        <div
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200"
          role="status"
        >
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4 shrink-0 text-amber-400" aria-hidden="true" />
            <span>
              <strong>Sample Data Mode:</strong> Displaying consistent demo
              analytics for <strong>{rangeLabel}</strong>
              {connectedToBackend
                ? ' (backend health reachable; analytics endpoints pending).'
                : ' (backend API unavailable).'}
            </span>
          </div>
          <Badge color="amber" size="xs">
            Demo Dataset
          </Badge>
        </div>
      )}

      <Grid numItemsSm={2} numItemsLg={4} className="gap-4">
        <MetricCard
          title="Total Focus Time"
          value={formatMinutes(kpis.totalFocusMinutes)}
          delta={kpis.totalFocusDelta}
          icon={Clock}
          accentClass="bg-indigo-500/15 text-indigo-400 ring-indigo-500/25"
          subtitle={`Cumulative deep-work time across ${rangeLabel}`}
        />
        <MetricCard
          title="Average Flow Duration"
          value={formatMinutes(kpis.avgFlowDurationMinutes)}
          delta={kpis.avgFlowDelta}
          icon={Zap}
          accentClass="bg-emerald-500/15 text-emerald-400 ring-emerald-500/25"
          subtitle="Mean uninterrupted coding & review session"
        />
        <MetricCard
          title="Context Switches"
          value={String(kpis.contextSwitches)}
          delta={kpis.contextSwitchesDelta}
          icon={GitBranch}
          accentClass="bg-amber-500/15 text-amber-400 ring-amber-500/25"
          subtitle={`Total tool & task transitions in ${rangeLabel}`}
        />
        <MetricCard
          title="Interruption Rate"
          value={`${kpis.interruptionRate} / day`}
          delta={kpis.interruptionRateDelta}
          icon={BellOff}
          accentClass="bg-rose-500/15 text-rose-400 ring-rose-500/25"
          subtitle="Avg daily interruptions across tracked tools"
        />
      </Grid>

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

      <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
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
                      <Badge color={status.color} size="xs">
                        {session.cognitiveLoad} · {status.label}
                      </Badge>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>
      </Card>
    </div>
  );
}
