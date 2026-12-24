import { memo, useMemo } from 'react';
import { AreaChart, Badge, Card, Text, Title } from '@tremor/react';
import { ArrowRightLeft, GitBranch } from 'lucide-react';
import ChartCard from '../components/ChartCard';
import { EmptyState } from '../components/StatusState';
import { formatCount } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const SWITCH_COLORS = { 'Context Switches': 'bg-amber-400' };
const SWITCH_CATEGORIES = ['Context Switches'];
const SWITCH_TREMOR = ['amber'];

function SwitchTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={SWITCH_COLORS}
      formatValue={(_name, val) => `${formatCount(Number(val))} switches`}
    />
  );
}

/**
 * Daily context-switch frequency trend chart.
 */
export const ContextSwitchTrendChart = memo(function ContextSwitchTrendChart({
  data = [],
  totalSwitches = 0,
  avgSwitchesPerDay = 0,
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  const summaryItems = useMemo(
    () => [
      { label: 'Total Switches', value: formatCount(totalSwitches) },
      { label: 'Avg / Day', value: String(avgSwitchesPerDay) },
    ],
    [totalSwitches, avgSwitchesPerDay],
  );

  return (
    <ChartCard
      title="Context-Switch Frequency"
      subtitle={`Daily tool & task transitions · ${rangeLabel}`}
      icon={GitBranch}
      iconAccentClass="bg-amber-500/15 text-amber-400 ring-amber-500/25"
      isSampleData={isSampleData}
      hasData={hasData}
      emptyTitle="No Context-Switch Data"
      emptyMessage={`No context-switch telemetry was recorded for ${rangeLabel}.`}
      summaryItems={summaryItems}
    >
      <AreaChart
        className="h-56 w-full sm:h-72 lg:h-80"
        data={data}
        index="date"
        categories={SWITCH_CATEGORIES}
        colors={SWITCH_TREMOR}
        customTooltip={SwitchTooltip}
        yAxisWidth={44}
        showLegend
        showGridLines
        showAnimation={false}
      />
    </ChartCard>
  );
});

/**
 * Same-day tool transitions & multi-tool session switch breakdown.
 */
export const ToolTransitionsPanel = memo(function ToolTransitionsPanel({
  transitions = [],
  sessionSwitchPairs = [],
  sameDayTransitionTotal = 0,
  rangeLabel = 'Last 7 Days',
}) {
  const hasTransitions = transitions.length > 0;
  const hasSessions = sessionSwitchPairs.length > 0;

  return (
    <Card className="flex h-full min-w-0 flex-col justify-between rounded-xl border border-slate-800/90 bg-slate-900/90 p-4 ring-slate-800 sm:p-5">
      <div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400 ring-1 ring-indigo-500/25">
              <ArrowRightLeft className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <Title className="text-base font-semibold tracking-tight text-slate-100">
                Tool Transitions &amp; Multi-Tool Sessions
              </Title>
              <Text className="mt-0.5 text-xs text-slate-400">
                Same-day chronological source changes only (multi-day gaps excluded) · {rangeLabel}
              </Text>
            </div>
          </div>
          <Badge color="indigo" size="xs" className="tabular-nums">
            {sameDayTransitionTotal} same-day
          </Badge>
        </div>

        <div className="mt-4 space-y-4">
          <div>
            <p className="mb-2 text-xs font-medium text-slate-300">
              Observed Same-Day Transitions
            </p>
            {hasTransitions ? (
              <ul className="space-y-2">
                {transitions.map((item) => (
                  <li
                    key={item.transition}
                    className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2 text-xs"
                  >
                    <span className="font-medium text-slate-200">
                      {item.transition}
                    </span>
                    <Badge color="amber" size="xs" className="tabular-nums">
                      {item.Count}×
                    </Badge>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState
                compact
                title="No Same-Day Tool Transitions"
                message="Sparse timeline events in this window fall on separate days and are not counted as context switches."
              />
            )}
          </div>

          {hasSessions && (
            <div>
              <p className="mb-2 text-xs font-medium text-slate-300">
                Sessions with Context Switches
              </p>
              <ul className="space-y-2">
                {sessionSwitchPairs.slice(0, 4).map((session) => (
                  <li
                    key={session.id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2 text-xs"
                  >
                    <span className="min-w-0 truncate text-slate-200">
                      <span className="font-mono text-indigo-300">{session.id}</span>{' '}
                      · {session.workspace}{' '}
                      <span className="text-slate-400">({session.source})</span>
                    </span>
                    <Badge color="slate" size="xs" className="shrink-0 tabular-nums">
                      {session.switches} switches
                    </Badge>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </Card>
  );
});
