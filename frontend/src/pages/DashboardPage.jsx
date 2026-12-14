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
import FlowTrendChart from '../charts/FlowTrendChart';
import InterruptionSourceChart from '../charts/InterruptionSourceChart';
import MetricCard from '../components/MetricCard';
import { formatMinutes, getCognitiveLoadStatus } from '../utils/formatters';

/**
 * Primary CogniStream analytics overview page.
 */
export default function DashboardPage({ data, loading }) {
  if (loading || !data) {
    return (
      <Card className="bg-slate-900/90 ring-slate-800 border border-slate-800/80">
        <Text className="text-slate-400">Loading CogniStream analytics...</Text>
      </Card>
    );
  }

  const { kpis, flowTrends, interruptions, recentSessions } = data;
  const loadStatus = getCognitiveLoadStatus(kpis.cognitiveLoadScore);

  return (
    <div className="space-y-6">
      <Grid numItemsSm={2} numItemsLg={4} className="gap-4">
        <MetricCard
          title="Avg Daily Deep Flow"
          value={formatMinutes(kpis.deepFlowMinutes)}
          delta={kpis.deepFlowDelta}
          deltaType="moderateIncrease"
          subtitle="Uninterrupted coding & review blocks"
        />
        <MetricCard
          title="Cognitive Load Index"
          value={`${kpis.cognitiveLoadScore} / 100`}
          delta={kpis.cognitiveLoadDelta}
          deltaType="moderateDecrease"
          subtitle={`Current status: ${loadStatus.label}`}
        />
        <MetricCard
          title="Interruptions / Day"
          value={String(kpis.interruptionsPerDay)}
          delta={kpis.interruptionsDelta}
          deltaType="moderateDecrease"
          subtitle="Slack, PR pings & ad-hoc meetings"
        />
        <MetricCard
          title="Context Switch Cost"
          value={formatMinutes(kpis.contextSwitchCostMin)}
          delta={kpis.contextSwitchDelta}
          deltaType="moderateDecrease"
          subtitle="Avg recovery time per switch"
        />
      </Grid>

      <Grid numItemsLg={2} className="gap-6">
        <FlowTrendChart data={flowTrends} />
        <InterruptionSourceChart data={interruptions} />
      </Grid>

      <Card className="bg-slate-900/90 ring-slate-800 border border-slate-800/80">
        <Title className="text-slate-100">Recent Flow Sessions</Title>
        <Text className="text-slate-400">
          Captured from VS Code ActivityWatch, GitHub, and Jira telemetry
        </Text>

        <Table className="mt-4">
          <TableHead>
            <TableRow className="border-slate-800">
              <TableHeaderCell className="text-slate-400">Session</TableHeaderCell>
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
      </Card>
    </div>
  );
}
