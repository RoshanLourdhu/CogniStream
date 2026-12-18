import { AreaChart, Badge, Card, Flex, Text, Title } from '@tremor/react';
import { Code2 } from 'lucide-react';
import { EmptyState } from '../components/StatusState';
import { formatCount, formatHours, formatMinutes } from '../utils/formatters';
import ChartTooltip from './ChartTooltip';

const COLOR_MAP = {
  'Coding Duration (hrs)': 'bg-cyan-400',
  'Focused Coding (hrs)': 'bg-emerald-400',
};

function VsCodeTooltip(props) {
  return (
    <ChartTooltip
      {...props}
      colorMap={COLOR_MAP}
      formatValue={(_name, val) => formatHours(Number(val))}
    />
  );
}

/**
 * VS Code coding duration, focused coding periods, and active session counts.
 */
export default function VsCodeActivityChart({
  data = [],
  summary = { codingMinutes: 0, focusedMinutes: 0, sessions: 0 },
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <Flex alignItems="start" justifyContent="between" className="gap-3">
        <div className="flex items-start gap-2.5">
          <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-400 ring-1 ring-emerald-500/25">
            <Code2 className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <Title className="text-base font-semibold text-slate-100">
              VS Code Editor Activity
            </Title>
            <Text className="mt-0.5 text-xs text-slate-400">
              Total coding duration vs. focused coding periods · {rangeLabel}
            </Text>
          </div>
        </div>
        <Badge color={isSampleData ? 'amber' : 'emerald'} size="xs">
          {isSampleData ? 'Sample Data' : 'Live API'}
        </Badge>
      </Flex>

      <div className="mt-4 flex flex-wrap gap-2 text-xs">
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Total Coding: <strong className="text-slate-100">{formatMinutes(summary.codingMinutes)}</strong>
        </span>
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Focused: <strong className="text-emerald-300">{formatMinutes(summary.focusedMinutes)}</strong>
        </span>
        <span className="rounded-md border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-slate-300">
          Sessions: <strong className="text-slate-100">{formatCount(summary.sessions)}</strong>
        </span>
      </div>

      {hasData ? (
        <AreaChart
          className="mt-4 h-64 w-full sm:h-72"
          data={data}
          index="date"
          categories={['Coding Duration (hrs)', 'Focused Coding (hrs)']}
          colors={['cyan', 'emerald']}
          customTooltip={VsCodeTooltip}
          yAxisWidth={42}
          showLegend
          showGridLines
          showAnimation={false}
        />
      ) : (
        <div className="mt-4">
          <EmptyState
            compact
            title="No VS Code Activity"
            message={`No editor sessions recorded for ${rangeLabel}.`}
          />
        </div>
      )}
    </Card>
  );
}
