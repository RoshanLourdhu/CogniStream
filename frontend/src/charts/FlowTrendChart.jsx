import { AreaChart, Badge, Card, Flex, Text, Title } from '@tremor/react';
import { EmptyState } from '../components/StatusState';
import { formatHours } from '../utils/formatters';

function FlowTrendTooltip({ payload, active, label }) {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="rounded-lg border border-slate-700 bg-slate-950/95 px-3 py-2 text-xs shadow-lg">
      <p className="mb-1.5 font-semibold text-slate-100">{label}</p>
      <div className="space-y-1">
        {payload.map((entry) => {
          const isFocus = entry.name === 'Focus Duration (hrs)';
          const formatted = isFocus
            ? formatHours(Number(entry.value))
            : `${entry.value} / 100`;
          return (
            <div
              key={entry.name}
              className="flex items-center justify-between gap-4 text-slate-300"
            >
              <span className="flex items-center gap-1.5">
                <span
                  className={`h-2 w-2 rounded-full ${
                    isFocus ? 'bg-indigo-400' : 'bg-amber-400'
                  }`}
                />
                <span>{entry.name}</span>
              </span>
              <span className="font-medium text-slate-100">{formatted}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * Trend chart displaying daily Focus Duration (hrs) and Cognitive Load index.
 */
export default function FlowTrendChart({
  data = [],
  rangeLabel = 'Last 7 Days',
  isSampleData = true,
}) {
  const hasData = Array.isArray(data) && data.length > 0;

  return (
    <Card className="border border-slate-800/90 bg-slate-900/90 p-5 ring-slate-800">
      <Flex alignItems="start" justifyContent="between" className="gap-3">
        <div>
          <Title className="text-base font-semibold text-slate-100">
            Flow Duration &amp; Cognitive Load Trend
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Daily focus duration (hours) and cognitive load index · {rangeLabel}
          </Text>
        </div>
        <Badge color={isSampleData ? 'amber' : 'emerald'} size="xs">
          {isSampleData ? 'Sample Data' : 'Live API'}
        </Badge>
      </Flex>

      {hasData ? (
        <AreaChart
          className="mt-5 h-72 w-full sm:h-80"
          data={data}
          index="date"
          categories={['Focus Duration (hrs)', 'Cognitive Load']}
          colors={['indigo', 'amber']}
          customTooltip={FlowTrendTooltip}
          yAxisWidth={46}
          showLegend
          showGridLines
          showAnimation
        />
      ) : (
        <div className="mt-5">
          <EmptyState
            compact
            title="No Flow Trend Data"
            message={`No daily focus or cognitive load records are available for ${rangeLabel}.`}
          />
        </div>
      )}
    </Card>
  );
}
