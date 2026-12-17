import { Badge, BarChart, Card, Flex, Text, Title } from '@tremor/react';
import { EmptyState } from '../components/StatusState';

function InterruptionTooltip({ payload, active, label }) {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="rounded-lg border border-slate-700 bg-slate-950/95 px-3 py-2 text-xs shadow-lg">
      <p className="mb-1.5 font-semibold text-slate-100">{label}</p>
      <div className="space-y-1">
        {payload.map((entry) => {
          const isCount = entry.name === 'Interruptions';
          const formatted = isCount
            ? `${entry.value} events`
            : `${entry.value} min`;
          return (
            <div
              key={entry.name}
              className="flex items-center justify-between gap-4 text-slate-300"
            >
              <span className="flex items-center gap-1.5">
                <span
                  className={`h-2 w-2 rounded-full ${
                    isCount ? 'bg-cyan-400' : 'bg-rose-400'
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
 * Breakdown of developer interruptions and average recovery time by source.
 */
export default function InterruptionSourceChart({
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
            Interruption Distribution by Source
          </Title>
          <Text className="mt-1 text-xs text-slate-400">
            Events across GitHub, Slack, Jira &amp; VS Code · {rangeLabel}
          </Text>
        </div>
        <Badge color={isSampleData ? 'amber' : 'emerald'} size="xs">
          {isSampleData ? 'Sample Data' : 'Live API'}
        </Badge>
      </Flex>

      {hasData ? (
        <BarChart
          className="mt-5 h-72 w-full sm:h-80"
          data={data}
          index="source"
          categories={['Interruptions', 'Avg Recovery (min)']}
          colors={['cyan', 'rose']}
          customTooltip={InterruptionTooltip}
          yAxisWidth={46}
          showLegend
          showGridLines
          showAnimation
        />
      ) : (
        <div className="mt-5">
          <EmptyState
            compact
            title="No Interruption Data"
            message={`No interruption events were recorded across tracked tools for ${rangeLabel}.`}
          />
        </div>
      )}
    </Card>
  );
}
